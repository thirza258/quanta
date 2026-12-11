"""Declared feature columns (PRD 6.2 D, feature configuration; domain/features.py).

Each kind matches an independent pandas reference, every feature is causal (its value
at bar t does not change when later bars are dropped), an unset declaration leaves the
stored specification and `config_sha256` exactly as before, and a strategy reads a
declared column through a real run.
"""

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from quanta.contracts import ids
from quanta.core.limits import limiter
from quanta.domain import features
from quanta.domain.analytics import DatasetParams, generate, strategy_data
from quanta.domain.research.spec import ExperimentSpec
from quanta.main import app
from quanta.services import experiments
from test_api import signup
from test_research_registry import completed, small_spec

BARS = generate(DatasetParams(years=2, seed=5))
CLOSE = pd.Series([b["close"] for b in BARS])


def column(kind: str, window: int, source: str = "close") -> np.ndarray:
    feature = features.Feature(name="f", kind=kind, window=window, source=source)
    return np.array(features.compute(feature, BARS))


def test_sma_and_ema_match_pandas():
    assert np.allclose(column("sma", 20), CLOSE.rolling(20, min_periods=1).mean())
    assert np.allclose(column("ema", 10), CLOSE.ewm(span=10, adjust=False).mean())


def test_momentum_lag_and_volatility_match_pandas():
    expected = CLOSE.pct_change(15).fillna(0.0)
    assert np.allclose(column("momentum", 15), expected)
    lagged = CLOSE.shift(5).fillna(CLOSE.iloc[0])
    assert np.allclose(column("lag", 5), lagged)
    returns = CLOSE.pct_change()
    reference = returns.rolling(20, min_periods=2).std(ddof=1).fillna(0.0)
    assert np.allclose(column("volatility", 20), reference)


def test_zscore_matches_pandas():
    mean = CLOSE.rolling(30, min_periods=1).mean()
    sd = CLOSE.rolling(30, min_periods=2).std(ddof=1)
    reference = ((CLOSE - mean) / sd).where(sd > 0, 0.0).fillna(0.0)
    assert np.allclose(column("zscore", 30), reference)


def test_rsi_follows_wilder():
    w = 14
    change = CLOSE.diff().iloc[1:].to_numpy()
    gain, loss = np.maximum(change, 0), np.maximum(-change, 0)
    avg_gain, avg_loss = gain[:w].mean(), loss[:w].mean()
    rsi = column("rsi", w)
    assert np.all(rsi[:w] == 50.0)
    assert rsi[w] == pytest.approx(100 - 100 / (1 + avg_gain / avg_loss))
    avg_gain = (avg_gain * (w - 1) + gain[w]) / w
    avg_loss = (avg_loss * (w - 1) + loss[w]) / w
    assert rsi[w + 1] == pytest.approx(100 - 100 / (1 + avg_gain / avg_loss))
    assert np.all((rsi >= 0) & (rsi <= 100))


@pytest.mark.parametrize("kind", features.KINDS)
@pytest.mark.parametrize("source", features.SOURCES)
def test_every_feature_is_causal(kind, source):
    feature = features.Feature(name="f", kind=kind, window=12, source=source)
    full = features.compute(feature, BARS)
    for cut in (1, 2, 11, 12, 13, 40, 200):
        assert features.compute(feature, BARS[:cut]) == full[:cut]


def test_the_declaration_is_validated():
    with pytest.raises(ValidationError, match="standard column"):
        features.Feature(name="sma_50", kind="sma", window=50)
    with pytest.raises(ValidationError, match="distinct"):
        features.FeatureSpec(
            columns=[
                {"name": "a", "kind": "sma", "window": 5},
                {"name": "a", "kind": "ema", "window": 5},
            ]
        )
    with pytest.raises(ValidationError):
        features.Feature(name="Bad Name", kind="sma", window=5)


def test_strategy_data_adds_the_declared_columns():
    spec = features.FeatureSpec(
        columns=[
            {"name": "mom_20", "kind": "momentum", "window": 20},
            {"name": "vol_10", "kind": "volatility", "window": 10},
        ]
    )
    data = strategy_data(BARS, 50, spec)
    assert len(data["mom_20"]) == len(BARS) and len(data["vol_10"]) == len(BARS)
    plain = strategy_data(BARS, 50)
    assert "mom_20" not in plain
    assert {k: v for k, v in data.items() if k in plain} == plain


def test_an_unset_declaration_keeps_old_specifications_and_digests():
    spec = ExperimentSpec().model_dump(mode="json")
    assert "features" not in spec
    assert "features" not in ids.configuration(spec)
    declared = ExperimentSpec.model_validate(
        {**spec, "features": {"columns": [{"name": "m", "kind": "momentum", "window": 5}]}}
    ).model_dump(mode="json")
    assert declared["features"]["columns"][0]["source"] == "close"
    assert ids.configuration(declared)["features"] == declared["features"]


# ---------------------------------------------------------------- through a run


@pytest.fixture
def client():
    limiter.records.clear()
    with TestClient(app) as test_client:
        signup(test_client)
        yield test_client
    assert experiments.idle(60), "a research job outlived its test"


FEATURE_CODE = (
    "def strategy(data, params):\n"
    "    trend = sma(data['mom'], params['fast']) > 0\n"
    "    return trend\n"
)


def test_a_strategy_reads_a_declared_column_in_a_run(client):
    spec = small_spec()
    spec["strategy"]["code"] = FEATURE_CODE
    spec["features"] = {"columns": [{"name": "mom", "kind": "momentum", "window": 20}]}
    detail, run = completed(client, spec=spec, title="Momentum feature")
    assert run["status"] == "completed", run.get("error")
    assert detail["spec"]["features"]["columns"][0]["name"] == "mom"
    plain = small_spec()
    plain["strategy"]["code"] = FEATURE_CODE.replace("data['mom']", "data['returns']")
    _, other = completed(client, spec=plain, title="No feature")
    assert run["provenance"]["config_sha256"] != other["provenance"]["config_sha256"]
