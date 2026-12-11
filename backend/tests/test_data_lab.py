"""Data lab (M4): point-in-time store, security master, corporate actions and universes.

Everything here runs on the labelled synthetic fixture (`domain/data/fixtures.py`): no
real market data, no vendor and no network. Every response about it says so.

- Raw bars are kept once, content-addressed, and stay byte-identical whatever views are
  computed; adjustments are computed on read and name the actions they applied.
- Total return, splits, reverse splits and stock dividends follow the formulas in
  docs/DATA_LAB.md, checked here against hand-computed numbers.
- Universes are point in time: a delisted security is a member before its delisting
  and not after; a ticker change keeps one security id.
- No record is visible before its publication, and a revision only from its own.
- Quality rules are configurable; a corrupted copy fails each one; results are stored.
- Another owner gets 404; a research run can read an as-of universe snapshot, and its
  provenance names it without moving any fingerprint.
"""

import copy
import hashlib
import json
import math
import random
from datetime import date, datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from quanta.core.config import DATA_DIR
from quanta.db import migrations
from quanta.db.models import (
    CorporateAction,
    DataQualityResult,
    Dataset,
    DatasetVersion,
    DatasetVersionLink,
    PitObservation,
    Security,
    SymbolHistory,
    UniverseMembership,
)
from quanta.db.session import engine, initialize
from quanta.domain.data import corporate_actions, fixtures, quality
from quanta.domain.data.corporate_actions import VIEWS
from quanta.main import app
from quanta.services import artifacts, data_store, datasets, experiments
from sqlalchemy import create_engine, inspect
from sqlmodel import Session, SQLModel, select
from test_lineage import SMALL_CODE_SEED, SMALL_CONFIG_SHA256
from test_research_registry import API, create, finish, wait

DATA = "/api/v1/data"
UTC = timezone.utc
DATA_TABLES = (
    "dataset",
    "datasetversionlink",
    "security",
    "symbolhistory",
    "corporateaction",
    "pitobservation",
    "universemembership",
    "dataqualityresult",
)


@pytest.fixture(autouse=True)
def no_job_left_behind():
    yield
    assert experiments.idle(60), "a research job outlived its test"


@pytest.fixture(scope="module")
def fixture():
    return fixtures.synthetic_equities()


@pytest.fixture
def facts(fixture):
    return fixture.facts


@pytest.fixture
def store(client) -> dict:
    """The synthetic fixture loaded for this client's owner."""
    return ok(client.post(f"{DATA}/datasets/fixtures", json={}), 201)


# ---------------------------------------------------------------- helpers


def labelled(body: dict) -> dict:
    """Every response about synthetic data says so, at the top level."""
    assert body["synthetic"] is True, body
    assert "Synthetic" in body["label"] and "not historical" in body["label"], body["label"]
    return body


def ok(response, status=200) -> dict:
    assert response.status_code == status, response.text
    return labelled(response.json())


def day(text: str) -> date:
    return date.fromisoformat(text)


def before(text: str, days: int = 1) -> str:
    return (day(text) - timedelta(days=days)).isoformat()


def series(client, store, security_id, view="raw", as_of=None) -> dict:
    query = {"view": view, **({"as_of": as_of} if as_of else {})}
    url = f"{DATA}/datasets/{store['id']}/securities/{security_id}/series"
    return ok(client.get(url, params=query))


def members(client, store, universe, as_of) -> list[str]:
    url = f"{DATA}/datasets/{store['id']}/universes/{universe}"
    body = ok(client.get(url, params={"as_of": as_of}))
    return [m["security_id"] for m in body["members"]]


def owner_of(dataset_id: str) -> str:
    with Session(engine) as db:
        return db.get(Dataset, dataset_id).owner


def store_version(dataset_id: str) -> DatasetVersion:
    with Session(engine) as db:
        link = db.exec(
            select(DatasetVersionLink).where(DatasetVersionLink.dataset_id == dataset_id)
        ).one()
        return db.get(DatasetVersion, link.version_id)


def reference_rows(dataset_id: str) -> str:
    """Every stored reference row of a dataset, canonically: proof nothing was rewritten."""
    rows = {}
    with Session(engine) as db:
        for model in (Security, SymbolHistory, CorporateAction, PitObservation, UniverseMembership):
            found = db.exec(select(model).where(model.dataset_id == dataset_id)).all()
            rows[model.__name__] = sorted(json.dumps(r.model_dump(), sort_keys=True) for r in found)
    return hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest()


def by_time(bars: list[dict]) -> dict[str, dict]:
    return {b["time"]: b for b in bars}


def bar(time, close, volume=1000):
    return {
        "security_id": "hand",
        "time": time,
        "open": close,
        "high": close + 0.1,
        "low": close - 0.1,
        "close": close,
        "volume": volume,
    }


def action(id, type, ex_date, published="2020-01-01T12:00:00+00:00", **fields):
    return {
        "id": id,
        "security_id": "hand",
        "type": type,
        "ex_date": ex_date,
        "published_at": published,
        "ingested_at": None,
        "ratio": fields.get("ratio"),
        "amount": fields.get("amount"),
        "new_ticker": fields.get("new_ticker"),
        "proceeds": fields.get("proceeds"),
        "reason": fields.get("reason"),
    }


END = datetime(2030, 1, 1, tzinfo=UTC)


# ---------------------------------------------------------------- the fixture


