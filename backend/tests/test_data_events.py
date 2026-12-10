"""Data lab: rights issues, spin-offs, mergers and acquisitions, and point-in-time sectors.

Everything runs on labelled synthetic fixtures (`domain/data/fixtures.py`): no real
market data, no vendor and no network.

- Each new action has a price adjustment factor (PAF) from the MSCI Corporate Events
  Methodology (May 2020, Appendix I), checked here against hand-computed numbers under
  every view: raw, split-adjusted, dividend-adjusted and total return.
- A factor that needs an ex-date close (the security's or another one's) applies only
  once that session has closed: nothing is computed from a price not yet known.
- The corporate-events fixture plants its raw prices from total returns, so the
  total-return view must recover them through every event (continuity), and its share
  counts must follow each event's terms (share-count consistency).
- Raw bars are never rewritten; each applied factor is recorded in lineage.
- A security's sector holds over an effective date range and is published at a time:
  a query as of an instant returns the classification in force then and published by
  then, never a later one.
"""

import hashlib
import math
import random
from datetime import datetime, timedelta, timezone

import pytest
from quanta.db import migrations
from quanta.db.models import CorporateAction, PitObservation, SectorClassification
from quanta.db.session import engine, initialize
from quanta.domain.data import corporate_actions, fixtures, quality, sectors
from quanta.services import artifacts
from sqlalchemy import create_engine, inspect
from sqlmodel import Session, SQLModel, select

DATA = "/api/v1/data"
UTC = timezone.utc
END = datetime(2030, 1, 1, tzinfo=UTC)


@pytest.fixture(scope="module")
def events():
    return fixtures.synthetic_corporate_events()


@pytest.fixture
def store(client) -> dict:
    """The corporate-events fixture loaded for this client's owner."""
    response = client.post(f"{DATA}/datasets/fixtures", json={"fixture": fixtures.EVENTS_NAME})
    assert response.status_code == 201, response.text
    return labelled(response.json())


def labelled(body: dict) -> dict:
    assert body["synthetic"] is True, body
    assert "Synthetic" in body["label"] and "not historical" in body["label"], body["label"]
    return body


def ok(response, status=200) -> dict:
    assert response.status_code == status, response.text
    return labelled(response.json())


def bar(time, close, security="hand"):
    return {
        "security_id": security,
        "time": time,
        "open": close,
        "high": close + 0.1,
        "low": close - 0.1,
        "close": close,
        "volume": 1000,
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
        "new_ticker": None,
        "proceeds": fields.get("proceeds"),
        "reason": fields.get("reason"),
        "price": fields.get("price"),
        "cash": fields.get("cash"),
        "other_security_id": fields.get("other"),
    }


def closes(view: dict) -> list[float]:
    return [b["close"] for b in view["bars"]]


def at(text: str) -> datetime:
    return datetime.fromisoformat(text)


# ---------------------------------------------------------------- the factors by hand


RIGHTS_BARS = [bar("2020-01-06", 19.50), bar("2020-01-07", 20.00), bar("2020-01-08", 18.40)]
# One new share for every four held (N = 0.25) at a subscription price S = 12.00.
RIGHTS = action("rights", "rights_issue", "2020-01-08", ratio=0.25, price=12.00)


