"""Layers of intraday events and macro series on an ingested store (build-queue item 15).

Trades, quotes, order-book levels, economic indicators and interest rates are ingested
into a store as a new version that keeps one Parquet file per kind
(services/datasets.register_layer, domain/data/ingest_events.py).
"""

import pytest
from quanta.db.models import DatasetVersion
from quanta.domain.data import ingest, ingest_events
from quanta.services import adapters, blob_store, datasets
from test_data_ingestion import bar_row, completed_job, csv_rows, days, detail, upload

DATA = "/api/v1/data"


def text(header: str, *rows: str) -> bytes:
    return (header + "\n" + "".join(r + "\n" for r in rows)).encode()


@pytest.fixture()
def store(client) -> dict:
    """An ingested store of bars: the dataset every layer goes into."""
    rows = [bar_row(d, 10 + i, "LAY.A") for i, d in enumerate(days(5))]
    job = completed_job(client, csv_rows(*rows), name=f"layers-{id(client)}")
    return {"id": job["dataset_id"], "number": job["version"]["number"]}


def layer(client, store, kind, **params):
    response = client.get(f"{DATA}/datasets/{store['id']}/layers/{kind}", params=params)
    assert response.status_code == 200, response.text
    return response.json()


def versions(client, store):
    return detail(client, store["id"])["versions"]


TRADES = text(
    "time,symbol,price,size,side,trade_id",
    "2024-01-02T14:30:00.123456Z,LAY.A,10.5,100,buy,t1",
    "2024-01-02T14:30:00.5Z,LAY.A,10.6,50,S,t2",
    "1704206400123456789,LAY.A,10.7,10,,t3",  # epoch nanoseconds: 2024-01-02T14:40:00.123456
    "1704206460000,LAY.B,20.0,5,,",  # epoch milliseconds, no id
    "2024-01-02,LAY.A,10.0,1,,t4",  # a bare date: not a tick
    "2024-01-02T14:31:00Z,LAY.A,-1,1,,t5",  # negative price
    "2024-01-02T14:31:00Z,LAY.A,10.0,0,,t6",  # zero size
    "2024-01-02T14:30:00.123456Z,LAY.A,10.5,100,buy,t1",  # exact repeat
    "2024-01-02T14:32:00Z,LAY.A,10.9,100,buy,t1",  # same id, other values
)


def test_trades_are_ticks_with_microseconds_dead_letters_and_their_own_layer(client, store):
    job = completed_job(client, TRADES, kind="trades", dataset_id=store["id"])
    assert job["version"]["number"] == store["number"] + 1
    assert job["stats"]["accepted"] == 4 and job["stats"]["converted"] == 1
    letters = client.get(f"{DATA}/jobs/{job['id']}/dead-letters").json()
    assert letters["counts"] == {
        "bad_price": 1,
        "bad_size": 1,
        "date_only": 1,
        "duplicate_conflict": 1,
    }
    found = layer(client, store, "trades")
    rows = found["rows"]
    assert found["total"] == 4 and found["layer"]["rows"] == 4
    assert [(r["security_id"], r["time"], r["side"]) for r in rows] == [
        ("LAY.A", "2024-01-02T14:30:00.123456+00:00", "buy"),
        ("LAY.A", "2024-01-02T14:30:00.500000+00:00", "sell"),
        ("LAY.A", "2024-01-02T14:40:00.123456+00:00", "unknown"),
        ("LAY.B", "2024-01-02T14:41:00.000000+00:00", "unknown"),
    ]
    assert all(r["ingested_at"] for r in rows)
    window = layer(
        client, store, "trades", security_id="LAY.A",
        start="2024-01-02T14:30:00.2Z", end="2024-01-02T14:40:00.123456Z",
    )  # fmt: skip
    assert [r["trade_id"] for r in window["rows"]] == ["t2"]
    # The store's bars are untouched and the layer is listed on the version.
    latest = versions(client, store)[-1]
    assert latest["meta"]["layers"]["trades"]["rows"] == 4
    assert latest["meta"]["bars"] == versions(client, store)[0]["meta"]["bars"]
    steps = [s["step"] for s in latest["lineage"]["steps"]]
    assert "store_layer" in steps and "stamp_ingestion_time" in steps