def test_the_fixture_is_deterministic_synthetic_and_has_every_event(fixture, facts):
    again = fixtures.synthetic_equities()
    assert again.tables == fixture.tables
    assert fixtures.synthetic_equities(seed=8).tables["bars"] != fixture.tables["bars"]

    tables = fixture.tables
    assert 6 <= len(tables["securities"]) <= 10
    sessions = {b["time"] for b in tables["bars"]}
    assert 740 <= len(sessions) <= 800  # about three years of weekday sessions
    assert "Synthetic" in fixtures.LABEL and "not historical" in fixtures.LABEL
    # Made-up tickers only, visibly so.
    assert all(h["ticker"].startswith("SYN.") for h in tables["symbol_history"])
    assert all(s["name"].startswith("Synthetic") for s in tables["securities"])

    types = [a["type"] for a in tables["actions"]]
    for kind in ("split", "reverse_split", "stock_dividend", "delisting", "symbol_change"):
        assert kind in types, kind
    assert types.count("cash_dividend") >= 8  # quarterly
    ratios = {a["id"]: a["ratio"] for a in tables["actions"]}
    assert ratios[facts["split"]["action_id"]] == 2.0
    assert ratios[facts["reverse_split"]["action_id"]] == 0.2
    assert facts["delisting"]["reason"] == "bankruptcy"
    original, revised = facts["revision"]["original"], facts["revision"]["revised"]
    assert revised["published_at"] > original["published_at"]
    assert revised["value"] != original["value"]


def test_the_clean_fixture_passes_every_quality_rule(fixture):
    result = quality.evaluate(fixture.tables)
    failing = [r for r in result["rules"] if r["status"] != "pass"]
    assert failing == [] and result["status"] == "pass"
    # The default rules; the opt-in ones (test_data_quality.py) are checked there.
    assert {r["id"] for r in result["rules"]} == set(quality.DEFAULT_RULES)


def test_total_return_recovers_the_returns_the_fixture_planted(fixture):
    # The generator builds raw prices from planted total returns: it divides by the
    # split ratio on an ex-date and drops the price by the dividend. The total-return
    # view must recover those returns from the raw records alone.
    tables = fixture.tables
    for security_id, planted in fixture.returns.items():
        bars = [b for b in tables["bars"] if b["security_id"] == security_id]
        actions = [a for a in tables["actions"] if a["security_id"] == security_id]
        view = corporate_actions.adjust(bars, actions, "total_return", END)
        closes = [b["close"] for b in view["bars"]]
        recovered = [math.log(b / a) for a, b in zip(closes, closes[1:])]
        assert len(recovered) == len(planted)
        # Prices are stored to four decimals, so the recovery is exact to about 1e-4.
        assert max(abs(x - y) for x, y in zip(recovered, planted)) < 1e-3, security_id


# ---------------------------------------------------------------- adjustments by hand


def test_total_return_matches_a_hand_computed_reference():
    bars = [
        bar("2020-01-06", 10.00),
        bar("2020-01-07", 10.50),
        bar("2020-01-08", 10.20),  # ex-dividend: 0.50 a share
        bar("2020-01-09", 10.40),
    ]
    actions = [action("div", "cash_dividend", "2020-01-08", amount=0.50)]
    view = corporate_actions.adjust(bars, actions, "total_return", END)
    # TR_0 = 10.00 (the first close; no split, so the split-adjusted close is the raw one)
    # TR_1 = 10.00 × 10.50 / 10.00            = 10.50
    # TR_2 = 10.50 × (10.20 + 0.50) / 10.50   = 10.70
    # TR_3 = 10.70 × 10.40 / 10.20            = 10.909803921568627
    expected = [10.00, 10.50, 10.70, 10.909803921568627]
    assert [b["close"] for b in view["bars"]] == pytest.approx(expected, rel=1e-12)
    assert view["applied_actions"] == ["div"]

    # The same slice with a 2:1 split on a fifth session. Total return is expressed in
    # the latest share basis, so it starts at the split-adjusted first close.
    bars.append(bar("2020-01-10", 5.30))
    actions.append(action("split", "split", "2020-01-10", ratio=2.0))
    view = corporate_actions.adjust(bars, actions, "total_return", END)
    # TR_0 = 10.00 / 2                         = 5.00
    # TR_1 = 5.00 × 10.50 / 10.00              = 5.25
    # TR_2 = 5.25 × (10.20 + 0.50) / 10.50     = 5.35
    # TR_3 = 5.35 × 10.40 / 10.20              = 5.454901960784314
    # TR_4 = 5.454901960784314 × 2 × 5.30 / 10.40 (one old share became two) = 5.559803921568628
    expected = [5.00, 5.25, 5.35, 5.454901960784314, 5.559803921568628]
    assert [b["close"] for b in view["bars"]] == pytest.approx(expected, rel=1e-12)
    assert sorted(view["applied_actions"]) == ["div", "split"]


def test_the_dividend_adjustment_convention_is_the_backward_factor():
    bars = [
        bar("2020-01-06", 10.00),
        bar("2020-01-07", 10.50),
        bar("2020-01-08", 10.20),  # ex-dividend: 0.50 a share
        bar("2020-01-09", 10.40),
    ]
    actions = [action("div", "cash_dividend", "2020-01-08", amount=0.50)]
    view = corporate_actions.adjust(bars, actions, "dividend_adjusted", END)
    # Every close before the ex-date is multiplied by 1 − D / C_prev, where C_prev is
    # the raw close of the last session before the ex-date: 1 − 0.50 / 10.50.
    factor = 1 - 0.50 / 10.50  # 0.9523809523809523
    expected = [10.00 * factor, 10.50 * factor, 10.20, 10.40]
    assert [b["close"] for b in view["bars"]] == pytest.approx(expected, rel=1e-12)
    closes = [b["close"] for b in view["bars"]]
    # Its ex-day return is C_x / (C_prev − D) = 10.20 / 10.00 = 1.02, which differs from
    # the total return's (C_x + D) / C_prev = 10.70 / 10.50 = 1.0190476...
    assert closes[2] / closes[1] == pytest.approx(10.20 / 10.00, rel=1e-12)
    total = corporate_actions.adjust(bars, actions, "total_return", END)["bars"]
    assert total[2]["close"] / total[1]["close"] == pytest.approx(10.70 / 10.50, rel=1e-12)
    # Volume is untouched by a cash dividend.
    assert [b["volume"] for b in view["bars"]] == [1000] * 4


