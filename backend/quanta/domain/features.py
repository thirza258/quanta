"""Declared feature columns for strategy code (PRD 6.2 D, "feature configuration").

An experiment may declare features in `spec.features`: named columns that Quanta
computes from the bars and adds to the `data` a strategy receives, beside the standard
`close`, `sma_50`, `returns` and the rest. The declaration is part of the experiment's
configuration, so it is in `config_sha256` and every run records which features it saw.

Every feature is causal: its value at bar t uses bars 0..t only, so a strategy that reads
it cannot see the future. `test_features.py` checks this by truncating the bars. Before a
window has filled, a feature uses the bars it has (a partial window), as `sma_50` does,
or a stated neutral value; it never reads ahead to fill the window.

Kinds, on a source series x (close, volume or the simple return), window w:

- `sma`: mean of x over the last min(w, t + 1) bars.
- `ema`: exponential mean with alpha = 2 / (w + 1), started at x_0.
- `momentum`: x_t / x_(t-w) - 1; 0 while t < w.
- `volatility`: sample standard deviation (ddof = 1) of the simple returns of x over the
  last min(w, t) returns; 0 with fewer than two.
- `zscore`: (x_t - mean) / sd over the last min(w, t + 1) bars (ddof = 1); 0 when the sd
  is 0 or there are fewer than two bars.
- `rsi`: Wilder's relative strength index of x over w, the first average a simple mean
  of the first w changes, then smoothed by (w - 1) / w; 50 until w changes exist, and
  100 when the average loss is 0.
- `lag`: x_(t-w); x_0 while t < w.
"""

from __future__ import annotations

import math
from typing import Literal

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

MAX_FEATURES = 16
KINDS = ("sma", "ema", "momentum", "volatility", "zscore", "rsi", "lag")
SOURCES = ("close", "volume", "returns")
# The columns every strategy already receives (analytics.strategy_data).
RESERVED = ("close", "open", "high", "low", "volume", "sma_50", "sma_200", "returns")


class Feature(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(pattern=r"^[a-z][a-z0-9_]{0,31}$")
    kind: Literal["sma", "ema", "momentum", "volatility", "zscore", "rsi", "lag"]
    window: int = Field(ge=1, le=504)
    source: Literal["close", "volume", "returns"] = "close"

    @field_validator("name")
    @classmethod
    def not_reserved(cls, name: str) -> str:
        if name in RESERVED:
            raise ValueError(f"{name} is a standard column; give the feature another name.")
        return name


class FeatureSpec(BaseModel):
    """The features an experiment's strategy receives, in the order declared."""

    model_config = ConfigDict(extra="forbid")

    columns: list[Feature] = Field(min_length=1, max_length=MAX_FEATURES)

    @model_validator(mode="after")
    def distinct(self):
        names = [f.name for f in self.columns]
        if len(set(names)) != len(names):
            raise ValueError("Feature names must be distinct.")
        return self


def _source(bars: list[dict], source: str) -> np.ndarray:
    if source == "volume":
        return np.array([float(b["volume"]) for b in bars])
    closes = np.array([float(b["close"]) for b in bars])
    if source == "returns":
        out = np.zeros(len(closes))
        out[1:] = np.diff(closes) / closes[:-1]
        return out
    return closes


def _rolling_mean(x: np.ndarray, w: int) -> np.ndarray:
    cumulative = np.r_[0.0, np.cumsum(x)]
    idx = np.arange(len(x))
    start = np.maximum(0, idx - w + 1)
    return (cumulative[idx + 1] - cumulative[start]) / (idx + 1 - start)


def _rolling_sd(x: np.ndarray, w: int) -> np.ndarray:
    out = np.zeros(len(x))
    for t in range(len(x)):
        window = x[max(0, t - w + 1) : t + 1]
        out[t] = float(np.std(window, ddof=1)) if len(window) >= 2 else 0.0
    return out


def _simple_returns(x: np.ndarray) -> np.ndarray:
    out = np.zeros(len(x))
    with np.errstate(divide="ignore", invalid="ignore"):
        out[1:] = np.where(x[:-1] != 0, np.diff(x) / x[:-1], 0.0)
    return out


def compute(feature: Feature, bars: list[dict]) -> list[float]:
    """One feature's column; every value at t depends on bars[: t + 1] only."""
    x = _source(bars, feature.source)
    n, w = len(x), feature.window
    if n == 0:
        return []
    if feature.kind == "sma":
        out = _rolling_mean(x, w)
    elif feature.kind == "ema":
        alpha = 2.0 / (w + 1)
        out = np.empty(n)
        out[0] = x[0]
        for t in range(1, n):
            out[t] = alpha * x[t] + (1 - alpha) * out[t - 1]
    elif feature.kind == "momentum":
        out = np.zeros(n)
        with np.errstate(divide="ignore", invalid="ignore"):
            past = x[:-w] if w < n else np.array([])
            out[w:] = np.where(past != 0, x[w:] / past - 1, 0.0)
    elif feature.kind == "volatility":
        r = _simple_returns(x)
        out = np.zeros(n)
        for t in range(n):
            window = r[max(1, t - w + 1) : t + 1]
            out[t] = float(np.std(window, ddof=1)) if len(window) >= 2 else 0.0
    elif feature.kind == "zscore":
        mean, sd = _rolling_mean(x, w), _rolling_sd(x, w)
        out = np.where(sd > 0, (x - mean) / np.where(sd > 0, sd, 1.0), 0.0)
    elif feature.kind == "rsi":
        out = np.full(n, 50.0)
        change = np.diff(x)
        if len(change) >= w:
            gain = np.maximum(change, 0.0)
            loss = np.maximum(-change, 0.0)
            avg_gain, avg_loss = gain[:w].mean(), loss[:w].mean()
            for t in range(w, n):
                if t > w:
                    avg_gain = (avg_gain * (w - 1) + gain[t - 1]) / w
                    avg_loss = (avg_loss * (w - 1) + loss[t - 1]) / w
                out[t] = 100.0 if avg_loss == 0 else 100.0 - 100.0 / (1 + avg_gain / avg_loss)
    elif feature.kind == "lag":
        out = np.empty(n)
        out[:w] = x[0]
        out[w:] = x[:-w] if w < n else []
    else:  # pragma: no cover - the model refuses other kinds
        raise ValueError(f"Unknown feature kind {feature.kind}.")
    return [float(v) if math.isfinite(v) else 0.0 for v in out]


def columns(spec: FeatureSpec | dict | None, bars: list[dict]) -> dict[str, list[float]]:
    """Every declared feature's column, by name; empty without a declaration."""
    if spec is None:
        return {}
    if isinstance(spec, dict):
        spec = FeatureSpec.model_validate(spec)
    return {f.name: compute(f, bars) for f in spec.columns}


def describe(spec: FeatureSpec | None) -> list[dict]:
    """The declaration as a run records it."""
    if spec is None:
        return []
    return [f.model_dump() for f in spec.columns]