def test_a_rights_issue_under_every_view_by_hand():
    # MSCI Appendix I, rights issue: PAF = [(P(t) * (SB + SI) - SI * Issue P) / SB] / P(t)
    # with SI / SB = N: (18.40 * 1.25 - 0.25 * 12.00) / 18.40 = 20.00 / 18.40.
    paf = (18.40 * 1.25 - 0.25 * 12.00) / 18.40
    raw = corporate_actions.adjust(RIGHTS_BARS, [RIGHTS], "raw", END)
    assert closes(raw) == [19.50, 20.00, 18.40] and raw["applied_actions"] == []
    # Not a change of share basis: the split-adjusted view leaves it alone.
    split = corporate_actions.adjust(RIGHTS_BARS, [RIGHTS], "split_adjusted", END)
    assert closes(split) == [19.50, 20.00, 18.40] and split["applied_actions"] == []
    # Dividend-adjusted: every price before the ex-date times 1 / PAF.
    dividend = corporate_actions.adjust(RIGHTS_BARS, [RIGHTS], "dividend_adjusted", END)
    assert closes(dividend) == pytest.approx([19.50 / paf, 20.00 / paf, 18.40], rel=1e-12)
    assert dividend["applied_actions"] == ["rights"]
    assert dividend["bars"][0]["high"] == pytest.approx(19.60 / paf, rel=1e-12)
    assert [b["volume"] for b in dividend["bars"]] == [1000] * 3
    # Total return: the rights are worth N * (P - S) = 0.25 * 6.40 = 1.60 a share on the
    # ex-date, so the holder's wealth is (18.40 + 1.60) / 20.00 = 1.0 of the day before.
    total = corporate_actions.adjust(RIGHTS_BARS, [RIGHTS], "total_return", END)
    assert closes(total) == pytest.approx([19.50, 20.00, 20.00], rel=1e-12)
    assert total["applied_actions"] == ["rights"]
    # The two views agree on the ex-day return, as they must for a distribution valued
    # at the ex-date close.
    assert closes(dividend)[2] / closes(dividend)[1] == pytest.approx(
        closes(total)[2] / closes(total)[1], rel=1e-12
    )
    factor = total["factors"]["rights"]
    assert factor["paf"] == pytest.approx(paf, rel=1e-12)
    assert factor["value_per_share"] == pytest.approx(1.60, rel=1e-12)
    assert factor["session"] == "2020-01-08" and factor["applied"] is True
    assert "MSCI" in factor["source"]


def test_a_rights_issue_out_of_the_money_has_no_factor():
    # MSCI: "If Issue P is < P(t) then ... else PAF=1".
    out = action("rights", "rights_issue", "2020-01-08", ratio=0.25, price=19.00)
    expensive = [bar("2020-01-07", 20.00), bar("2020-01-08", 18.40)]
    for view in ("dividend_adjusted", "total_return"):
        adjusted = corporate_actions.adjust(expensive, [out], view, END)
        assert adjusted["applied_actions"] == [], view
        assert adjusted["factors"]["rights"]["paf"] == 1.0
        assert adjusted["factors"]["rights"]["applied"] is False
    total = corporate_actions.adjust(expensive, [out], "total_return", END)
    assert closes(total) == pytest.approx([20.00, 18.40], rel=1e-12)


def test_a_spin_off_under_every_view_by_hand():
    parent = [bar("2020-01-06", 48.00), bar("2020-01-07", 50.00), bar("2020-01-08", 40.00)]
    child = {"kid": [bar("2020-01-08", 20.00, "kid"), bar("2020-01-09", 21.00, "kid")]}
    # Half a share of "kid" per share held (n = 0.5).
    spin = action("spin", "spin_off", "2020-01-08", ratio=0.5, other="kid")
    # MSCI Appendix I, spin-off traded on the ex-date:
    # PAF = [P(t) + Spun Off P(t) * Spun Off Shares Issued / Shares Before] / P(t)
    #     = (40.00 + 20.00 * 0.5) / 40.00 = 1.25
    split = corporate_actions.adjust(parent, [spin], "split_adjusted", END, child)
    assert closes(split) == [48.00, 50.00, 40.00] and split["applied_actions"] == []
    dividend = corporate_actions.adjust(parent, [spin], "dividend_adjusted", END, child)
    assert closes(dividend) == pytest.approx([48.00 / 1.25, 50.00 / 1.25, 40.00], rel=1e-12)
    total = corporate_actions.adjust(parent, [spin], "total_return", END, child)
    # (40.00 + 10.00) / 50.00 = 1: the holder kept its wealth through the spin-off.
    assert closes(total) == pytest.approx([48.00, 50.00, 50.00], rel=1e-12)
    assert total["factors"]["spin"]["paf"] == pytest.approx(1.25, rel=1e-12)
    assert total["factors"]["spin"]["inputs"]["other_close"] == 20.00

    # Without the spun-off security's ex-date close nothing can be computed: the action
    # is visible but not applied, and says why.
    alone = corporate_actions.adjust(parent, [spin], "total_return", END)
    assert alone["applied_actions"] == [] and closes(alone) == [48.00, 50.00, 40.00]
    assert alone["factors"]["spin"]["applied"] is False
    assert "spun-off" in alone["factors"]["spin"]["reason"]