def test_split_reverse_split_and_stock_dividend_factors_by_hand():
    bars = [bar("2020-01-06", 40.0, 1000), bar("2020-01-07", 20.4, 2100)]
    for type, ratio, price, volume in (
        ("split", 2.0, 40.0 / 2.0, 1000 * 2.0),  # 2:1: price halves, volume doubles
        ("reverse_split", 0.2, 40.0 / 0.2, 1000 * 0.2),  # 1:5: price × 5, volume ÷ 5
        ("stock_dividend", 1.05, 40.0 / 1.05, 1000 * 1.05),  # 5%: 1.05 shares per share
    ):
        actions = [action("a", type, "2020-01-07", ratio=ratio)]
        view = corporate_actions.adjust(bars, actions, "split_adjusted", END)
        first, second = view["bars"]
        assert first["close"] == pytest.approx(price, rel=1e-12), type
        assert first["volume"] == pytest.approx(volume, rel=1e-12), type
        assert second["close"] == 20.4 and second["volume"] == 2100, type
        assert view["applied_actions"] == ["a"]


def test_an_action_announced_later_than_the_query_is_not_applied():
    bars = [bar("2020-01-06", 40.0), bar("2020-01-07", 20.4)]
    actions = [action("a", "split", "2020-01-07", published="2020-01-02T12:00:00+00:00", ratio=2.0)]
    raw = corporate_actions.adjust(bars, actions, "raw", END)["bars"]
    # Before its announcement, and announced but not yet effective: the view is raw.
    for at in ("2020-01-01T23:59:59+00:00", "2020-01-06T23:59:59+00:00"):
        at = datetime.fromisoformat(at)
        view = corporate_actions.adjust(bars, actions, "split_adjusted", at)
        assert view["applied_actions"] == []
        assert view["bars"] == [b for b in raw if b["time"] <= at.date().isoformat()]

    # Recorded late: in effect since 2020-01-07 but published on 2020-01-09. On the 8th
    # nobody could have known it, so it is not applied; from the 9th it is.
    late = [action("a", "split", "2020-01-07", published="2020-01-09T12:00:00+00:00", ratio=2.0)]
    at = datetime.fromisoformat("2020-01-08T23:59:59+00:00")
    view = corporate_actions.adjust(bars, late, "split_adjusted", at)
    assert view["applied_actions"] == [] and view["bars"] == raw
    at = datetime.fromisoformat("2020-01-09T23:59:59+00:00")
    view = corporate_actions.adjust(bars, late, "split_adjusted", at)
    assert view["applied_actions"] == ["a"] and view["bars"][0]["close"] == 20.0


# ---------------------------------------------------------------- the store over HTTP


def test_loading_the_fixture_is_idempotent_and_labelled(client, store):
    again = ok(client.post(f"{DATA}/datasets/fixtures", json={}), 200)
    assert again["id"] == store["id"]
    assert store["kind"] == "security_store"
    listed = ok(client.get(f"{DATA}/datasets"))
    assert [d["id"] for d in listed["datasets"]] == [store["id"]]
    assert all(labelled(d) for d in listed["datasets"])
    detail = ok(client.get(f"{DATA}/datasets/{store['id']}"))
    (version,) = detail["versions"]
    assert version["kind"] == "security_store" and version["number"] == 1
    lineage = version["lineage"]
    assert lineage["source"].startswith("Quanta synthetic fixture")
    assert lineage["schema_version"] == datasets.SCHEMA_VERSION
    assert lineage["parents"] == []
    assert [s["step"] for s in lineage["steps"]] == ["generate", "store_raw", "quality"]
    # The quality check run at registration is stored.
    assert detail["quality"][0]["status"] == "pass"


def test_raw_bars_are_byte_identical_after_every_view(client, store, facts):
    version = store_version(store["id"])
    path = artifacts.dataset_path(version.meta["bars"]["sha256"])
    raw_bytes = path.read_bytes()
    assert hashlib.sha256(raw_bytes).hexdigest() == version.meta["bars"]["sha256"]
    reference = reference_rows(store["id"])

    securities = ok(client.get(f"{DATA}/datasets/{store['id']}/securities"))["securities"]
    instants = [None, facts["split"]["ex_date"], before(facts["delisting"]["ex_date"])]
    for security in securities:
        for view in VIEWS:
            for as_of in instants:
                series(client, store, security["security_id"], view, as_of)
    url = f"{DATA}/datasets/{store['id']}/universes/{facts['universe']}/snapshots"
    for view in VIEWS:
        ok(client.post(url, json={"as_of": facts["split"]["ex_date"], "view": view}), 201)

    assert path.read_bytes() == raw_bytes
    assert reference_rows(store["id"]) == reference
    # The raw view is the stored bars exactly.
    stored = [b for b in fixtures.synthetic_equities().tables["bars"]]
    for security in securities:
        sid = security["security_id"]
        raw = series(client, store, sid, "raw")["bars"]
        assert raw == [
            {k: b[k] for k in ("time", "open", "high", "low", "close", "volume")}
            for b in stored
            if b["security_id"] == sid
        ]


