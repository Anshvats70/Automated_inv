"""
Pure-numpy Single Exponential Smoothing (SES) utilities.

Functions
- simple_exponential_smoothing(series, alpha=0.2) -> (fitted, level)
- forecast_ses(series, horizon=14, alpha=None) -> (forecast_array, level, alpha, resid_std)

Notes
- No dependency on statsmodels. Uses only numpy.
- SES here models level only (no trend/seasonality).
"""

from __future__ import annotations

from typing import Iterable, Tuple

import numpy as np


def _to_1d_float_array(series: Iterable[float]) -> np.ndarray:
    arr = np.asarray(series, dtype=float).reshape(-1)
    return arr


def simple_exponential_smoothing(series: Iterable[float], alpha: float = 0.2) -> Tuple[np.ndarray, float]:
    """Compute SES fitted values and final level.

    Parameters
    - series: iterable of numeric values
    - alpha: smoothing factor in (0, 1]

    Returns
    - fitted: np.ndarray of in-sample one-step-ahead forecasts (same length as series)
    - level: final smoothed level (float)
    """
    data = _to_1d_float_array(series)
    if data.size == 0:
        raise ValueError("simple_exponential_smoothing: 'series' must have at least 1 value")
    if not (0 < alpha <= 1):
        raise ValueError("simple_exponential_smoothing: 'alpha' must be in (0, 1]")

    fitted = np.empty_like(data, dtype=float)
    level = float(data[0])
    fitted[0] = level  # convention: first fitted equals initial level
    for t in range(1, data.size):
        fitted[t] = level
        level = alpha * float(data[t]) + (1.0 - alpha) * level

    return fitted, float(level)


def _grid_search_alpha(data: np.ndarray) -> float:
    """Pick alpha in [0.05, 0.95] minimizing SSE over in-sample residuals.

    If fewer than 2 observations, returns 0.5 by default.
    """
    if data.size < 2:
        return 0.5
    candidates = np.linspace(0.05, 0.95, 19)
    best_alpha = candidates[0]
    best_sse = np.inf
    for a in candidates:
        fitted, _ = simple_exponential_smoothing(data, alpha=a)
        # exclude t=0 from residuals to avoid initialization artefact
        resid = data[1:] - fitted[1:]
        sse = float(np.dot(resid, resid))
        if sse < best_sse:
            best_sse = sse
            best_alpha = a
    return float(best_alpha)


def forecast_ses(
    series: Iterable[float],
    horizon: int = 14,
    alpha: float | None = None,
) -> Tuple[np.ndarray, float, float, float]:
    """Forecast using SES.

    Parameters
    - series: iterable of numeric values
    - horizon: number of periods to forecast (>= 1)
    - alpha: optional smoothing factor; if None, chosen by simple grid search

    Returns
    - forecast: np.ndarray of length 'horizon' (all equal to final level for SES)
    - level: final smoothed level
    - alpha: smoothing factor used
    - resid_std: sample std of in-sample residuals (t>=1), NaN if undefined
    """
    data = _to_1d_float_array(series)
    finite_mask = np.isfinite(data)
    data = data[finite_mask]
    if data.size == 0:
        raise ValueError("forecast_ses: 'series' contains no finite values")
    if horizon <= 0:
        raise ValueError("forecast_ses: 'horizon' must be >= 1")

    use_alpha = float(alpha) if alpha is not None else _grid_search_alpha(data)
    fitted, level = simple_exponential_smoothing(data, alpha=use_alpha)

    # In SES, all future forecasts equal the final level
    forecast = np.full(int(horizon), float(level), dtype=float)

    resid = data[1:] - fitted[1:]
    if resid.size >= 2:
        resid_std = float(np.std(resid, ddof=1))
    elif resid.size == 1:
        resid_std = float(np.std(resid))
    else:
        resid_std = 0.0  # no residuals -> treat as no variability
    if not np.isfinite(resid_std):
        resid_std = 0.0

    return forecast, float(level), float(use_alpha), float(resid_std)


if __name__ == "__main__":
    # Simple unit test on synthetic data
    rng = np.random.default_rng(42)
    n = 100
    base_level = 50.0
    noise = rng.normal(0.0, 1.0, size=n)
    series = base_level + noise

    # Test with automatic alpha selection
    fc, lvl, a, rs = forecast_ses(series, horizon=7, alpha=None)
    print("Auto alpha selection:")
    print(f"alpha={a:.3f} level={lvl:.3f} resid_std={rs:.3f} forecast[:3]={fc[:3]}")

    # Test with fixed alpha
    fc2, lvl2, a2, rs2 = forecast_ses(series, horizon=7, alpha=0.3)
    print("Fixed alpha=0.3:")
    print(f"alpha={a2:.3f} level={lvl2:.3f} resid_std={rs2:.3f} forecast[:3]={fc2[:3]}")

    # Basic sanity checks
    assert fc.shape == (7,)
    assert np.isfinite(lvl)
    assert 0 < a <= 1
    print("forecast.py basic tests passed.")