@pytest.mark.parametrize(
    "terms, proceeds",
    [
        ({"cash": 33.00}, 33.00),  # cash
        ({"ratio": 0.75, "other": "acq"}, 0.75 * 44.00),  # stock
        ({"cash": 10.00, "ratio": 0.5, "other": "acq"}, 10.00 + 0.5 * 44.00),  # mixed
    ],
)
@pytest.mark.parametrize("kind", ["merger", "acquisition"])
def test_a_merger_or_acquisition_ends_the_target_at_the_deal_value(kind, terms, proceeds):
    target = [bar("2020-01-06", 29.00), bar("2020-01-07", 30.00)]
    acquirer = {"acq": [bar("2020-01-07", 43.00, "acq"), bar("2020-01-08", 44.00, "acq")]}
    deal = action("deal", kind, "2020-01-08", **terms)
    for view in corporate_actions.VIEWS:
        adjusted = corporate_actions.adjust(target, [deal], view, END, acquirer)
        # No bar is added and no earlier price moves: the target's history just ends.
        assert closes(adjusted) == pytest.approx([29.00, 30.00], rel=1e-12), view
        exit_ = adjusted["delisting"]
        assert exit_["type"] == kind and exit_["action_id"] == "deal"
        # MSCI §2.1.2: a target that stopped trading leaves at a price reflecting the
        # deal terms and the acquirer's market price: cash + ratio * acquirer close.
        assert exit_["proceeds"] == pytest.approx(proceeds, rel=1e-12), view
        assert exit_["delisting_return"] == pytest.approx(proceeds / 30.00 - 1, rel=1e-12)
        assert exit_["consideration"]["cash"] == terms.get("cash", 0.0)
        assert exit_["consideration"]["ratio"] == terms.get("ratio", 0.0)
    # Total-return continuity: the index's last value times the exit return is the value
    # of what one share became.
    total = corporate_actions.adjust(target, [deal], "total_return", END, acquirer)
    terminal = total["bars"][-1]["close"] * (1 + total["delisting"]["delisting_return"])
    assert terminal == pytest.approx(proceeds, rel=1e-12)


def test_a_factor_needing_an_ex_date_close_waits_for_that_close():
    # The rights issue is public and in effect from 00:00 on 2020-01-08, but its PAF
    # needs that day's close, known at 21:00 UTC. Before then nothing is applied.
    morning = at("2020-01-08T12:00:00+00:00")
    view = corporate_actions.adjust(RIGHTS_BARS, [RIGHTS], "dividend_adjusted", morning)
    assert view["applied_actions"] == [] and closes(view) == [19.50, 20.00]
    evening = at("2020-01-08T21:00:00+00:00")
    view = corporate_actions.adjust(RIGHTS_BARS, [RIGHTS], "dividend_adjusted", evening)
    assert view["applied_actions"] == ["rights"]

    # A merger's value needs the acquirer's close on the completion date.
    target = [bar("2020-01-07", 30.00)]
    acquirer = {"acq": [bar("2020-01-07", 43.00, "acq"), bar("2020-01-08", 44.00, "acq")]}
    deal = action("deal", "merger", "2020-01-08", cash=10.00, ratio=0.5, other="acq")
    early = corporate_actions.adjust(target, [deal], "total_return", morning, acquirer)
    assert early["delisting"]["proceeds"] is None
    assert early["delisting"]["delisting_return"] is None
    late = corporate_actions.adjust(target, [deal], "total_return", evening, acquirer)
    assert late["delisting"]["proceeds"] == pytest.approx(32.00)


def test_new_actions_announced_after_the_query_are_not_applied():
    early = at("2020-01-07T23:59:59+00:00")
    late = [{**RIGHTS, "published_at": "2020-01-09T12:00:00+00:00"}]
    for when in (early, at("2020-01-08T23:00:00+00:00")):
        view = corporate_actions.adjust(RIGHTS_BARS, late, "total_return", when)
        assert view["applied_actions"] == [] and view["factors"] == {}