def test_synthetic_data_is_never_written_where_imports_are_listed(client):
    files = set(DATA_DIR.rglob("*")) if DATA_DIR.exists() else set()
    catalog = data_store.catalog()
    store = ok(client.post(f"{DATA}/datasets/fixtures", json={"seed": 11}), 201)
    url = f"{DATA}/datasets/{store['id']}/universes/{fixtures.UNIVERSE}/snapshots"
    ok(client.post(url, json={"as_of": "2021-06-30"}), 201)
    assert (set(DATA_DIR.rglob("*")) if DATA_DIR.exists() else set()) == files
    assert data_store.catalog() == catalog
    options = client.get(f"{API}/options").json()
    assert all(not h["symbol"].startswith("SYN") for h in options["historical"])


def test_snapshots_have_their_own_limit_so_runs_never_block_fixtures(
    client, store, facts, monkeypatch
):
    monkeypatch.setitem(datasets.LIMITS, datasets.STORE, 2)
    monkeypatch.setitem(datasets.LIMITS, datasets.SNAPSHOT, 2)
    url = f"{DATA}/datasets/{store['id']}/universes/{facts['universe']}/snapshots"
    for as_of in ("2021-06-30", "2021-12-31"):
        ok(client.post(url, json={"as_of": as_of}), 201)
    full = client.post(url, json={"as_of": "2022-06-30"})
    assert full.status_code == 409 and "2 universe snapshots" in full.text
    # An existing snapshot is still returned, and stores keep their own room.
    ok(client.post(url, json={"as_of": "2021-06-30"}), 200)
    ok(client.post(f"{DATA}/datasets/fixtures", json={"seed": 12}), 201)
    full = client.post(f"{DATA}/datasets/fixtures", json={"seed": 13})
    assert full.status_code == 409 and "2 data stores" in full.text


def test_split_adjustment_makes_prices_continuous_and_volume_inverse(client, store, facts):
    for event, ratio in (("split", 2.0), ("reverse_split", 0.2), ("stock_dividend", 1.05)):
        sid, ex = facts[event]["security_id"], facts[event]["ex_date"]
        raw = series(client, store, sid, "raw")["bars"]
        adjusted = series(client, store, sid, "split_adjusted")
        assert facts[event]["action_id"] in adjusted["applied_actions"]
        bars = adjusted["bars"]
        x = next(i for i, b in enumerate(raw) if b["time"] == ex)
        raw_move = raw[x]["close"] / raw[x - 1]["close"]
        adjusted_move = bars[x]["close"] / bars[x - 1]["close"]
        # The raw close jumps by about 1 / ratio; the adjusted one moves like any day.
        assert abs(math.log(raw_move * ratio)) < 0.2, event
        assert abs(math.log(adjusted_move)) < 0.2, event
        if event != "stock_dividend":  # a 5% step can hide inside one day's move
            assert abs(math.log(raw_move)) > 0.5 > abs(math.log(adjusted_move)), event
        for r, a in zip(raw, bars):
            factor = 1 / ratio if r["time"] < ex else 1.0
            for field in ("open", "high", "low", "close"):
                assert a[field] == pytest.approx(r[field] * factor, rel=1e-12), (event, field)
            # Volume adjusts inversely: dollar volume is unchanged.
            assert a["volume"] == pytest.approx(r["volume"] / factor, rel=1e-12), event
            assert a["volume"] * a["close"] == pytest.approx(r["volume"] * r["close"], rel=1e-9)


def test_a_view_as_of_a_date_before_the_split_was_known_is_raw(client, store, facts):
    sid = facts["split"]["security_id"]
    announced = facts["split"]["published_at"][:10]
    for as_of in (before(announced), before(facts["split"]["ex_date"])):
        raw = series(client, store, sid, "raw", as_of)["bars"]
        adjusted = series(client, store, sid, "split_adjusted", as_of)
        assert facts["split"]["action_id"] not in adjusted["applied_actions"]
        assert adjusted["bars"] == raw
        assert raw[-1]["time"] <= as_of


def test_every_view_records_its_methodology_and_actions(client, store, facts):
    sid = facts["dividends"]["security_id"]
    seen = {}
    for view in VIEWS:
        body = series(client, store, sid, view)
        assert body["view"] == view and body["methodology"] == corporate_actions.METHODOLOGY[view]
        assert body["version"]["sha256"] == store_version(store["id"]).sha256
        seen[view] = set(body["applied_actions"])
    assert seen["raw"] == set()
    assert seen["split_adjusted"] == {facts["split"]["action_id"]}
    assert set(facts["dividends"]["action_ids"]) <= seen["dividend_adjusted"]
    assert seen["total_return"] == seen["dividend_adjusted"]


# ---------------------------------------------------------------- universes and identity


def test_a_delisted_security_is_in_the_universe_before_its_delisting_only(client, store, facts):
    universe, delisted = facts["universe"], facts["delisting"]["security_id"]
    ex = facts["delisting"]["ex_date"]
    assert delisted in members(client, store, universe, facts["delisting"]["last_session"])
    assert delisted in members(client, store, universe, before(ex))
    assert delisted not in members(client, store, universe, ex)
    assert delisted not in members(client, store, universe, "2022-12-30")

    # It stays in the security master, marked delisted, with its bars up to the end.
    url = f"{DATA}/datasets/{store['id']}/securities"
    listed = ok(client.get(url, params={"as_of": "2022-12-30"}))["securities"]
    entry = next(s for s in listed if s["security_id"] == delisted)
    assert entry["status"] == "delisted" and entry["delisted_on"] == ex
    body = series(client, store, delisted, "total_return")
    assert body["bars"][-1]["time"] == facts["delisting"]["last_session"]
    assert body["delisting"]["reason"] == "bankruptcy" and body["delisting"]["proceeds"] == 0.0
    # Before the delisting it is listed.
    listed = ok(client.get(url, params={"as_of": before(ex)}))["securities"]
    assert next(s for s in listed if s["security_id"] == delisted)["status"] == "listed"


