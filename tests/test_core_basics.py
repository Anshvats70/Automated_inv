import numpy as np
import pandas as pd

from forecast import forecast_ses
from replenish import reorder_metrics


def test_forecast_ses_lengths_normal():
    rng = np.random.default_rng(0)
    series = 10.0 + rng.normal(0.0, 1.0, size=30)
    horizon = 14
    fc, lvl, a, rs = forecast_ses(series, horizon=horizon, alpha=0.3)

    assert isinstance(fc, np.ndarray)
    assert fc.shape == (horizon,)
    assert np.isfinite(lvl)
    assert 0 < a <= 1
    assert np.isfinite(rs)


def test_forecast_ses_lengths_short_series():
    # Short history should still return valid outputs
    series = np.array([5, 6, 7, 6, 5], dtype=float)
    horizon = 7
    fc, lvl, a, rs = forecast_ses(series, horizon=horizon, alpha=None)

    assert isinstance(fc, np.ndarray)
    assert fc.shape == (horizon,)
    assert np.isfinite(lvl)
    assert 0 < a <= 1


def test_reorder_metrics_service_level_increases_rop():
    # Constant forecast; higher service level should produce higher ROP via safety stock
    fc = np.full(14, 10.0, dtype=float)
    args = dict(lead_time_days=7, on_hand=0, in_transit=0, case_pack=1, moq=0, resid_std=2.0)

    r1 = reorder_metrics(fc, service_level=0.90, **args)
    r2 = reorder_metrics(fc, service_level=0.95, **args)
    r3 = reorder_metrics(fc, service_level=0.975, **args)

    assert r1["ROP"] < r2["ROP"] < r3["ROP"]


def test_reorder_metrics_rounding_and_moq_casepack():
    # Build a case where ROP >> stock so ROQ positive and rounding applies
    fc = np.full(14, 10.0, dtype=float)  # daily demand
    out = reorder_metrics(
        forecast_next_days=fc,
        lead_time_days=7,
        on_hand=0,
        in_transit=0,
        case_pack=6,
        moq=12,
        service_level=0.95,
        resid_std=1.0,
    )

    assert out["ROQ"] >= 12
    assert int(out["ROQ"]) % 6 == 0


def test_reorder_metrics_invariants():
    fc = np.full(10, 5.0, dtype=float)
    out = reorder_metrics(
        forecast_next_days=fc,
        lead_time_days=5,
        on_hand=0,
        in_transit=0,
        case_pack=1,
        moq=0,
        service_level=0.95,
        resid_std=2.5,
    )

    assert out["ROP"] > out["mu_L"]  # safety stock added
    assert out["safety_stock"] > 0.0


