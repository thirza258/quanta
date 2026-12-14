"""Ingestion adapters: local CSV, Parquet, SQLite and DuckDB files, and a REST interface
(PRD §8.2 D).

Each adapter is a `MarketDataProvider` (`market_data.py`) that can also be read page by
page, which is what makes an ingestion resumable: a page is fetched from a cursor, and
the cursor of the next page is checkpointed once the page is staged.

- `CsvAdapter` reads a user-supplied CSV upload (UTF-8, a header row).
- `ParquetAdapter` reads a user-supplied Parquet upload with DuckDB.
- `SqliteAdapter` and `DuckdbAdapter` read one base table (`table`) of an uploaded
  database file. The file is untrusted: SQLite opens it read-only and immutable with
  `trusted_schema` off and defensive mode on; DuckDB opens it read-only with external
  access, extension loading and configuration changes off, so nothing in the file can
  read another file or the network. Only a base table is read, never a view, and no
  SQL is taken from the request: the table name is an identifier, quoted.
- `RestAdapter` reads JSON pages from an HTTP endpoint through httpx. A page is
  `{"data": [records], "next": cursor}` (keys configurable); the next request sends
  the cursor as a query parameter (`page` by default), and a null cursor ends it.
  Transport errors, 429 and 5xx answers are retried with exponential backoff; other
  answers fail at once. Tests replace `TRANSPORT` with an `httpx.MockTransport`.

The adapters are never registered in `market_data.PROVIDERS`: they read data an owner
supplied, and must not appear among the research registry's shared sources.
"""

from __future__ import annotations

import csv
import hashlib
import io
import shutil
import sqlite3
import tempfile
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

import duckdb
import httpx
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from quanta.domain.analytics import DatasetParams
from quanta.domain.data import ingest, ingest_reference

# Replaced in tests: an httpx transport, or None for the network.
TRANSPORT: httpx.BaseTransport | None = None
# Replaced in tests, which record the backoff instead of waiting it out.
SLEEP: Callable[[float], None] = time.sleep
MAX_RESPONSE_BYTES = 16 * 1024 * 1024
MAX_PAGE_RECORDS = 50_000
MEDIA = {
    "csv": "text/csv",
    "parquet": "application/vnd.apache.parquet",
    "sqlite": "application/vnd.sqlite3",
    "duckdb": "application/vnd.duckdb",
    "rest": "application/json",
}
DATABASE_FORMATS = ("sqlite", "duckdb")
TABLE = r"^[A-Za-z_][A-Za-z0-9_]{0,63}$"