def test_the_same_file_again_registers_nothing_and_keeps_first_ingestion_times(client, store):
    first = completed_job(client, TRADES, kind="trades", dataset_id=store["id"])
    before = layer(client, store, "trades")["rows"]
    again = completed_job(client, TRADES, kind="trades", dataset_id=store["id"])
    assert again["version"]["number"] == first["version"]["number"]
    assert again["unchanged"] is True
    assert layer(client, store, "trades")["rows"] == before
    # One new trade: a new version, and the old records keep their first ingestion time.
    more = TRADES + b"2024-01-02T15:00:00Z,LAY.A,11,1,,t9\n"
    third = completed_job(client, more, kind="trades", dataset_id=store["id"])
    assert third["version"]["number"] == first["version"]["number"] + 1
    after = {r["trade_id"]: r["ingested_at"] for r in layer(client, store, "trades")["rows"]}
    assert all(after[r["trade_id"]] == r["ingested_at"] for r in before if r["trade_id"])


SAMPLES = {
    "trades": TRADES,
    "quotes": text(
        "time,symbol,bid,ask,bid_size,ask_size,venue",
        "2024-01-02T14:30:00.25Z,LAY.A,10.0,10.1,5,5,X",
        "2024-01-02T14:30:01Z,LAY.A,10.1,10.1,5,5,",
    ),
    "book": text(
        "time,symbol,side,level,price,size",
        "2024-01-02T14:30:00Z,LAY.A,bid,1,10.0,5",
        "2024-01-02T14:30:00Z,LAY.A,ask,1,10.1,4",
        "2024-01-02T14:30:00Z,LAY.A,ask,2,10.2,6",
    ),
    "indicators": text(
        "series_id,period,value,event_time,published_at,effective_at,unit",
        "CPI,2024-01,3.1,2024-01-31,2024-02-13T13:30:00Z,2024-02-01,pct",
        "CPI,2024-01,3.2,2024-01-31,2024-03-12,,",
    ),
    "rates": text(
        "curve_id,tenor,as_of,value,published_at",
        "USD-OIS,O/N,2024-01-02,5.31,2024-01-02T22:00:00Z",
        "USD-OIS,18M,2024-01-02,4.75,2024-01-02",
    ),
    "fx": text(
        "pair,time,rate,bid,ask,fixing",
        "EUR/USD,2024-01-02T16:00:00Z,1.0945,1.0944,1.0946,WMR16",
        "usdjpy,2024-01-02,141.1,,,",
    ),
    "commodities": text(
        "commodity,delivery,as_of,price,unit,venue",
        "CL,2020-05,2020-04-20,-37.63,USD/bbl,NYMEX",
        "GC,,2024-01-02,2063.7,USD/oz,",
    ),
}


@pytest.mark.parametrize("kind", sorted(SAMPLES))
def test_every_kind_ingested_again_is_unchanged(client, store, kind):
    first = completed_job(client, SAMPLES[kind], kind=kind, dataset_id=store["id"])
    assert first["unchanged"] is False
    rows = layer(client, store, kind)["rows"]
    again = completed_job(client, SAMPLES[kind], kind=kind, dataset_id=store["id"])
    assert again["unchanged"] is True
    assert again["version"]["number"] == first["version"]["number"]
    assert layer(client, store, kind)["rows"] == rows


def test_quotes_count_crossed_and_locked_markets_without_rejecting_them(client, store):
    data = text(
        "time,symbol,bid,ask,bid_size,ask_size",
        "2024-01-02T14:30:00Z,LAY.A,10.0,10.1,5,5",
        "2024-01-02T14:30:01Z,LAY.A,10.2,10.1,5,5",  # crossed
        "2024-01-02T14:30:02Z,LAY.A,10.1,10.1,5,5",  # locked
        "2024-01-02T14:30:03Z,LAY.A,0,10.1,5,5",  # bad bid
    )
    job = completed_job(client, data, kind="quotes", dataset_id=store["id"])
    assert job["stats"]["accepted"] == 3
    check = next(s for s in versions(client, store)[-1]["lineage"]["steps"] if s["step"] == "check")
    assert check["counts"] == {"crossed": 1, "locked": 1}