def test_membership_changes_take_effect_on_their_dates_not_their_announcements(
    client, store, facts
):
    universe = facts["universe"]
    late = facts["late_listing"]
    assert late["security_id"] not in members(client, store, universe, before(late["added"]))
    assert late["security_id"] in members(client, store, universe, late["added"])
    removal = facts["announced_removal"]
    announced = removal["published_at"][:10]
    assert announced < removal["effective"]
    # Announced but not yet effective: still a member.
    assert removal["security_id"] in members(client, store, universe, announced)
    assert removal["security_id"] not in members(client, store, universe, removal["effective"])


def test_a_ticker_change_keeps_one_security_id(client, store, facts):
    change = facts["ticker_change"]
    url = f"{DATA}/datasets/{store['id']}/securities"

    def resolve(ticker, as_of):
        body = ok(client.get(url, params={"ticker": ticker, "as_of": as_of}))
        return [s["security_id"] for s in body["securities"]]

    old_day, new_day = before(change["ex_date"]), change["ex_date"]
    assert resolve(change["old"], old_day) == [change["security_id"]]
    assert resolve(change["new"], new_day) == [change["security_id"]]
    assert resolve(change["new"], old_day) == []
    assert resolve(change["old"], new_day) == []
    body = series(client, store, change["security_id"], "raw")
    times = [b["time"] for b in body["bars"]]
    assert times[0] < change["ex_date"] < times[-1]  # one history across the change
    assert [t["ticker"] for t in body["tickers"]] == [change["old"], change["new"]]
    assert body["tickers"][0]["valid_to"] == change["ex_date"]
    names = {
        m["security_id"]: m["ticker"]
        for m in ok(
            client.get(
                f"{DATA}/datasets/{store['id']}/universes/{facts['universe']}",
                params={"as_of": new_day},
            )
        )["members"]
    }
    assert names[change["security_id"]] == change["new"]


# ---------------------------------------------------------------- publication


def test_no_record_is_visible_before_its_publication(client, store, facts):
    revision = facts["revision"]
    original, revised = revision["original"], revision["revised"]
    url = f"{DATA}/datasets/{store['id']}/observations"

    def value(at: datetime):
        query = {"as_of": at.isoformat(), "security_id": revision["security_id"], "field": "eps"}
        body = ok(client.get(url, params=query))
        found = [o for o in body["observations"] if o["period"] == revision["period"]]
        for o in body["observations"]:
            assert datetime.fromisoformat(o["published_at"]) <= at
        return found[0]["value"] if found else None

    first = datetime.fromisoformat(original["published_at"])
    second = datetime.fromisoformat(revised["published_at"])
    tick = timedelta(microseconds=1)
    assert value(first - tick) is None
    assert value(first) == original["value"]
    assert value(second - tick) == original["value"]  # the revision is not yet public
    assert value(second) == revised["value"]
    assert value(END) == revised["value"]


def random_records(rng: random.Random, start: datetime):
    """Random observations, splits and memberships with known publication times."""
    seconds = 400 * 86400
    stamps = rng.sample(range(seconds), 60)  # distinct: no two revisions tie
    at = iter(start + timedelta(seconds=s) for s in stamps)
    observations, actions, membership = [], [], []
    for key in range(rng.randint(1, 6)):
        event = start + timedelta(days=rng.randint(0, 300))
        for n in range(rng.randint(1, 3)):
            published = next(at)
            effective = (
                published + timedelta(days=rng.randint(0, 30)) if rng.random() < 0.3 else None
            )
            observations.append(
                {
                    "id": f"obs-{key}-{n}",
                    "security_id": "rnd-1",
                    "field": "eps",
                    "period": f"P{key}",
                    "value": round(rng.uniform(-2, 2), 4),
                    "event_time": event.isoformat(),
                    "published_at": published.isoformat(),
                    "ingested_at": (published + timedelta(minutes=5)).isoformat()
                    if rng.random() < 0.7
                    else None,
                    "effective_at": effective.isoformat() if effective else None,
                }
            )
    sessions = [(start + timedelta(days=d)).date() for d in range(0, 400)]
    sessions = [d for d in sessions if d.weekday() < 5]
    for n in range(rng.randint(0, 3)):
        ex = rng.choice(sessions[1:])
        published = next(at)
        actions.append(
            {
                "id": f"split-{n}",
                "security_id": "rnd-1",
                "type": "split",
                "ex_date": ex.isoformat(),
                "published_at": published.isoformat(),
                "ingested_at": None,
                "ratio": rng.choice([2.0, 3.0, 1.5]),
                "amount": None,
                "new_ticker": None,
                "proceeds": None,
                "reason": None,
            }
        )
    for n in range(rng.randint(1, 4)):
        published = next(at)
        membership.append(
            {
                "id": f"m-{n}",
                "universe": "RND",
                "security_id": "rnd-1",
                "member": n % 2 == 0,
                "effective_at": (published + timedelta(days=rng.randint(0, 10))).isoformat(),
                "published_at": published.isoformat(),
                "ingested_at": None,
            }
        )
    bars = [
        {
            "security_id": "rnd-1",
            "time": d.isoformat(),
            "open": 10.0,
            "high": 10.5,
            "low": 9.5,
            "close": 10.0,
            "volume": 100,
        }
        for d in sessions
    ]
    return {
        "securities": [
            {
                "security_id": "rnd-1",
                "name": "Synthetic random",
                "currency": "USD",
                "asset_class": "equity",
                "listed_on": sessions[0].isoformat(),
            }
        ],
        "symbol_history": [
            {
                "security_id": "rnd-1",
                "ticker": "SYN.RND",
                "valid_from": sessions[0].isoformat(),
                "valid_to": None,
                "published_at": start.isoformat(),
            }
        ],
        "bars": bars,
        "actions": actions,
        "observations": observations,
        "membership": membership,
    }


