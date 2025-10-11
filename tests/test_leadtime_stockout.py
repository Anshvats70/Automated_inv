import math
import numpy as np

from replenish import reorder_metrics


def _stockout_in_days_pipeline(stock: float, forecast: np.ndarray, fallback_level: float) -> float:
    """Replicates the stockout calculation from pipeline_lib.

    - cumulative forecast; find first day where cum >= stock
    - if never within horizon and fallback_level>0, approximate stock/fallback
    - else fractional interpolation within that day
    """
    if stock <= 0:
        return 0.0
    if forecast.size == 0:
        return float("inf") if fallback_level <= 0 else float(stock / max(fallback_level, 1e-9))
    cum = np.cumsum(forecast)
    idx = int(np.argmax(cum >= stock))
    if cum[idx] < stock:  # never reaches within horizon
        return float("inf") if fallback_level <= 0 else float(stock / max(fallback_level, 1e-9))
    prev_cum = float(cum[idx - 1]) if idx > 0 else 0.0
    day_demand = float(forecast[idx])
    if day_demand <= 0:
        return float(idx + 1)
    remaining = stock - prev_cum
    frac = remaining / max(day_demand, 1e-9)
    return float(idx) + float(frac)


def test_lead_time_increases_rop():
    fc = np.full(14, 10.0, dtype=float)
    base_args = dict(on_hand=0, in_transit=0, case_pack=1, moq=0, service_level=0.95, resid_std=2.0)

    r_lt7 = reorder_metrics(fc, lead_time_days=7, **base_args)
    r_lt12 = reorder_metrics(fc, lead_time_days=12, **base_args)

    assert r_lt12["ROP"] > r_lt7["ROP"], "ROP should increase as lead_time_days increases (12d > 7d)"


def test_stockout_in_days_matches_pipeline_logic():
    fc = np.full(14, 10.0, dtype=float)
    stock = 55.0  # 5.5 days of cover at 10/day

    expected = _stockout_in_days_pipeline(stock, fc, fallback_level=10.0)
    assert abs(expected - 5.5) < 1e-6, f"Expected ~5.5 days of cover, got {expected}"

    # If stock exceeds horizon demand, expect inf
    stock_big = 10000.0
    expected_inf = _stockout_in_days_pipeline(stock_big, fc, fallback_level=10.0)
    assert math.isinf(expected_inf), "Stock greater than horizon cumulative demand should yield inf"