def test_book_snapshots_are_levels_checked_per_snapshot(client, store):
    data = text(
        "time,symbol,side,level,price,size",
        "2024-01-02T14:30:00Z,LAY.A,bid,1,10.0,5",
        "2024-01-02T14:30:00Z,LAY.A,bid,2,9.9,7",
        "2024-01-02T14:30:00Z,LAY.A,ask,1,10.1,4",
        "2024-01-02T14:30:00Z,LAY.A,ask,2,10.2,6",
        "2024-01-02T14:30:01Z,LAY.A,bid,1,10.0,5",
        "2024-01-02T14:30:01Z,LAY.A,bid,3,10.1,5",  # a gap, and a bid that rises
        "2024-01-02T14:30:01Z,LAY.A,ask,1,9.9,5",  # crossed with the best bid
        "2024-01-02T14:30:01Z,LAY.A,middle,1,9.9,5",  # not a side
        "2024-01-02T14:30:01Z,LAY.A,ask,0,9.9,5",  # not a level
    )
    job = completed_job(client, data, kind="book", dataset_id=store["id"])
    assert job["stats"]["accepted"] == 7
    check = next(s for s in versions(client, store)[-1]["lineage"]["steps"] if s["step"] == "check")
    assert check["counts"] == {
        "snapshots": 2,
        "level_gaps": 1,
        "unordered_levels": 1,
        "crossed_snapshots": 1,
    }
    rows = layer(client, store, "book", start="2024-01-02T14:30:00Z", end="2024-01-02T14:30:01Z")
    assert [(r["side"], r["level"]) for r in rows["rows"]] == [
        ("ask", 1), ("ask", 2), ("bid", 1), ("bid", 2),
    ]  # fmt: skip


def test_indicator_revisions_are_point_in_time(client, store):
    data = text(
        "series_id,period,value,event_time,published_at",
        "CPI,2024-01,3.1,2024-01-31,2024-02-13T13:30:00Z",
        "CPI,2024-01,3.2,2024-01-31,2024-03-12T12:30:00Z",  # a revision
        "GDP,2023Q4,3.3,2023-12-31,2024-01-25",
    )
    completed_job(client, data, kind="indicators", dataset_id=store["id"])

    def cpi(as_of):
        rows = layer(client, store, "indicators", series="CPI", as_of=as_of)["rows"]
        return [r["value"] for r in rows]

    assert cpi("2024-02-13T13:29:59Z") == []
    assert cpi("2024-02-14") == [3.1]
    assert cpi("2024-03-12T12:30:00Z") == [3.2]
    everything = layer(client, store, "indicators", as_of="2024-01-25")["rows"]
    gdp = [r for r in everything if r["series_id"] == "GDP"]
    assert gdp[0]["published_at"].startswith("2024-01-25T23:59:59.999999")
    assert all(r["ingested_at"] for r in everything)


def test_rates_are_stored_as_decimals_with_tenors_in_years(client, store):
    data = text(
        "curve_id,tenor,as_of,value,published_at",
        "USD-OIS,ON,2024-01-02,5.31,2024-01-02T22:00:00Z",
        "USD-OIS,3M,2024-01-02,5.25,2024-01-02T22:00:00Z",
        "USD-OIS,10Y,2024-01-02,3.90,2024-01-02T22:00:00Z",
        "USD-OIS,10Y,2024-01-02,3.95,2024-01-03T09:00:00Z",  # a correction
        "USD-OIS,10Q,2024-01-02,3.95,2024-01-02T22:00:00Z",  # not a tenor
    )
    job = completed_job(client, data, kind="rates", dataset_id=store["id"])
    assert job["stats"]["accepted"] == 4
    curve = layer(client, store, "rates", series="USD-OIS", as_of="2024-01-02T23:00:00Z")["rows"]
    assert [(r["tenor"], r["value"]) for r in curve] == [
        ("ON", 0.0531), ("3M", 0.0525), ("10Y", 0.039),
    ]  # fmt: skip
    assert curve[0]["years"] == pytest.approx(1 / 365) and curve[1]["years"] == 0.25
    later = layer(client, store, "rates", series="USD-OIS", as_of="2024-01-04")["rows"]
    assert later[-1]["value"] == 0.0395
    settings = versions(client, store)[-1]["lineage"]["settings"]
    assert settings["kind"] == "rates" and settings["rate_unit"] == "percent"