# ---------------------------------------------------------------- the events fixture


def test_the_events_fixture_is_deterministic_synthetic_and_has_every_event(events):
    assert fixtures.synthetic_corporate_events().tables == events.tables
    assert "Synthetic" in fixtures.EVENTS_LABEL and "not historical" in fixtures.EVENTS_LABEL
    tables = events.tables
    assert all(s["name"].startswith("Synthetic") for s in tables["securities"])
    assert all(h["ticker"].startswith("SYN.") for h in tables["symbol_history"])
    types = {a["type"] for a in tables["actions"]}
    assert {"rights_issue", "spin_off", "merger", "acquisition"} <= types
    facts = events.facts
    assert {"rights_issue", "spin_off", "cash", "stock", "mixed"} <= set(facts)
    assert facts["cash"]["type"] == "acquisition" and facts["stock"]["type"] == "merger"


def test_the_events_fixture_passes_every_quality_rule(events):
    result = quality.evaluate(events.tables)
    failing = [r for r in result["rules"] if r["status"] != "pass"]
    assert failing == [] and result["status"] == "pass"


def _related(tables, security_id):
    others = {
        a["other_security_id"]
        for a in tables["actions"]
        if a["security_id"] == security_id and a.get("other_security_id")
    }
    return {o: [b for b in tables["bars"] if b["security_id"] == o] for o in others}


def test_total_return_is_continuous_through_every_event(events):
    # Raw prices were built from planted total returns: dividing a rights issue's value
    # and a spin-off's into the ex-date price. The total-return view must recover every
    # planted return from the raw records, through every ex-date.
    tables = events.tables
    for security_id, planted in events.returns.items():
        bars = [b for b in tables["bars"] if b["security_id"] == security_id]
        actions = [a for a in tables["actions"] if a["security_id"] == security_id]
        related = _related(tables, security_id)
        view = corporate_actions.adjust(bars, actions, "total_return", END, related)
        values = closes(view)
        recovered = [math.log(b / a) for a, b in zip(values, values[1:])]
        assert len(recovered) == len(planted), security_id
        assert max(abs(x - y) for x, y in zip(recovered, planted)) < 1e-3, security_id
        dividend = corporate_actions.adjust(bars, actions, "dividend_adjusted", END, related)
        for item in actions:
            if item["type"] not in corporate_actions.DISTRIBUTIONS:
                continue
            i = next(k for k, b in enumerate(bars) if b["time"] >= item["ex_date"])
            d, t = closes(dividend), values
            assert d[i] / d[i - 1] == pytest.approx(t[i] / t[i - 1], rel=1e-9), item["id"]


def test_every_merger_exit_equals_the_value_of_its_terms(events):
    tables = events.tables
    for key in ("cash", "stock", "mixed"):
        fact = events.facts[key]
        sid = fact["security_id"]
        bars = [b for b in tables["bars"] if b["security_id"] == sid]
        actions = [a for a in tables["actions"] if a["security_id"] == sid]
        related = _related(tables, sid)
        view = corporate_actions.adjust(bars, actions, "total_return", END, related)
        exit_ = view["delisting"]
        assert exit_["type"] == fact["type"] and exit_["ex_date"] == fact["ex_date"]
        assert bars[-1]["time"] < fact["ex_date"]  # it stopped trading before completion
        acquirer = {
            b["time"]: b["close"] for b in tables["bars"] if b["security_id"] == fact["acquirer"]
        }
        value = fact["cash"] + fact["ratio"] * (acquirer[fact["ex_date"]] if fact["ratio"] else 0)
        assert exit_["proceeds"] == pytest.approx(value, rel=1e-12), key
        assert math.log(value / bars[-1]["close"]) == pytest.approx(fact["exit_return"], abs=1e-3)


def _shares(tables, security_id) -> list[tuple[str, float]]:
    rows = [
        o
        for o in tables["observations"]
        if o["security_id"] == security_id and o["field"] == "shares_outstanding"
    ]
    return sorted((o["period"], o["value"]) for o in rows)