class IngestSettings(BaseModel):
    """How to read a source and where its rows go (docs/DATA_LAB.md, ingestion)."""

    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(None, min_length=1, max_length=120)
    dataset_id: str | None = Field(None, min_length=1, max_length=80)
    format: Literal["csv", "parquet", "sqlite", "duckdb", "rest"] = "csv"
    # The base table a SQLite or DuckDB file is read from; required for those, unused else.
    table: str | None = Field(None, pattern=TABLE)
    # What the records are: bars (the M5 default), corporate actions or financial
    # statements (domain/data/ingest_reference.py). Actions and statements go into an
    # existing ingested store, as a new version.
    kind: Literal["bars", "actions", "statements"] = "bars"
    symbol: str | None = Field(None, pattern=ingest.SYMBOL.pattern)
    timezone: str | None = Field(None, max_length=64)
    columns: dict[str, str] = Field(default_factory=dict)
    delimiter: str = Field(",", min_length=1, max_length=1)
    currency: str = Field("USD", pattern=r"^[A-Z]{3}$")
    asset_class: str = Field("equity", min_length=1, max_length=40)
    synthetic: bool = False
    page_rows: int = Field(5000, ge=1, le=50_000)
    records_key: str = Field("data", min_length=1, max_length=40)
    next_key: str = Field("next", min_length=1, max_length=40)
    page_param: str = Field("page", min_length=1, max_length=40)

    @field_validator("timezone")
    @classmethod
    def known_zone(cls, value):
        return ingest.check_timezone(value)

    @field_validator("columns")
    @classmethod
    def short_names(cls, value: dict[str, str]):
        if any(not 0 < len(v) <= 80 for v in value.values()):
            raise ValueError("A mapped column name has 1 to 80 characters.")
        return value

    @model_validator(mode="after")
    def target(self):
        fields = ingest_reference.fields(self.kind)
        unknown = sorted(set(self.columns) - set(fields))
        if unknown:
            raise ValueError(
                f"Unknown fields {', '.join(unknown)} for {self.kind}; map any of "
                f"{', '.join(fields)}."
            )
        if self.kind != "bars" and not self.dataset_id:
            article = "An" if self.kind == "actions" else "A"
            raise ValueError(
                f"{article} {self.kind} file goes into an ingested dataset: give its dataset_id."
            )
        if not self.name and not self.dataset_id:
            raise ValueError("Give a name for a new dataset, or dataset_id for a new version.")
        if self.format in DATABASE_FORMATS and not self.table:
            raise ValueError(f"A {self.format} file is read from one table: give its name.")
        if self.format not in DATABASE_FORMATS and self.table:
            raise ValueError("table names the table of a SQLite or DuckDB file only.")
        return self

    def rules(self) -> ingest.Rules:
        return ingest.Rules(timezone=self.timezone, symbol=self.symbol)

    def recorded(self) -> dict:
        """The settings a version's lineage records: what shaped its rows. `kind` is left
        out for bars, so a bars version records what it always did."""
        exclude = {"name", "dataset_id"} | ({"kind"} if self.kind == "bars" else set())
        if self.table is None:  # files and REST sources record what they always did
            exclude.add("table")
        return self.model_dump(mode="json", exclude=exclude)


class RestIngest(IngestSettings):
    format: Literal["rest"] = "rest"
    url: str = Field(min_length=8, max_length=500)


@dataclass
class Page:
    """One page of records, each with its row number, and the cursor of the next page."""

    records: list[tuple[int, dict]]
    next: Any


# ---------------------------------------------------------------- retry


@dataclass(frozen=True)
class RetryPolicy:
    attempts: int = 4
    base: float = 0.5
    factor: float = 2.0
    cap: float = 8.0

    def delay(self, attempt: int) -> float:
        return min(self.cap, self.base * self.factor**attempt)


class TransientError(RuntimeError):
    """Worth another attempt: a dropped connection, a timeout, 429 or 5xx."""


class FetchError(RuntimeError):
    """The source could not be read; the job can be resumed later."""


def retry(call: Callable[[], Any], policy: RetryPolicy, on_retry: Callable[[], None]):
    """`call()`, retried on TransientError with exponential backoff (`SLEEP`)."""
    for attempt in range(policy.attempts):
        try:
            return call()
        except TransientError as error:
            if attempt + 1 == policy.attempts:
                raise FetchError(f"{error} (after {policy.attempts} attempts)") from None
            on_retry()
            SLEEP(policy.delay(attempt))
    raise AssertionError("unreachable")


# ---------------------------------------------------------------- adapters