def test_rates_in_basis_points(client, store):
    data = text("curve_id,tenor,as_of,value,published_at", "EUR-6M,1Y,2024-01-02,350,2024-01-02")
    completed_job(client, data, kind="rates", dataset_id=store["id"], rate_unit="bps")
    (row,) = layer(client, store, "rates", as_of="2024-01-03")["rows"]
    assert row["value"] == 0.035


def test_fx_rates_are_pairs_with_fixings_read_point_in_time(client, store):
    data = text(
        "base,quote,time,rate,bid,ask,fixing,published_at",
        "EUR,USD,2024-01-02T16:00:00Z,1.0945,1.0944,1.0946,WMR16,",
        "EUR,USD,2024-01-02T16:00:00Z,1.0950,,,WMR16,2024-01-03T09:00:00Z",  # a correction
        "USD,EUR,2024-01-02T16:00:00Z,0.9137,0.9138,0.9136,WMR16,",  # crossed
        "GBP,USD,2024-01-02T16:00:00Z,1.30,1.2700,1.2702,,",  # outside its spread
        "EUR,EUR,2024-01-02T16:00:00Z,1,,,,",  # one currency twice
        "EU,USD,2024-01-02T16:00:00Z,1.1,,,,",  # not a code
        "EUR,USD,2024-01-02,0,,,,",  # zero rate
    )
    job = completed_job(client, data, kind="fx", dataset_id=store["id"])
    assert job["stats"]["accepted"] == 4
    letters = client.get(f"{DATA}/jobs/{job['id']}/dead-letters").json()
    assert letters["counts"] == {"bad_currency": 2, "bad_price": 1}
    check = next(s for s in versions(client, store)[-1]["lineage"]["steps"] if s["step"] == "check")
    assert check["counts"] == {"crossed": 1, "outside_spread": 1, "inverse_pairs": 1}

    def eur(as_of):
        rows = layer(client, store, "fx", series="EUR/USD", as_of=as_of)["rows"]
        return [(r["rate"], r["bid"]) for r in rows]

    assert eur("2024-01-02T15:59:59Z") == []
    assert eur("2024-01-02T16:00:00Z") == [(1.0945, 1.0944)]
    assert eur("2024-01-03T09:00:00Z") == [(1.095, None)]
    (gbp,) = layer(client, store, "fx", series="GBP/USD", as_of="2024-01-03")["rows"]
    assert gbp["base"] == "GBP" and gbp["quote"] == "USD" and gbp["fixing"] is None
    assert gbp["time"] == gbp["published_at"] == "2024-01-02T16:00:00+00:00"


def test_commodity_prices_keep_negative_settlements_and_contract_months(client, store):
    data = text(
        "commodity,delivery,as_of,price,unit,venue",
        "cl,2020-05,2020-04-20,-37.63,USD/bbl,NYMEX",  # WTI's negative settlement
        "CL,202006,2020-04-20,20.43,USD/bbl,NYMEX",
        "CL,2020-04-15,2020-05-21,10.01,USD/bbl,NYMEX",  # dated after its month
        "NG,2020-13,2020-04-20,1.9,USD/MMBtu,NYMEX",  # no month 13
        "GC,,2020-04-20,1711.2,USD/oz,",  # spot
        "HO,2020-05,2020-04-20,0,USD/gal,NYMEX",
    )
    job = completed_job(client, data, kind="commodities", dataset_id=store["id"])
    assert job["stats"]["accepted"] == 5
    letters = client.get(f"{DATA}/jobs/{job['id']}/dead-letters").json()
    assert letters["counts"] == {"bad_delivery": 1}
    check = next(s for s in versions(client, store)[-1]["lineage"]["steps"] if s["step"] == "check")
    assert check["counts"] == {"negative_prices": 1, "zero_prices": 1, "after_delivery": 1}
    rows = layer(client, store, "commodities", series="CL", as_of="2020-04-21")["rows"]
    assert [(r["delivery"], r["price"]) for r in rows] == [("2020-05", -37.63), ("2020-06", 20.43)]
    assert rows[0]["published_at"].startswith("2020-04-20T23:59:59.999999")
    assert rows[0]["unit"] == "USD/bbl"
    # A price is not known before the end of its date unless a publication time says so.
    assert layer(client, store, "commodities", series="CL", as_of="2020-04-20T12:00Z")["rows"] == []
    (spot,) = layer(client, store, "commodities", series="GC", as_of="2020-04-21")["rows"]
    assert spot["delivery"] is None


