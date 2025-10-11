"""
alerts.py

Formats replenishment rows into concise Slack-like alert lines.

Function
- format_slack_rows(df, limit=20) -> list[str]

Rules
- 🔴 HIGH if ROQ>0 and stockout_in_days <= lead_time_days
- 🟠 MED if ROQ>0
- 🟢 SAFE otherwise

Main
- Reads ./out/replenishment_plan.csv and prints first 20 formatted lines.
"""

from __future__ import annotations

from pathlib import Path
from typing import List

import numpy as np
import pandas as pd


def _fmt_num(x: float, decimals: int = 1) -> str:
    if x is None or (isinstance(x, float) and (np.isnan(x) or np.isinf(x))):
        return "NA"
    if abs(x - int(x)) < 1e-9:
        return str(int(x))
    return f"{x:.{decimals}f}"


def _fmt_days(x: float) -> str:
    if x is None or (isinstance(x, float) and (np.isnan(x) or np.isinf(x))):
        return "—"
    return _fmt_num(float(x), decimals=1)


def format_slack_rows(df: pd.DataFrame, limit: int = 20) -> List[str]:
    """Format top rows into Slack-style alerts.

    Parameters
    - df: pandas DataFrame with columns at least: store_id, sku_id, stock, ROP, ROQ,
          lead_time_days, stockout_in_days
    - limit: max number of lines to return

    Returns
    - list[str]: formatted lines
    """
    if df is None or df.empty:
        return []

    cols_needed = [
        "store_id",
        "sku_id",
        "stock",
        "ROP",
        "ROQ",
        "lead_time_days",
        "stockout_in_days",
    ]
    missing = [c for c in cols_needed if c not in df.columns]
    if missing:
        raise ValueError(f"DataFrame missing required columns: {missing}")

    lines: List[str] = []
    for row in df.head(int(limit)).itertuples(index=False):
        store = getattr(row, "store_id")
        sku = getattr(row, "sku_id")
        stock = float(getattr(row, "stock"))
        rop = float(getattr(row, "ROP"))
        roq = float(getattr(row, "ROQ"))
        L = float(getattr(row, "lead_time_days"))
        d = getattr(row, "stockout_in_days")
        d_val = float(d) if pd.notna(d) else np.nan

        is_high = (roq > 0) and (not np.isnan(d_val)) and (not np.isnan(L)) and (d_val <= L)
        is_med = (roq > 0) and (not is_high)
        if is_high:
            badge = "🔴 HIGH"
        elif is_med:
            badge = "🟠 MED"
        else:
            badge = "🟢 SAFE"

        line = (
            f"{badge} | Store {store} · SKU {sku} | "
            f"Stock={_fmt_num(stock)}, ROP={_fmt_num(rop)}, ROQ={_fmt_num(roq)}, "
            f"Lead={_fmt_num(L)}d, Stockout in: {_fmt_days(d_val)}d"
        )
        lines.append(line)

    return lines


if __name__ == "__main__":
    out_path = Path("./out/replenishment_plan.csv")
    if not out_path.exists():
        print(f"Missing output file: {out_path.resolve()}")
        raise SystemExit(1)
    try:
        df = pd.read_csv(out_path)
    except Exception as e:
        print(f"Failed to read {out_path}: {e}")
        raise SystemExit(1)

    lines = format_slack_rows(df, limit=20)
    for ln in lines:
        print(ln)