class SourceAdapter:
    """A `MarketDataProvider` that can be ingested page by page.

    Subclasses give `format`, `source()`, `columns()` and `page()`. The provider methods
    (`symbols`, `describe`, `bars`) read every page and normalise it, so an adapter can
    also serve bars directly; rejected rows are skipped there, not dead-lettered."""

    kind = "user_supplied"
    format = ""

    def __init__(self, settings: IngestSettings):
        # The adapter decides the format; settings may arrive with the default one.
        self.settings = settings.model_copy(update={"format": self.format})
        self.retries = 0

    # -- paging
    def source(self) -> dict:
        raise NotImplementedError

    def columns(self) -> list[str] | None:
        """The source's columns when known up front; None when only records show them."""
        raise NotImplementedError

    def page(self, cursor: Any, first_row: int) -> Page:
        raise NotImplementedError

    def data(self) -> bytes | None:
        """The bytes to stage for a resume, or None when the source is fetched again."""
        return None

    def close(self) -> None:
        pass

    def _all(self) -> list[dict]:
        cursor, row, accepted, columns = None, 1, [], None
        while True:
            page = self.page(cursor, row)
            if columns is None:
                columns = ingest.resolve_columns(
                    self.columns() or _keys(page.records),
                    self.settings.columns,
                    self.settings.rules(),
                )
            good, _, _ = ingest.normalize(page.records, columns, self.settings.rules())
            accepted += good
            row += len(page.records)
            if page.next is None:
                return ingest.assemble(accepted)[0]
            cursor = page.next

    # -- MarketDataProvider
    def symbols(self) -> list[dict]:
        seen = {(b["security_id"], b["ticker"]) for b in self._all()}
        return [{"id": sid, "label": ticker, "kind": self.kind} for sid, ticker in sorted(seen)]

    def describe(self, params: DatasetParams) -> dict:
        source = self.source()
        return {
            "kind": self.kind,
            "key": f"{self.format}:{source['sha256'][:16]}",
            "label": f"{params.symbol} · user-supplied {self.format} · first {params.years}y",
            "source": source["name"],
            "settings": {
                "symbol": params.symbol,
                "years": params.years,
                **self.settings.recorded(),
            },
        }

    def bars(self, params: DatasetParams) -> list[dict]:
        rows = [b for b in self._all() if b["security_id"] == params.symbol]
        fields = ("time", "open", "high", "low", "close", "volume")
        return [{f: b[f] for f in fields} for b in rows[: params.years * 252]]


def _keys(records: list[tuple[int, dict]]) -> list[str]:
    seen: dict[str, None] = {}
    for _, record in records:
        for key in record:
            seen.setdefault(str(key), None)
    return list(seen)


class _FileAdapter(SourceAdapter):
    def __init__(self, data: bytes, settings: IngestSettings, filename: str):
        super().__init__(settings)
        self._data = data
        self.filename = filename[:120] or f"upload.{self.format}"

    def data(self) -> bytes:
        return self._data

    def source(self) -> dict:
        sha = hashlib.sha256(self._data).hexdigest()
        return {
            "name": f"User-supplied {self.format.upper()} upload: {self.filename}",
            "filename": self.filename,
            "sha256": sha,
            "size": len(self._data),
            "media_type": MEDIA[self.format],
            "ids": [f"upload:sha256:{sha}"],
        }


class CsvAdapter(_FileAdapter):
    format = "csv"

    def __init__(self, data: bytes, settings: IngestSettings, filename: str = "upload.csv"):
        super().__init__(data, settings, filename)
        self._header: list[str] | None = None
        self._rows: list[tuple[int, dict]] | None = None

    def _parse(self) -> None:
        if self._rows is not None:
            return
        try:
            text = self._data.decode("utf-8-sig")
        except UnicodeDecodeError:
            raise ingest.SchemaError("The file is not UTF-8 text.") from None
        reader = csv.reader(io.StringIO(text, newline=""), delimiter=self.settings.delimiter)
        try:
            header = next(reader)
        except StopIteration:
            raise ingest.SchemaError("The file is empty.") from None
        except csv.Error as error:
            raise ingest.SchemaError(f"The file is not readable CSV: {error}.") from None
        header = [name.strip() for name in header]
        rows = []
        try:
            for cells in reader:
                if not any(cell.strip() for cell in cells):
                    continue
                rows.append((reader.line_num, dict(zip(header, cells))))
        except csv.Error as error:
            raise ingest.SchemaError(
                f"The file is not readable CSV at line {reader.line_num}: {error}."
            ) from None
        self._header, self._rows = header, rows

    def columns(self) -> list[str]:
        self._parse()
        return list(self._header or [])

    def page(self, cursor: Any, first_row: int) -> Page:
        self._parse()
        rows = self._rows or []
        start = int(cursor or 0)
        chunk = rows[start : start + self.settings.page_rows]
        end = start + len(chunk)
        return Page(records=chunk, next=end if end < len(rows) else None)