def test_share_counts_follow_each_events_terms(events):
    tables, facts = events.tables, events.facts
    # A rights issue taken up in full: SB + SI = SB * (1 + N).
    rights = facts["rights_issue"]
    (before, after) = _shares(tables, rights["security_id"])[-2:]
    assert after[0] == rights["ex_date"]
    assert after[1] == pytest.approx(before[1] * (1 + rights["ratio"]), rel=1e-12)
    # A spin-off: the parent's count is unchanged; the child's is n per parent share.
    spin = facts["spin_off"]
    parent = _shares(tables, spin["security_id"])
    assert len({v for _, v in parent}) == 1
    (child,) = _shares(tables, spin["child"])
    assert child == (spin["ex_date"], pytest.approx(parent[0][1] * spin["ratio"], rel=1e-12))
    # Mergers for stock add ratio * target shares to the acquirer; for cash, nothing.
    acquirer = dict(_shares(tables, facts["stock"]["acquirer"]))
    counts = sorted(acquirer.items())
    for key in ("cash", "stock", "mixed"):
        fact = facts[key]
        target = _shares(tables, fact["security_id"])[-1][1]
        previous = [v for day, v in counts if day < fact["ex_date"]][-1]
        now = acquirer.get(fact["ex_date"], previous)
        assert now == pytest.approx(previous + fact["ratio"] * target, rel=1e-12), key
    # One share held before an event: what it is after (corporate_actions.entitlement).
    held = corporate_actions.entitlement(
        next(a for a in tables["actions"] if a["id"] == facts["mixed"]["action_id"])
    )
    assert held == {
        facts["mixed"]["security_id"]: 0.0,
        facts["mixed"]["acquirer"]: facts["mixed"]["ratio"],
        "cash": facts["mixed"]["cash"],
    }


# ---------------------------------------------------------------- the store over HTTP


def test_the_events_fixture_loads_beside_the_equities_one(client, store):
    again = client.post(f"{DATA}/datasets/fixtures", json={"fixture": fixtures.EVENTS_NAME})
    assert again.status_code == 200 and again.json()["id"] == store["id"]
    equities = ok(client.post(f"{DATA}/datasets/fixtures", json={}), 201)
    assert equities["id"] != store["id"] and equities["name"].startswith(fixtures.NAME)
    assert store["name"].startswith(fixtures.EVENTS_NAME)
    bad = client.post(f"{DATA}/datasets/fixtures", json={"fixture": "nope"})
    assert bad.status_code == 422


def test_raw_bars_are_byte_identical_after_every_view_of_the_new_actions(client, store, events):
    version = store["versions"][-1]
    sha = version["meta"]["bars"]["sha256"]
    before = artifacts.read_dataset(sha)
    for fact in ("rights_issue", "spin_off"):
        sid = events.facts[fact]["security_id"]
        for view in corporate_actions.VIEWS:
            url = f"{DATA}/datasets/{store['id']}/securities/{sid}/series"
            body = ok(client.get(url, params={"view": view}))
            if view in ("dividend_adjusted", "total_return"):
                assert events.facts[fact]["action_id"] in body["applied_actions"], view
    assert hashlib.sha256(artifacts.read_dataset(sha)).digest() == hashlib.sha256(before).digest()
    with Session(engine) as db:
        stored = db.exec(select(CorporateAction).where(CorporateAction.dataset_id == store["id"]))
        kinds = {a.type for a in stored}
    assert {"rights_issue", "spin_off", "merger", "acquisition"} <= kinds