def test_property_no_record_set_reveals_anything_before_its_publication():
    start = datetime(2020, 1, 1, tzinfo=UTC)
    owner = "test:property"
    for seed in range(20):
        rng = random.Random(seed)
        tables = random_records(rng, start)
        with Session(engine) as db:
            dataset = datasets.register_store(
                db, owner, tables, name=f"property-{seed}-{rng.random()}", settings={"seed": seed}
            )
        dataset_id = dataset["id"]
        for _ in range(12):
            at = start + timedelta(seconds=rng.randrange(-86400, 430 * 86400))
            with Session(engine) as db:
                got = datasets.observations(db, owner, dataset_id, at.isoformat())["observations"]
                view = datasets.series(
                    db, owner, dataset_id, "rnd-1", "split_adjusted", at.isoformat()
                )
                universe = datasets.universe(db, owner, dataset_id, "RND", at.isoformat())
            # Observations: exactly the latest visible revision of each key, never later.
            expected = {}
            for o in tables["observations"]:
                published = datetime.fromisoformat(o["published_at"])
                effective = o["effective_at"] and datetime.fromisoformat(o["effective_at"])
                if published <= at and (not effective or effective <= at):
                    best = expected.get(o["period"])
                    if best is None or published > datetime.fromisoformat(best["published_at"]):
                        expected[o["period"]] = o
            assert {o["period"]: o["value"] for o in got} == {
                k: v["value"] for k, v in expected.items()
            }, (seed, at)
            for o in got:
                assert datetime.fromisoformat(o["published_at"]) <= at
            # Actions: only those published and effective by `at` are applied.
            visible = {
                a["id"]
                for a in tables["actions"]
                if datetime.fromisoformat(a["published_at"]) <= at
                and a["ex_date"] <= at.date().isoformat()
                and a["ex_date"] > tables["bars"][0]["time"]
            }
            # An action changes every visible bar before its ex-date, so it is applied
            # as soon as it is visible and at least one earlier bar is.
            expected_applied = visible if view["bars"] else set()
            assert set(view["applied_actions"]) == expected_applied, (seed, at)
            # Membership: the latest visible event decides.
            events = [
                m
                for m in tables["membership"]
                if datetime.fromisoformat(m["published_at"]) <= at
                and datetime.fromisoformat(m["effective_at"]) <= at
            ]
            latest = (
                max(events, key=lambda m: datetime.fromisoformat(m["published_at"]))
                if events
                else None
            )
            assert ([m["security_id"] for m in universe["members"]] == ["rnd-1"]) == bool(
                latest and latest["member"]
            ), (seed, at)


# ---------------------------------------------------------------- quality rules


def corrupted(fixture, rule: str) -> dict:
    tables = copy.deepcopy(fixture.tables)
    bars = tables["bars"]
    if rule == "missing_values":
        bars[10]["close"] = None
    elif rule == "duplicates":
        bars.insert(21, dict(bars[20]))
    elif rule == "timestamp_order":
        bars[30], bars[31] = bars[31], bars[30]
    elif rule == "price_sanity":
        bars[40]["low"] = bars[40]["high"] + 1
    elif rule == "volume_sanity":
        bars[50]["volume"] = -5
    elif rule == "adjustment_consistency":
        split = next(a for a in tables["actions"] if a["type"] == "split")
        split["ratio"] = 3.0  # the prices moved by 2:1
    return tables


@pytest.mark.parametrize("rule", sorted(quality.DEFAULT_RULES))
def test_a_corrupted_copy_fails_each_rule(fixture, rule):
    result = quality.evaluate(corrupted(fixture, rule))
    statuses = {r["id"]: r for r in result["rules"]}
    assert statuses[rule]["status"] == "fail", statuses[rule]
    assert statuses[rule]["count"] >= 1 and statuses[rule]["examples"]
    assert result["status"] == "fail"


def test_other_timestamp_faults_are_caught(fixture):
    tables = copy.deepcopy(fixture.tables)
    observation = tables["observations"][0]
    observation["published_at"] = "2000-01-01T00:00:00+00:00"  # before its event
    result = quality.evaluate(tables)
    rule = next(r for r in result["rules"] if r["id"] == "timestamp_order")
    assert rule["status"] == "fail"
    tables = copy.deepcopy(fixture.tables)
    tables["actions"] = [a for a in tables["actions"] if a["type"] != "reverse_split"]
    result = quality.evaluate(tables)
    rule = next(r for r in result["rules"] if r["id"] == "adjustment_consistency")
    assert rule["status"] == "fail"  # a five-fold jump with no recorded action