class ParquetAdapter(_FileAdapter):
    format = "parquet"

    def __init__(self, data: bytes, settings: IngestSettings, filename: str = "upload.parquet"):
        super().__init__(data, settings, filename)
        self._folder: str | None = None
        self._schema: list[tuple[str, str]] | None = None
        self._total = 0

    def _path(self) -> Path:
        if self._folder is None:
            self._folder = tempfile.mkdtemp(prefix="quanta-ingest-")
            (Path(self._folder) / "source.parquet").write_bytes(self._data)
        return Path(self._folder) / "source.parquet"

    def _describe(self) -> list[tuple[str, str]]:
        if self._schema is None:
            try:
                with duckdb.connect() as db:
                    described = db.execute(
                        "DESCRIBE SELECT * FROM read_parquet(?)", [str(self._path())]
                    ).fetchall()
                    self._total = db.execute(
                        "SELECT count(*) FROM read_parquet(?)", [str(self._path())]
                    ).fetchone()[0]
            except duckdb.Error:
                raise ingest.SchemaError("The file is not a readable Parquet file.") from None
            self._schema = [(row[0], str(row[1])) for row in described]
        return self._schema

    def columns(self) -> list[str]:
        return [name for name, _ in self._describe()]

    def page(self, cursor: Any, first_row: int) -> Page:
        schema = self._describe()
        start = int(cursor or 0)
        selected = ", ".join(
            # A zoned timestamp is read as epoch milliseconds: unambiguous, no tz database.
            f'epoch_ms("{name}") AS "{name}"'
            if kind.startswith("TIMESTAMP WITH TIME ZONE")
            else f'"{name}"'
            for name, kind in ((n.replace('"', '""'), k) for n, k in schema)
        )
        with duckdb.connect() as db:
            cursor_ = db.execute(
                f"SELECT {selected} FROM read_parquet(?, file_row_number = true) "
                "ORDER BY file_row_number LIMIT ? OFFSET ?",
                [str(self._path()), self.settings.page_rows, start],
            )
            rows = cursor_.fetchall()
        names = [name for name, _ in schema]
        records = [(start + i + 1, dict(zip(names, row))) for i, row in enumerate(rows)]
        end = start + len(records)
        return Page(records=records, next=end if end < self._total else None)

    def close(self) -> None:
        if self._folder is not None:
            shutil.rmtree(self._folder, ignore_errors=True)
            self._folder = None


class _DatabaseFileAdapter(_FileAdapter):
    """One base table of an uploaded database file, read page by page in row order."""

    suffix = ""

    def __init__(self, data: bytes, settings: IngestSettings, filename: str = ""):
        super().__init__(data, settings, filename or f"upload.{self.suffix}")
        self._folder: str | None = None
        self._names: list[str] | None = None
        self._total = 0

    def _path(self) -> Path:
        if self._folder is None:
            self._folder = tempfile.mkdtemp(prefix="quanta-ingest-")
            (Path(self._folder) / f"source.{self.suffix}").write_bytes(self._data)
        return Path(self._folder) / f"source.{self.suffix}"

    def _quoted(self) -> str:
        return '"' + str(self.settings.table).replace('"', '""') + '"'

    def columns(self) -> list[str]:
        if self._names is None:
            self._names, self._total = self._describe()
        return list(self._names)

    def page(self, cursor: Any, first_row: int) -> Page:
        names = self.columns()
        start = int(cursor or 0)
        rows = self._rows(names, start, self.settings.page_rows)
        records = [(start + i + 1, dict(zip(names, row))) for i, row in enumerate(rows)]
        end = start + len(records)
        return Page(records=records, next=end if end < self._total else None)

    def _missing(self) -> ingest.SchemaError:
        return ingest.SchemaError(
            f"The file has no table {self.settings.table!r}. Only a base table is read, not a view."
        )

    def close(self) -> None:
        if self._folder is not None:
            shutil.rmtree(self._folder, ignore_errors=True)
            self._folder = None


