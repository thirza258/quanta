"""Point-in-time selection (quanta.domain.data.pit).

Expected results are recomputed here by brute force over the same records, never by
calling the code under test twice.
"""

import itertools
import random
from datetime import datetime, timedelta, timezone

import pytest
from quanta.domain.data.pit import AmbiguousRevision, Revision, as_of

T0 = datetime(2026, 1, 1, tzinfo=timezone.utc)
EPS = "ACME:eps:2025Q4"


def day(n: float) -> datetime:
    return T0 + timedelta(days=n)


def record(value, published, *, key=EPS, event=None, ingested=None, effective=None):
    return Revision(
        key=key,
        value=value,
        event_time=event or day(-1),
        published_at=published,
        ingested_at=ingested,
        effective_at=effective,
    )


def test_a_record_published_after_the_instant_is_never_returned():
    # The quarter ended on day -1; the report became public on day 40.
    report = record(1.10, day(40))
    assert as_of([report], EPS, day(39)) is None
    assert as_of([report], EPS, day(40) - timedelta(microseconds=1)) is None
    assert as_of([report], EPS, day(40)) == report  # public at that instant
    assert as_of([report], EPS, day(400)) == report
    assert as_of([report], "ACME:eps:2026Q1", day(400)) is None
    assert as_of([], EPS, day(400)) is None


def test_a_revision_replaces_the_original_only_after_its_own_publication():
    original = record(1.10, day(40))
    restated = record(0.95, day(100))  # the same quarter, restated later
    for records in ([original, restated], [restated, original]):
        assert as_of(records, EPS, day(39)) is None
        assert as_of(records, EPS, day(60)) == original
        assert as_of(records, EPS, day(99)) == original
        assert as_of(records, EPS, day(100)) == restated
        assert as_of(records, EPS, day(500)) == restated


def test_effective_time_is_respected():
    key = "INDEX:ACME"
    outside = record("not a member", day(0), key=key)
    # An addition announced on day 10 that takes effect on day 30.
    joins = record("member", day(10), key=key, effective=day(30))
    assert as_of([outside, joins], key, day(20)) == outside
    assert as_of([outside, joins], key, day(30)) == joins
    # A correction published on day 50 that applies from day 5: it is never visible
    # before day 50, even though it describes an earlier date.
    corrected = record("member since day 5", day(50), key=key, effective=day(5))
    records = [outside, joins, corrected]
    assert as_of(records, key, day(49)) == joins
    assert as_of(records, key, day(50)) == corrected
    # Not yet effective and nothing earlier: nothing is known.
    assert as_of([joins], key, day(20)) is None


def test_ordering_is_deterministic():
    published = day(10)
    unknown = record("unknown ingestion", published)
    early = record("early", published, ingested=published + timedelta(hours=1))
    late = record("late", published, ingested=published + timedelta(hours=2))
    # Same publication instant: the later ingestion wins, and a record whose ingestion
    # time is unknown loses to one whose ingestion time is known, in any input order.
    for records in itertools.permutations([unknown, early, late]):
        assert as_of(records, EPS, day(11)) == late
    assert as_of([unknown, early], EPS, day(11)) == early
    # An exact duplicate is the same record.
    assert as_of([late, late], EPS, day(11)) == late
    # Two different values with every time equal cannot be ordered: refused.
    clash = record("other value", published, ingested=late.ingested_at)
    with pytest.raises(AmbiguousRevision, match=EPS):
        as_of([late, clash], EPS, day(11))
    # But the tie only matters when both are the latest visible revision.
    assert as_of([late, clash, record("newer", day(12))], EPS, day(13)).value == "newer"


def test_times_must_carry_a_time_zone():
    naive = datetime(2026, 1, 1)
    with pytest.raises(ValueError, match="time zone"):
        record(1, naive)
    with pytest.raises(ValueError, match="time zone"):
        record(1, day(1), ingested=naive)
    with pytest.raises(ValueError, match="time zone"):
        as_of([record(1, day(1))], EPS, naive)
    with pytest.raises(TypeError):
        record(1, "2026-01-01")


def brute_force(records, key, at):
    visible = [
        r
        for r in records
        if r.key == key
        and r.published_at <= at
        and (r.effective_at is None or r.effective_at <= at)
    ]
    if not visible:
        return None
    return max(visible, key=lambda r: (r.published_at, r.ingested_at))


def test_no_returned_record_is_published_after_the_instant():
    rng = random.Random(20261209)
    checked = 0
    for _ in range(400):
        keys = [f"K{i}" for i in range(rng.randint(1, 4))]
        records = []
        for serial in range(rng.randint(0, 25)):
            published = day(rng.randint(0, 60))
            records.append(
                Revision(
                    key=rng.choice(keys),
                    value=serial,
                    event_time=published - timedelta(days=rng.randint(0, 90)),
                    published_at=published,
                    # Unique per record, so publication ties are always broken.
                    ingested_at=published + timedelta(minutes=serial),
                    effective_at=rng.choice([None, day(rng.randint(-10, 90))]),
                )
            )
        shuffled = records[:]
        rng.shuffle(shuffled)
        at = day(rng.randint(-5, 95))
        for key in keys:
            found = as_of(records, key, at)
            assert found == as_of(shuffled, key, at) == brute_force(records, key, at)
            if found is not None:
                checked += 1
                assert found.key == key and found.published_at <= at
                assert found.effective_at is None or found.effective_at <= at
    assert checked > 300  # the loop exercised real selections, not only empty ones