def test_an_fx_file_needs_a_pair_or_both_currencies(client, store):
    data = text("base,time,rate", "EUR,2024-01-02T16:00:00Z,1.09")
    job = upload(client, data, kind="fx", dataset_id=store["id"])
    assert job["state"] == "failed"
    assert "pair (or base and quote)" in job["error"]


def test_layers_are_kept_by_later_versions_of_any_kind(client, store):
    completed_job(client, TRADES, kind="trades", dataset_id=store["id"])
    quotes = text("time,symbol,bid,ask,bid_size,ask_size", "2024-01-02T14:30:00Z,LAY.A,10,10.1,1,1")
    completed_job(client, quotes, kind="quotes", dataset_id=store["id"])
    assert set(versions(client, store)[-1]["meta"]["layers"]) == {"trades", "quotes"}
    # New bars keep both layers, as do statements added later.
    rows = [bar_row(d, 50 + i, "LAY.A") for i, d in enumerate(days(6))]
    completed_job(client, csv_rows(*rows), dataset_id=store["id"])
    assert set(versions(client, store)[-1]["meta"]["layers"]) == {"trades", "quotes"}
    statements = text(
        "symbol,field,period,value,event_time,published_at",
        "LAY.A,eps,2023Q4,1.0,2023-12-31,2024-01-20",
    )
    completed_job(client, statements, kind="statements", dataset_id=store["id"])
    assert set(versions(client, store)[-1]["meta"]["layers"]) == {"trades", "quotes"}
    assert layer(client, store, "trades")["total"] == 4
    # An earlier version is read as it was.
    assert layer(client, store, "trades", version=store["number"] + 1)["total"] == 4
    missing = client.get(
        f"{DATA}/datasets/{store['id']}/layers/trades", params={"version": store["number"]}
    )
    assert missing.status_code == 404


def test_layer_files_count_toward_usage_survive_shared_deletes_and_go_with_the_dataset(
    client, store
):
    completed_job(client, TRADES, kind="trades", dataset_id=store["id"])
    quotes = text("time,symbol,bid,ask,bid_size,ask_size", "2024-01-02T14:30:00Z,LAY.A,10,10.1,1,1")
    completed_job(client, quotes, kind="quotes", dataset_id=store["id"])
    listed = versions(client, store)
    trades_sha = listed[-1]["meta"]["layers"]["trades"]["sha256"]
    usage = client.get(f"{DATA}/usage").json()
    bars = listed[-1]["meta"]["bars"]["size"]
    layers = sum(item["size"] for item in listed[-1]["meta"]["layers"].values())
    assert usage["bytes"]["datasets"] >= bars + layers
    # Deleting the version that added the trades keeps the file: a later version names it.
    deleted = client.delete(f"{DATA}/datasets/{store['id']}/versions/{listed[-2]['number']}")
    assert deleted.status_code == 204, deleted.text
    assert blob_store.BLOBS.exists(trades_sha)
    assert layer(client, store, "trades")["layer"]["sha256"] == trades_sha
    gone = client.delete(f"{DATA}/datasets/{store['id']}")
    assert gone.status_code == 204, gone.text
    assert not blob_store.BLOBS.exists(trades_sha)