class SqliteAdapter(_DatabaseFileAdapter):
    format = "sqlite"
    suffix = "sqlite"

    def _connect(self) -> sqlite3.Connection:
        uri = f"{self._path().as_uri()}?mode=ro&immutable=1"
        try:
            db = sqlite3.connect(uri, uri=True)
            if hasattr(db, "setconfig"):
                db.setconfig(sqlite3.SQLITE_DBCONFIG_DEFENSIVE, True)
            db.execute("PRAGMA trusted_schema = OFF")
            db.execute("SELECT count(*) FROM sqlite_master").fetchone()
        except sqlite3.DatabaseError:
            raise ingest.SchemaError("The file is not a readable SQLite database.") from None
        return db

    def _describe(self) -> tuple[list[str], int]:
        db = self._connect()
        try:
            found = db.execute(
                "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?",
                [self.settings.table],
            ).fetchone()
            if not found:
                raise self._missing()
            names = [row[1] for row in db.execute(f"PRAGMA table_info({self._quoted()})")]
            total = db.execute(f"SELECT count(*) FROM {self._quoted()}").fetchone()[0]
        except sqlite3.DatabaseError as error:
            raise ingest.SchemaError(f"The table cannot be read: {error}.") from None
        finally:
            db.close()
        return names, total

    def _rows(self, names: list[str], start: int, limit: int) -> list[tuple]:
        db = self._connect()
        selected = ", ".join('"' + n.replace('"', '""') + '"' for n in names)
        try:
            try:  # rowid order; a WITHOUT ROWID table is in primary-key order already
                query = f"SELECT {selected} FROM {self._quoted()} ORDER BY rowid LIMIT ? OFFSET ?"
                return db.execute(query, [limit, start]).fetchall()
            except sqlite3.OperationalError:
                query = f"SELECT {selected} FROM {self._quoted()} LIMIT ? OFFSET ?"
                return db.execute(query, [limit, start]).fetchall()
        except sqlite3.DatabaseError as error:
            raise ingest.SchemaError(f"The table cannot be read: {error}.") from None
        finally:
            db.close()


class DuckdbAdapter(_DatabaseFileAdapter):
    format = "duckdb"
    suffix = "duckdb"
    LOCKED = {
        "enable_external_access": False,
        "autoload_known_extensions": False,
        "autoinstall_known_extensions": False,
        "lock_configuration": True,
    }

    def _connect(self):
        try:
            return duckdb.connect(str(self._path()), read_only=True, config=dict(self.LOCKED))
        except duckdb.Error:
            raise ingest.SchemaError("The file is not a readable DuckDB database.") from None

    def _describe(self) -> tuple[list[str], int]:
        with self._connect() as db:
            try:
                found = db.execute(
                    "SELECT 1 FROM information_schema.tables "
                    "WHERE table_name = ? AND table_type = 'BASE TABLE'",
                    [self.settings.table],
                ).fetchone()
                if not found:
                    raise self._missing()
                described = db.execute(f"DESCRIBE {self._quoted()}").fetchall()
                total = db.execute(f"SELECT count(*) FROM {self._quoted()}").fetchone()[0]
            except duckdb.Error as error:
                raise ingest.SchemaError(f"The table cannot be read: {error}.") from None
        self._kinds = {row[0]: str(row[1]) for row in described}
        return [row[0] for row in described], total

    def _rows(self, names: list[str], start: int, limit: int) -> list[tuple]:
        selected = ", ".join(
            # A zoned timestamp is read as epoch milliseconds, as for Parquet.
            f'epoch_ms("{q}") AS "{q}"'
            if self._kinds.get(name, "").startswith("TIMESTAMP WITH TIME ZONE")
            else f'"{q}"'
            for name, q in ((n, n.replace('"', '""')) for n in names)
        )
        with self._connect() as db:
            try:
                return db.execute(
                    f"SELECT {selected} FROM {self._quoted()} ORDER BY rowid LIMIT ? OFFSET ?",
                    [limit, start],
                ).fetchall()
            except duckdb.Error as error:
                raise ingest.SchemaError(f"The table cannot be read: {error}.") from None