def test_quality_results_are_stored_and_auditable(client, store, fixture):
    owner = owner_of(store["id"])
    with Session(engine) as db:
        bad = datasets.register_store(
            db,
            owner,
            corrupted(fixture, "price_sanity"),
            name="corrupted copy",
            settings={"corruption": "price_sanity"},
        )
    assert bad["quality"][0]["status"] == "fail"  # checked at registration
    url = f"{DATA}/datasets/{bad['id']}/quality"
    result = ok(client.post(url, json={}), 201)
    assert result["status"] == "fail"
    price = next(r for r in result["rules"] if r["id"] == "price_sanity")
    assert price["status"] == "fail" and price["examples"][0]["security_id"]
    with Session(engine) as db:
        stored = db.get(DataQualityResult, result["id"])
        assert stored.owner == owner and stored.dataset_id == bad["id"]
        assert stored.results["rules"] == result["rules"]
        assert stored.config_sha256 == result["config_sha256"]
    listed = ok(client.get(url))["results"]
    assert result["id"] in [r["id"] for r in listed]


def test_quality_rules_are_configurable(client, store, fixture):
    url = f"{DATA}/datasets/{store['id']}/quality"
    config = {
        "rules": [
            {"id": "volume_sanity", "params": {"spike_multiple": 1.01}},
            {"id": "price_sanity", "enabled": False},
        ]
    }
    result = ok(client.post(url, json=config), 201)
    rules = {r["id"]: r for r in result["rules"]}
    assert set(rules) == {"volume_sanity", "price_sanity"}
    assert rules["volume_sanity"]["status"] == "fail"
    assert rules["volume_sanity"]["params"]["spike_multiple"] == 1.01
    assert rules["price_sanity"]["status"] == "skipped"
    warn = {
        "rules": [{"id": "volume_sanity", "severity": "warn", "params": {"spike_multiple": 1.01}}]
    }
    assert ok(client.post(url, json=warn), 201)["status"] == "warn"
    for bad in (
        {"rules": [{"id": "no_such_rule"}]},
        {"rules": [{"id": "volume_sanity", "params": {"no_such_param": 1}}]},
    ):
        assert client.post(url, json=bad).status_code == 422
    # The default configuration, with its digest, is the documented one.
    default = ok(client.post(url, json={}), 201)
    assert default["config"] == quality.QualityConfig().model_dump(mode="json")
    assert default["status"] == "pass"


# ---------------------------------------------------------------- ownership


def test_another_owner_gets_404(client, store, facts):
    with TestClient(app) as other:
        sid = facts["split"]["security_id"]
        base = f"{DATA}/datasets/{store['id']}"
        for method, url, body in (
            ("get", base, None),
            ("get", f"{base}/securities", None),
            ("get", f"{base}/securities/{sid}/series", None),
            ("get", f"{base}/universes/{facts['universe']}", None),
            ("get", f"{base}/observations", None),
            ("get", f"{base}/quality", None),
            ("post", f"{base}/quality", {}),
            ("post", f"{base}/universes/{facts['universe']}/snapshots", {"as_of": "2021-06-30"}),
        ):
            response = getattr(other, method)(url, **({"json": body} if body is not None else {}))
            assert response.status_code == 404, (url, response.text)
        assert other.get(f"{DATA}/datasets").json()["datasets"] == []
        # Nor can another owner's research run read it.
        experiment = create(other, run=False)
        source = {
            "dataset_id": store["id"],
            "universe": facts["universe"],
            "as_of": "2021-06-30",
            "security_id": sid,
        }
        response = other.post(f"{API}/experiments/{experiment['id']}/runs", json={"store": source})
        assert response.status_code == 404, response.text
    assert client.get(f"{DATA}/datasets/no-such-id").status_code == 404
    assert client.get(f"{DATA}/datasets/{store['id']}/securities/nope/series").status_code == 404


def test_bad_queries_are_refused(client, store, facts):
    base = f"{DATA}/datasets/{store['id']}"
    sid = facts["split"]["security_id"]
    for url, params in (
        (f"{base}/securities/{sid}/series", {"view": "made_up"}),
        (f"{base}/securities/{sid}/series", {"as_of": "2021-02-30"}),
        (f"{base}/securities/{sid}/series", {"as_of": "2021-06-30T12:00:00"}),  # naive
    ):
        assert client.get(url, params=params).status_code == 422, params


# ---------------------------------------------------------------- snapshots and research runs


def test_a_universe_snapshot_is_a_dataset_version_with_lineage(client, store, facts):
    url = f"{DATA}/datasets/{store['id']}/universes/{facts['universe']}/snapshots"
    as_of = facts["delisting"]["ex_date"]
    snap = ok(client.post(url, json={"as_of": as_of, "view": "total_return"}), 201)
    again = ok(client.post(url, json={"as_of": as_of, "view": "total_return"}), 200)
    assert again["id"] == snap["id"]
    assert snap["kind"] == "universe_snapshot"
    (version,) = snap["versions"]
    parent = store_version(store["id"])
    assert version["lineage"]["parents"] == [
        {
            "dataset_id": store["id"],
            "version_id": parent.id,
            "key": parent.key,
            "version": parent.version,
            "sha256": parent.sha256,
        }
    ]
    steps = version["lineage"]["steps"]
    assert [s["step"] for s in steps] == ["universe_as_of", "adjust", "materialize"]
    assert steps[1]["view"] == "total_return"
    assert steps[1]["methodology"] == corporate_actions.METHODOLOGY["total_return"]
    members_now = members(client, store, facts["universe"], as_of)
    meta = version["meta"]
    assert [m["security_id"] for m in meta["members"]] == members_now
    assert facts["delisting"]["security_id"] not in members_now
    assert meta["universe"] == facts["universe"] and meta["view"] == "total_return"
    # Its bytes are kept and verified like an import's.
    data = artifacts.read_dataset(version["sha256"])
    assert hashlib.sha256(data).hexdigest() == version["sha256"]
    listed = ok(client.get(f"{DATA}/datasets"))["datasets"]
    assert {d["id"] for d in listed} == {store["id"], snap["id"]}