def test_a_merged_target_leaves_its_universe_and_the_master_says_so(client, store, events):
    fact = events.facts["stock"]
    url = f"{DATA}/datasets/{store['id']}/universes/{fixtures.EVENTS_UNIVERSE}"
    day_before = (datetime.fromisoformat(fact["ex_date"]) - timedelta(days=1)).date().isoformat()
    then = ok(client.get(url, params={"as_of": day_before}))
    after = ok(client.get(url, params={"as_of": fact["ex_date"]}))
    assert fact["security_id"] in {m["security_id"] for m in then["members"]}
    assert fact["security_id"] not in {m["security_id"] for m in after["members"]}
    master = ok(
        client.get(f"{DATA}/datasets/{store['id']}/securities", params={"as_of": fact["ex_date"]})
    )
    found = next(s for s in master["securities"] if s["security_id"] == fact["security_id"])
    assert found["status"] == "delisted" and found["delisted_on"] == fact["ex_date"]
    series = ok(
        client.get(
            f"{DATA}/datasets/{store['id']}/securities/{fact['security_id']}/series",
            params={"view": "total_return"},
        )
    )
    assert series["delisting"]["type"] == "merger"
    assert series["delisting"]["consideration"]["acquirer"] == fact["acquirer"]


def test_a_snapshot_records_each_new_factor_in_its_lineage(client, store, events):
    url = f"{DATA}/datasets/{store['id']}/universes/{fixtures.EVENTS_UNIVERSE}/snapshots"
    snap = ok(client.post(url, json={"as_of": "2021-12-31", "view": "total_return"}), 201)
    steps = {s["step"]: s for s in snap["versions"][-1]["lineage"]["steps"]}
    applied = steps["adjust"]["applied_actions"]
    factors = steps["adjust"]["factors"]
    for fact in ("rights_issue", "spin_off"):
        sid, action_id = events.facts[fact]["security_id"], events.facts[fact]["action_id"]
        assert action_id in applied[sid]
        assert factors[sid][action_id]["paf"] > 1
        assert "MSCI" in factors[sid][action_id]["source"]


# ---------------------------------------------------------------- sectors


def sector(id, sid, name, start, published, end=None, ingested=None):
    return {
        "id": id,
        "security_id": sid,
        "scheme": "SYN-SECTORS",
        "sector": name,
        "effective_from": start,
        "effective_to": end,
        "published_at": published,
        "ingested_at": ingested,
    }


LATE = [
    sector("a0", "s1", "Energy", "2021-01-04", "2021-01-04T00:00:00+00:00"),
    # Reclassified from 2021-06-01, but published only on 2021-06-15; the original
    # interval is closed by a revision published at the same time.
    sector("a0r1", "s1", "Energy", "2021-01-04", "2021-06-15T12:00:00+00:00", end="2021-06-01"),
    sector("a1", "s1", "Utilities", "2021-06-01", "2021-06-15T12:00:00+00:00"),
]


def _in_force(rows, when) -> dict:
    return {r["security_id"]: r["sector"] for r in sectors.in_force(rows, at(when))}


def test_a_late_published_reclassification_is_not_seen_before_its_publication():
    assert _in_force(LATE, "2021-05-31T23:00:00+00:00") == {"s1": "Energy"}
    # In force since 06-01 but not public until 06-15: a query on 06-10 still sees Energy.
    assert _in_force(LATE, "2021-06-10T23:59:59+00:00") == {"s1": "Energy"}
    assert _in_force(LATE, "2021-06-15T11:59:59+00:00") == {"s1": "Energy"}
    assert _in_force(LATE, "2021-06-16T00:00:00+00:00") == {"s1": "Utilities"}
    # Before its first effective date the security has no sector.
    assert _in_force(LATE, "2021-01-03T23:59:59+00:00") == {}


def test_a_published_future_classification_applies_from_its_effective_date():
    rows = [
        sector("b0", "s2", "Materials", "2021-01-04", "2021-01-04T00:00:00+00:00"),
        sector("b1", "s2", "Industrials", "2021-03-01", "2021-02-01T12:00:00+00:00"),
    ]
    assert _in_force(rows, "2021-02-15T12:00:00+00:00") == {"s2": "Materials"}
    assert _in_force(rows, "2021-03-01T00:00:00+00:00") == {"s2": "Industrials"}
    # The latest effective start wins among the classifications in force.
    found = sectors.in_force(rows, at("2021-03-02T00:00:00+00:00"))
    assert [r["id"] for r in found] == ["b1"]


