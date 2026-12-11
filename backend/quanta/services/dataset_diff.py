"""Compare two dataset versions record by record (PRD §8.2 H).

A record is one bar, keyed by (security, session). The two versions' verified Parquet
files are joined in DuckDB with a full outer join on that key:

- **added**: only in the target version;
- **removed**: only in the base version;
- **changed**: in both, with a different open, high, low, close or volume
  (`IS DISTINCT FROM`, so a missing value differs from any number);
- **unchanged**: in both, equal.

The response gives the counts, the number of changed values per field, the securities
added, removed or changed, and one page of the changes in key order. "Modified source"
compares the checksums of the sources the two versions were ingested from.

Both versions usually belong to one dataset; `against` compares a version of another
dataset of the same owner, such as two universe snapshots.
"""

from __future__ import annotations

from typing import Literal

import duckdb
from fastapi import HTTPException
from sqlmodel import Session

from quanta.db.models import Dataset, DatasetVersion
from quanta.services import artifacts, blob_store, datasets

FIELDS = ("open", "high", "low", "close", "volume")
Change = Literal["added", "removed", "changed"]
MAX_LIMIT = 500


def _file(version: DatasetVersion) -> str:
    sha, _ = datasets._blob_of(version)
    if sha is None:
        raise HTTPException(409, "This version keeps no bars to compare.")
    try:
        blob_store.BLOBS.get(sha)  # verify before reading
    except (artifacts.ContentNotRetained, artifacts.ContentMismatch) as error:
        raise HTTPException(409, str(error)) from None
    return str(blob_store.BLOBS.local_path(sha))


def _side(db: Session, dataset: Dataset, version: DatasetVersion) -> dict:
    link = next(link for link, v in datasets._versions(db, dataset.id) if v.id == version.id)
    lineage = link.lineage or {}
    source = (version.meta or {}).get("source_file") or {}
    return {
        "dataset_id": dataset.id,
        "number": link.number,
        "version_id": version.id,
        "sha256": version.sha256,
        "created_at": link.created_at,
        "source": lineage.get("source"),
        "source_ids": lineage.get("source_ids", []),
        "source_sha256": (lineage.get("checksum") or {}).get("source_sha256")
        or source.get("sha256"),
    }


def _bars(alias: str) -> str:
    values = ", ".join(f"CAST({f} AS DOUBLE) AS {f}" for f in FIELDS)
    return f"{alias} AS (SELECT security_id, CAST(time AS DATE) AS time, {values} FROM read_parquet(?))"


def diff(
    db: Session,
    owner: str,
    dataset_id: str,
    base: int,
    target: int,
    *,
    against: str | None = None,
    change: str | None = None,
    security_id: str | None = None,
    offset: int = 0,
    limit: int = 100,
) -> dict:
    dataset = datasets._owned(db, owner, dataset_id)
    other = datasets._owned(db, owner, against) if against else dataset
    before = datasets._version(db, dataset, base)
    after = datasets._version(db, other, target)
    left, right = _file(before), _file(after)
    distinct = " OR ".join(f"a.{f} IS DISTINCT FROM b.{f}" for f in FIELDS)
    columns = ", ".join(f"a.{f} AS a_{f}, b.{f} AS b_{f}" for f in FIELDS)
    limit = max(1, min(limit, MAX_LIMIT))
    filters, params = ["change <> 'unchanged'"], []
    if change:
        filters.append("change = ?")
        params.append(change)
    if security_id:
        filters.append("security_id = ?")
        params.append(security_id)
    where = " AND ".join(filters)
    with duckdb.connect() as con:
        con.execute(
            f"CREATE TEMP TABLE d AS WITH {_bars('a')}, {_bars('b')} "
            "SELECT COALESCE(a.security_id, b.security_id) AS security_id, "
            "COALESCE(a.time, b.time) AS time, "
            "CASE WHEN a.security_id IS NULL THEN 'added' "
            "WHEN b.security_id IS NULL THEN 'removed' "
            f"WHEN {distinct} THEN 'changed' ELSE 'unchanged' END AS change, {columns} "
            "FROM a FULL OUTER JOIN b ON a.security_id = b.security_id AND a.time = b.time",
            [left, right],
        )
        counts = dict(con.execute("SELECT change, count(*) FROM d GROUP BY change").fetchall())
        fields = {}
        for field in FIELDS:
            (n,) = con.execute(
                f"SELECT count(*) FROM d WHERE change = 'changed' "
                f"AND a_{field} IS DISTINCT FROM b_{field}"
            ).fetchone()
            if n:
                fields[field] = n
        per_security = con.execute(
            "SELECT security_id, bool_and(change = 'added'), bool_and(change = 'removed'), "
            "bool_or(change <> 'unchanged') FROM d GROUP BY security_id ORDER BY security_id"
        ).fetchall()
        (total,) = con.execute(f"SELECT count(*) FROM d WHERE {where}", params).fetchone()
        rows = con.execute(
            f"SELECT * FROM d WHERE {where} ORDER BY security_id, time LIMIT ? OFFSET ?",
            [*params, limit, max(0, offset)],
        ).fetchall()
        names = [d[0] for d in con.description]
    changes = []
    for row in rows:
        record = dict(zip(names, row))
        prior = {f: record[f"a_{f}"] for f in FIELDS}
        later = {f: record[f"b_{f}"] for f in FIELDS}
        kind = record["change"]
        changes.append(
            {
                "security_id": record["security_id"],
                "time": record["time"].isoformat(),
                "change": kind,
                "fields": [f for f in FIELDS if prior[f] != later[f]] if kind == "changed" else [],
                "before": None if kind == "added" else prior,
                "after": None if kind == "removed" else later,
            }
        )
    base_side, target_side = _side(db, dataset, before), _side(db, other, after)
    shas = (base_side["source_sha256"], target_side["source_sha256"])
    contents = (datasets.content_sha256(before), datasets.content_sha256(after))
    return datasets._labelled(
        dataset,
        {
            "dataset_id": dataset.id,
            "against_dataset_id": other.id if against else None,
            "base": base_side,
            "target": target_side,
            "summary": {k: counts.get(k, 0) for k in ("added", "removed", "changed", "unchanged")},
            "fields": fields,
            "securities": {
                "added": [s for s, only_new, _, _ in per_security if only_new],
                "removed": [s for s, _, only_old, _ in per_security if only_old],
                "changed": [
                    s
                    for s, only_new, only_old, any_ in per_security
                    if any_ and not only_new and not only_old
                ],
            },
            "source": {
                "modified": (shas[0] != shas[1]) if all(shas) else contents[0] != contents[1],
                # A restored version's content is its source's (datasets.content_sha256).
                "content_modified": contents[0] != contents[1],
                "base_sha256": shas[0],
                "target_sha256": shas[1],
            },
            "total": total,
            "offset": max(0, offset),
            "limit": limit,
            "change": change,
            "security_id": security_id,
            "changes": changes,
        },
    )