def test_a_research_run_reads_an_as_of_universe_snapshot(client, store, facts):
    experiment = create(client, run=False)
    sid = facts["split"]["security_id"]
    source = {
        "dataset_id": store["id"],
        "universe": facts["universe"],
        "as_of": "2022-12-30",
        "view": "total_return",
        "security_id": sid,
    }
    response = client.post(f"{API}/experiments/{experiment['id']}/runs", json={"store": source})
    assert response.status_code == 202, response.text
    run = finish(client, response.json()["id"])
    dataset = run["provenance"]["dataset"]
    assert dataset["kind"] == "universe_snapshot" and dataset["key"].startswith("snapshot:")
    assert dataset["synthetic"] is True and "Synthetic" in dataset["label"]
    assert dataset["store"] == {
        "dataset_id": store["id"],
        "universe": facts["universe"],
        "as_of": "2022-12-30T23:59:59.999999+00:00",
        "view": "total_return",
        "security_id": sid,
        "snapshot_dataset_id": dataset["store"]["snapshot_dataset_id"],
    }
    with Session(engine) as db:
        version = db.get(DatasetVersion, dataset["version_id"])
        assert version.kind == "universe_snapshot" and version.sha256 == dataset["version_sha256"]
    bars = series(client, store, sid, "total_return", "2022-12-30")["bars"]
    assert dataset["bars"] == len(bars) and dataset["end"] == bars[-1]["time"]
    # The frozen specification and its configuration digest are those of the same spec
    # on any data; the pin sits beside it.
    assert run["spec"]["experiment"] == experiment["spec"]
    assert run["provenance"]["config_sha256"] == SMALL_CONFIG_SHA256
    assert run["spec"]["dataset_version"]["security_id"] == sid
    # Nothing in the results comes from the specification's unread synthetic dataset: the
    # spec asks for an alternative path, but a snapshot is a single path of its own data.
    seeds = run["results"]["seeds"]
    assert seeds["dataset"] is None and seeds["alternative_paths"] == []
    assert seeds["random_timing"] != SMALL_CODE_SEED
    robustness = run["results"]["robustness"]["seeds"]
    assert robustness["status"] == "skipped" and "data-lab snapshot" in robustness["reason"]
    assert "Historical data" not in json.dumps(run["results"])
    note = client.get(f"{API}/experiments/{experiment['id']}/report").text
    assert "built from a labelled synthetic fixture: it is not historical" in note
    assert "Imported history" not in note

    # A rerun materializes the same snapshot again; a reproduction reads its bytes.
    rerun = client.post(f"{API}/runs/{run['id']}/rerun")
    assert rerun.status_code == 202, rerun.text
    rerun = finish(client, rerun.json()["id"])
    assert rerun["provenance"]["dataset"]["version_id"] == dataset["version_id"]
    assert rerun["reproduction"]["verdict"] == "identical"
    reproduced = client.post(f"{API}/runs/{run['id']}/reproduce")
    assert reproduced.status_code == 202, reproduced.text
    reproduced = finish(client, reproduced.json()["id"])
    assert reproduced["provenance"]["dataset"]["version_id"] == dataset["version_id"]
    assert reproduced["reproduction"]["verdict"] == "identical"


def test_a_run_on_a_security_outside_the_universe_is_refused(client, store, facts):
    experiment = create(client, run=False)
    source = {
        "dataset_id": store["id"],
        "universe": facts["universe"],
        "as_of": "2022-12-30",
        "security_id": facts["delisting"]["security_id"],  # delisted by then
    }
    response = client.post(f"{API}/experiments/{experiment['id']}/runs", json={"store": source})
    assert response.status_code == 422 and "not a member" in response.json()["detail"]
    # An ordinary run still needs no body.
    response = client.post(f"{API}/experiments/{experiment['id']}/runs")
    assert response.status_code == 202, response.text
    assert wait(client, response.json()["id"])["status"] == "completed"


# ---------------------------------------------------------------- migration


def test_revision_0004_adds_the_data_tables_to_earlier_and_legacy_databases(tmp_path):
    from alembic import command

    earlier = create_engine(f"sqlite:///{tmp_path / 'earlier.db'}")
    with earlier.begin() as connection:
        command.upgrade(migrations.config(connection), "0003")
    assert not set(DATA_TABLES) & set(inspect(earlier).get_table_names())
    assert initialize(earlier) == "upgraded"
    legacy = create_engine(f"sqlite:///{tmp_path / 'legacy.db'}")
    baseline = [SQLModel.metadata.tables[name] for name in migrations.BASELINE_TABLES]
    SQLModel.metadata.create_all(legacy, tables=baseline)
    assert initialize(legacy) == "adopted"
    for each in (earlier, legacy):
        assert set(DATA_TABLES) <= set(inspect(each).get_table_names())
        with each.connect() as connection:
            assert migrations.current(connection) == migrations.head()
            assert migrations.drift(connection) == []
        each.dispose()
    assert not set(DATA_TABLES) & set(migrations.BASELINE_TABLES)


def test_the_data_tables_are_self_contained():
    # Like artifact and researchjob: no foreign key; the service checks ownership
    # through dataset.owner, and DatasetVersion keeps its columns.
    for name in DATA_TABLES:
        assert not SQLModel.metadata.tables[name].foreign_keys, name
    assert {c.name for c in SQLModel.metadata.tables["datasetversion"].columns} == {
        "id",
        "key",
        "version",
        "sha256",
        "kind",
        "meta",
        "quality",
        "created_at",
    }