def test_property_no_sector_query_reveals_anything_published_later():
    rng = random.Random(11)
    start = datetime(2021, 1, 4, tzinfo=UTC)
    for _ in range(200):
        rows = []
        for i in range(rng.randint(1, 6)):
            effective = start + timedelta(days=rng.randint(0, 60))
            published = effective + timedelta(days=rng.randint(-20, 20), hours=rng.randint(0, 23))
            rows.append(
                sector(
                    f"r{i}",
                    "s",
                    rng.choice(["A", "B", "C"]),
                    effective.date().isoformat(),
                    published.isoformat(),
                    ingested=(published + timedelta(minutes=i)).isoformat(),
                )
            )
        when = start + timedelta(days=rng.randint(0, 90), hours=rng.randint(0, 23))
        found = sectors.in_force(rows, when)
        assert len(found) <= 1
        for row in found:
            assert datetime.fromisoformat(row["published_at"]) <= when
            assert row["effective_from"] <= when.date().isoformat()
        # Removing every record published after `when` changes nothing.
        known = [r for r in rows if datetime.fromisoformat(r["published_at"]) <= when]
        assert sectors.in_force(known, when) == found


def test_the_fixture_sectors_are_point_in_time_over_http(client):
    store = ok(client.post(f"{DATA}/datasets/fixtures", json={}), 201)
    late = fixtures.synthetic_equities().facts["sector_late"]
    url = f"{DATA}/datasets/{store['id']}/sectors"
    before = ok(client.get(url, params={"as_of": late["between"]}))
    after = ok(client.get(url, params={"as_of": late["published_at"][:10]}))

    def of(body):
        return {s["security_id"]: s["sector"] for s in body["sectors"]}

    assert of(before)[late["security_id"]] == late["old"]
    assert of(after)[late["security_id"]] == late["new"]
    assert before["schemes"] == [fixtures.SECTOR_SCHEME]
    assert "not GICS" in before["scheme_label"]
    assert all(s["published_at"] <= before["as_of"] for s in before["sectors"])
    one = ok(client.get(url, params={"as_of": "2022-12-30", "security_id": late["security_id"]}))
    assert [s["security_id"] for s in one["sectors"]] == [late["security_id"]]
    assert one["sectors"][0]["ticker"]
    with Session(engine) as db:
        rows = db.exec(
            select(SectorClassification).where(SectorClassification.dataset_id == store["id"])
        ).all()
    assert rows and all(r.scheme == fixtures.SECTOR_SCHEME for r in rows)
    with pytest.raises(AssertionError):
        ok(client.get(url, params={"as_of": "not-a-date"}))


def test_another_owner_gets_404_for_sectors(client, store):
    from fastapi.testclient import TestClient
    from quanta.main import app

    with TestClient(app) as other:
        response = other.get(f"{DATA}/datasets/{store['id']}/sectors")
        assert response.status_code == 404


# ---------------------------------------------------------------- migration


def test_revision_0009_adds_sectors_and_action_terms_to_an_older_database(tmp_path):
    from alembic import command

    earlier = create_engine(f"sqlite:///{tmp_path / 'earlier.db'}")
    with earlier.begin() as connection:
        command.upgrade(migrations.config(connection), "0008")
    assert "sectorclassification" not in inspect(earlier).get_table_names()
    assert initialize(earlier) == "upgraded"
    tables = inspect(earlier).get_table_names()
    assert "sectorclassification" in tables
    columns = {c["name"] for c in inspect(earlier).get_columns("corporateaction")}
    assert {"price", "cash", "other_security_id", "version"} <= columns
    assert "version" in {c["name"] for c in inspect(earlier).get_columns("pitobservation")}
    with earlier.connect() as connection:
        assert migrations.current(connection) == migrations.head()
        assert migrations.drift(connection) == []
    earlier.dispose()
    assert not SQLModel.metadata.tables["sectorclassification"].foreign_keys
    # Old rows read back with the new columns empty.
    assert (
        CorporateAction(
            dataset_id="d",
            id="a",
            security_id="s",
            type="split",
            ex_date="2020-01-02",
            published_at="2020-01-01T00:00:00+00:00",
            ratio=2.0,
        ).version
        is None
    )
    assert PitObservation.model_fields["version"].default is None
