"""
Replenishment metrics for a simple MVP.

Function
- reorder_metrics(forecast_next_days, lead_time_days, on_hand, in_transit,
                  case_pack=1, moq=0, service_level=0.95, resid_std=0.0,
                  apply_case_pack=True, apply_moq=True)

Calculations (MVP):
- mu_L = sum of the first L forecasted days (L = ceil(lead_time_days))
- sigma_L ≈ resid_std * sqrt(L)  (Normal approx)
- z ≈ z(service_level): {0.90:1.2816, 0.95:1.6449, 0.975:1.9599} (nearest if off-grid)
- safety_stock = z * sigma_L
- ROP = mu_L + safety_stock
- stock = on_hand + in_transit
- raw_roq = max(ROP - stock, 0)
- Apply MOQ (if enabled) and round up to case_pack (if enabled)

Returns a dict with: mu_L, sigma_L, safety_stock, ROP, stock, ROQ
"""

from __future__ import annotations

from typing import Iterable, Dict

import numpy as np


def _to_1d_float_array(values: Iterable[float]) -> np.ndarray:
    return np.asarray(values, dtype=float).reshape(-1)


def _round_up_order(quantity: float, moq: float, case_pack: float, apply_moq: bool, apply_case_pack: bool) -> int:
    target = max(0.0, float(quantity))
    min_qty = target
    if apply_moq:
        min_qty = max(min_qty, float(moq) if moq is not None else 0.0)
    pack = int(case_pack) if case_pack else 1
    if not apply_case_pack:
        pack = 1
    if pack < 1:
        pack = 1
    if pack > 1:
        return int(np.ceil(min_qty / pack) * pack)
    return int(np.ceil(min_qty))


def _z_from_service_level(p: float) -> float:
    mapping = {0.90: 1.2816, 0.95: 1.6449, 0.975: 1.9599}
    closest = min(mapping.keys(), key=lambda k: abs(k - p))
    return mapping[closest] if abs(closest - p) <= 0.01 else mapping[0.95]


def reorder_metrics(
    forecast_next_days: Iterable[float],
    lead_time_days: float,
    on_hand: float,
    in_transit: float,
    case_pack: float = 1,
    moq: float = 0,
    service_level: float = 0.95,
    resid_std: float = 0.0,
    apply_case_pack: bool = True,
    apply_moq: bool = True,
) -> Dict[str, float]:
    """Compute simple MVP reorder metrics.

    Parameters
    - forecast_next_days: iterable of daily demand forecasts for upcoming days
    - lead_time_days: expected lead time in days (can be float; ceil used)
    - on_hand: current on-hand inventory units
    - in_transit: units already on the way
    - case_pack: pack size to round up to (>=1)
    - moq: minimum order quantity (>=0)
    - service_level: target service level (currently fixed to z=1.645 for 0.95)
    - resid_std: residual std of demand per day (from SES or historical)

    Returns
    - dict with keys: mu_L, sigma_L, safety_stock, ROP, stock, ROQ
    """
    # Normalize inputs
    forecast = _to_1d_float_array(forecast_next_days)
    L = int(np.ceil(max(0.0, float(lead_time_days))))
    on_hand = float(on_hand)
    in_transit = float(in_transit)
    resid_std = float(resid_std)

    # Core calculations
    mu_L = float(forecast[:L].sum()) if L > 0 else 0.0
    # Ensure resid_std is non-negative (can be negative due to numerical issues)
    resid_std = max(0.0, float(resid_std)) if not np.isnan(resid_std) else 0.0
    sigma_L = resid_std * float(np.sqrt(L)) if L > 0 else 0.0
    z = _z_from_service_level(float(service_level))
    safety_stock = z * sigma_L
    ROP = mu_L + safety_stock
    stock = on_hand + in_transit

    # Simple MVP target = ROP
    raw_roq = max(ROP - stock, 0.0)

    # Apply MOQ and round to case pack
    ROQ = _round_up_order(raw_roq, moq, case_pack, apply_moq=apply_moq, apply_case_pack=apply_case_pack)

    # Simple sanity asserts
    assert mu_L >= 0.0
    assert sigma_L >= 0.0
    assert ROP >= mu_L
    assert ROQ >= 0

    return {
        "mu_L": mu_L,
        "sigma_L": sigma_L,
        "safety_stock": safety_stock,
        "ROP": ROP,
        "stock": stock,
        "ROQ": float(ROQ),
    }


if __name__ == "__main__":
    # Minimal self-checks
    fc = np.array([10, 10, 10, 10, 10, 10, 10], dtype=float)
    out = reorder_metrics(
        forecast_next_days=fc,
        lead_time_days=5,
        on_hand=0,
        in_transit=0,
        case_pack=6,
        moq=12,
        resid_std=2.0,
    )
    # mu_L should be 50 (first 5 days of 10)
    assert abs(out["mu_L"] - 50.0) < 1e-6
    # sigma_L = 2 * sqrt(5)
    assert abs(out["sigma_L"] - (2.0 * np.sqrt(5))) < 1e-6
    # ROP >= mu_L
    assert out["ROP"] >= out["mu_L"]
    # ROQ should be >= MOQ and multiple of case_pack
    assert out["ROQ"] >= 12
    assert int(out["ROQ"]) % 6 == 0
    print("replenish.py basic tests passed")