class RestAdapter(SourceAdapter):
    format = "rest"

    def __init__(
        self,
        url: str,
        settings: IngestSettings,
        policy: RetryPolicy | None = None,
        transport: httpx.BaseTransport | None = None,
    ):
        super().__init__(settings)
        self.url = url
        self.policy = policy or RetryPolicy()
        self._client = httpx.Client(
            transport=transport or TRANSPORT, timeout=10.0, follow_redirects=False
        )

    def source(self) -> dict:
        identity = {"url": self.url, "settings": self.settings.recorded()}
        return {
            "name": f"REST endpoint {self.url}",
            "url": self.url,
            "sha256": hashlib.sha256(repr(sorted(identity.items())).encode()).hexdigest(),
            "size": 0,
            "media_type": MEDIA["rest"],
            "ids": [f"rest:{self.url}"],
        }

    def columns(self) -> None:
        return None

    def _get(self, params: dict) -> dict:
        host = httpx.URL(self.url).host
        try:
            response = self._client.get(self.url, params=params)
        except httpx.TransportError as error:
            raise TransientError(f"{type(error).__name__} from {host}") from None
        if response.status_code == 429 or response.status_code >= 500:
            raise TransientError(f"HTTP {response.status_code} from {host}")
        if response.status_code != 200:
            raise FetchError(f"HTTP {response.status_code} from {host}")
        if len(response.content) > MAX_RESPONSE_BYTES:
            raise FetchError(f"A page from {host} is larger than {MAX_RESPONSE_BYTES} bytes.")
        try:
            body = response.json()
        except ValueError:
            raise FetchError(f"{host} did not answer with JSON.") from None
        return body

    def page(self, cursor: Any, first_row: int) -> Page:
        params = {} if cursor is None else {self.settings.page_param: cursor}

        def count():
            self.retries += 1

        body = retry(lambda: self._get(params), self.policy, count)
        records = body.get(self.settings.records_key) if isinstance(body, dict) else None
        if not isinstance(records, list) or len(records) > MAX_PAGE_RECORDS:
            raise FetchError(
                f"A page must be an object whose {self.settings.records_key!r} is a list of "
                f"at most {MAX_PAGE_RECORDS} records."
            )
        rows = [
            (first_row + i, r if isinstance(r, dict) else {"value": r})
            for i, r in enumerate(records)
        ]
        nxt = body.get(self.settings.next_key)
        if nxt is not None and not isinstance(nxt, (str, int)):
            raise FetchError(f"The {self.settings.next_key!r} cursor must be a string or number.")
        return Page(records=rows, next=nxt)

    def close(self) -> None:
        self._client.close()


def build(settings: IngestSettings, data: bytes | None, url: str | None, filename: str):
    """The adapter for a format: from the staged bytes, or the URL for REST."""
    if settings.format == "rest":
        return RestAdapter(url or "", settings)
    if data is None:
        raise ValueError("A file adapter needs its bytes.")
    adapter = {
        "csv": CsvAdapter,
        "parquet": ParquetAdapter,
        "sqlite": SqliteAdapter,
        "duckdb": DuckdbAdapter,
    }[settings.format]
    return adapter(data, settings, filename)


def iterate(adapter: SourceAdapter, cursor: Any, first_row: int) -> Iterator[Page]:
    """Pages from `cursor` to the end."""
    while True:
        page = adapter.page(cursor, first_row)
        yield page
        if page.next is None:
            return
        cursor, first_row = page.next, first_row + len(page.records)