def test_a_restore_brings_back_the_layers_of_the_version_it_restores(client, store):
    completed_job(client, TRADES, kind="trades", dataset_id=store["id"])
    with_trades = versions(client, store)[-1]["number"]
    rows = [bar_row(d, 70 + i, "LAY.A") for i, d in enumerate(days(3))]
    completed_job(client, csv_rows(*rows), dataset_id=store["id"])
    restored = client.post(
        f"{DATA}/datasets/{store['id']}/versions/{store['number']}/restore",
        json={"reason": "back to the bars alone"},
    )
    assert restored.status_code in (200, 201), restored.text
    assert "layers" not in versions(client, store)[-1]["meta"]
    again = client.post(
        f"{DATA}/datasets/{store['id']}/versions/{with_trades}/restore",
        json={"reason": "with the trades"},
    )
    assert again.status_code in (200, 201), again.text
    assert layer(client, store, "trades")["total"] == 4


def test_reads_refuse_what_does_not_apply(client, store):
    missing = client.get(f"{DATA}/datasets/{store['id']}/layers/quotes")
    assert missing.status_code == 404
    completed_job(client, TRADES, kind="trades", dataset_id=store["id"])
    wrong = client.get(
        f"{DATA}/datasets/{store['id']}/layers/trades", params={"as_of": "2024-01-03"}
    )
    assert wrong.status_code == 422
    series = client.get(f"{DATA}/datasets/{store['id']}/layers/trades", params={"series": "X"})
    assert series.status_code == 422
    bad = client.get(f"{DATA}/datasets/{store['id']}/layers/trades", params={"start": "soon"})
    assert bad.status_code == 422
    refused = upload(client, TRADES, status=422, kind="trades", name="no store")
    assert "dataset_id" in refused["detail"]


def test_settings_record_the_rate_unit_only_for_rates():
    assert "rate_unit" not in adapters.IngestSettings(name="x").recorded()
    trades = adapters.IngestSettings(dataset_id="d", kind="trades")
    assert "rate_unit" not in trades.recorded() and trades.recorded()["kind"] == "trades"
    rates = adapters.IngestSettings(dataset_id="d", kind="rates", rate_unit="bps")
    assert rates.recorded()["rate_unit"] == "bps"
    assert isinstance(rates.rules(), ingest_events.Rules)
    assert rates.rules().rate_unit == "bps"


def test_a_store_without_layers_keeps_its_digest_and_one_blob():
    assert datasets._with_layers("abc", {}) == "abc"
    version = DatasetVersion(
        id="v", key="k", version=1, sha256="s", kind=datasets.STORE,
        meta={"bars": {"sha256": "b" * 64, "size": 3}},
    )  # fmt: skip
    assert datasets._blobs_of(version) == [("b" * 64, 3)]
    version.meta = {
        **version.meta,
        "layers": {"trades": {"sha256": "t" * 64, "size": 5, "rows": 1, "kind": "trades"}},
    }
    assert datasets._blobs_of(version) == [("b" * 64, 3), ("t" * 64, 5)]
    assert datasets._blob_of(version) == ("b" * 64, 3)


def test_delivery_months():
    assert ingest_events.delivery_month("2020-05") == "2020-05"
    assert ingest_events.delivery_month("202005") == "2020-05"
    assert ingest_events.delivery_month("2020-05-19") == "2020-05"
    for bad in ("2020-00", "2020-5", "May 2020", "20205"):
        with pytest.raises(ingest.Reject):
            ingest_events.delivery_month(bad)


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("2024-01-02T14:30:00.123456789Z", ("2024-01-02T14:30:00.123456+00:00", True)),
        (1704205800, ("2024-01-02T14:30:00.000000+00:00", False)),
        (1704205800123, ("2024-01-02T14:30:00.123000+00:00", False)),
        (1704205800123456, ("2024-01-02T14:30:00.123456+00:00", False)),
        (1704205800123456000, ("2024-01-02T14:30:00.123456+00:00", False)),
        (1704205800123456789, ("2024-01-02T14:30:00.123456+00:00", True)),
    ],
)
def test_tick_times_by_magnitude_and_precision(value, expected):
    assert ingest_events.tick_time(value, ingest.Rules()) == expected


def test_tenors_in_years():
    assert ingest_events.tenor_years("1W") == 7 / 365
    assert ingest_events.tenor_years("18m") == 1.5
    assert ingest_events.tenor_years("O/N") == 1 / 365
    for bad in ("0Y", "1Q", "Y", ""):
        with pytest.raises(ingest.Reject):
            ingest_events.tenor_years(bad)
