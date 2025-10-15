"""
Pipeline to produce replenishment_plan.csv from local CSVs.

Steps:
1) Load sales, inventory, lead_times, sku_master (CLI args with defaults ./data/*)
2) Aggregate sales to daily totals per (store_id, sku_id, sales_date)
3) For each (store_id, sku_id):
   - Build 14-day forecast via forecast_ses (constant SES level)
   - Fetch latest on_hand/in_transit for that pair
   - Fetch lead_time_days (default 7 if missing)
   - Fetch case_pack, moq (defaults 1, 0)
   - Compute reorder_metrics
   - Estimate stockout_in_days by comparing cumulative forecast vs current stock
4) Write ./out/replenishment_plan.csv
5) Print summary: total rows, count where ROQ > 0

Dependencies: pandas, numpy; local modules: forecast, replenish
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, Tuple

import numpy as np
import pandas as pd
from dotenv import load_dotenv

from forecast import forecast_ses
from replenish import reorder_metrics
from data_loader import load_data

# Load environment variables
load_dotenv()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate replenishment_plan.csv from CSV or database")
    parser.add_argument("--source", type=str, choices=["csv", "db"], default="csv", 
                        help="Data source: 'csv' for local files or 'db' for database")
    parser.add_argument("--sales", type=str, default="./data/sales.csv", help="Path to sales.csv (CSV mode only)")
    parser.add_argument("--inventory", type=str, default="./data/inventory.csv", help="Path to inventory.csv (CSV mode only)")
    parser.add_argument("--lead-times", dest="lead_times", type=str, default="./data/lead_times.csv", 
                        help="Path to lead_times.csv (CSV mode only)")
    parser.add_argument("--sku-master", dest="sku_master", type=str, default="./data/sku_master.csv", 
                        help="Path to sku_master.csv (CSV mode only)")
    parser.add_argument("--start-date", dest="start_date", type=str, default=None, 
                        help="Start date for sales data (DB mode only, YYYY-MM-DD)")
    parser.add_argument("--end-date", dest="end_date", type=str, default=None, 
                        help="End date for sales data (DB mode only, YYYY-MM-DD)")
    parser.add_argument("--out-dir", type=str, default="./out")
    parser.add_argument("--horizon", type=int, default=14)
    parser.add_argument("--alpha", type=float, default=None)
    return parser.parse_args()


def load_csvs(sales_path: Path, inventory_path: Path, lead_times_path: Path, sku_master_path: Path) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    sales = pd.read_csv(sales_path)
    inventory = pd.read_csv(inventory_path)
    lead_times = pd.read_csv(lead_times_path)
    sku_master = pd.read_csv(sku_master_path)

    # Parse date columns
    if "sales_date" in sales:
        sales["sales_date"] = pd.to_datetime(sales["sales_date"], errors="coerce")
    if "as_of_ts" in inventory:
        inventory["as_of_ts"] = pd.to_datetime(inventory["as_of_ts"], errors="coerce")

    # Coerce numerics
    if "qty" in sales:
        sales["qty"] = pd.to_numeric(sales["qty"], errors="coerce").fillna(0).astype(float)
    for c in ("on_hand", "in_transit"):
        if c in inventory:
            inventory[c] = pd.to_numeric(inventory[c], errors="coerce").fillna(0).astype(float)
    for c in ("lead_time_days", "lead_time_std"):
        if c in lead_times:
            lead_times[c] = pd.to_numeric(lead_times[c], errors="coerce").astype(float)
    for c in ("case_pack", "moq"):
        if c in sku_master:
            sku_master[c] = pd.to_numeric(sku_master[c], errors="coerce").astype(float)

    return sales, inventory, lead_times, sku_master


def aggregate_sales_daily(sales: pd.DataFrame) -> pd.DataFrame:
    # Expect columns: sales_date, store_id, sku_id, qty
    if sales.empty:
        return pd.DataFrame(columns=["store_id", "sku_id", "sales_date", "qty"]).astype({"qty": float})
    daily = (
        sales.groupby(["store_id", "sku_id", "sales_date"], as_index=False)["qty"].sum()
        .sort_values(["store_id", "sku_id", "sales_date"]).reset_index(drop=True)
    )
    return daily


def get_series_for_pair(daily: pd.DataFrame, store_id, sku_id) -> np.ndarray:
    g = daily[(daily["store_id"] == store_id) & (daily["sku_id"] == sku_id)]
    if g.empty:
        return np.array([], dtype=float)
    g = g.sort_values("sales_date")
    # Reindex to continuous daily range to include zero-demand days
    idx = pd.date_range(g["sales_date"].min(), g["sales_date"].max(), freq="D")
    s = g.set_index("sales_date")["qty"].reindex(idx, fill_value=0.0).astype(float)
    return s.values


def latest_inventory_for_pair(inventory: pd.DataFrame, store_id, sku_id) -> Tuple[float, float]:
    g = inventory[(inventory["store_id"] == store_id) & (inventory["sku_id"] == sku_id)]
    if g.empty:
        return 0.0, 0.0
    # Use the latest as_of_ts row
    g = g.copy()
    g = g.sort_values("as_of_ts")
    row = g.iloc[-1]
    return float(row.get("on_hand", 0.0)), float(row.get("in_transit", 0.0))


def lead_time_for_sku(lead_times: pd.DataFrame, sku_id) -> float:
    g = lead_times[lead_times["sku_id"] == sku_id]
    if g.empty:
        return 7.0
    # mean if multiple rows
    return float(g["lead_time_days"].mean()) if "lead_time_days" in g else 7.0


def sku_specs(sku_master: pd.DataFrame, sku_id) -> Tuple[float, float]:
    g = sku_master[sku_master["sku_id"] == sku_id]
    if g.empty:
        return 1.0, 0.0
    row = g.iloc[0]
    case_pack = float(row.get("case_pack", 1.0)) if pd.notna(row.get("case_pack", np.nan)) else 1.0
    moq = float(row.get("moq", 0.0)) if pd.notna(row.get("moq", np.nan)) else 0.0
    return case_pack, moq


def estimate_stockout_days(stock: float, forecast: np.ndarray, fallback_level: float) -> float:
    if stock <= 0:
        return 0.0
    if forecast.size == 0:
        return np.inf if fallback_level <= 0 else float(stock / max(fallback_level, 1e-9))
    cum = np.cumsum(forecast)
    # First index where cumulative forecast exceeds stock
    idx = np.argmax(cum >= stock)
    if cum[idx] < stock:  # never reaches within horizon
        return np.inf if fallback_level <= 0 else float(stock / max(fallback_level, 1e-9))
    # Fractional day interpolation
    prev_cum = float(cum[idx - 1]) if idx > 0 else 0.0
    day_demand = float(forecast[idx])
    if day_demand <= 0:
        return float(idx + 1)
    remaining = stock - prev_cum
    frac = remaining / day_demand
    return float(idx) + float(frac)


def build_replenishment_plan(
    sales: pd.DataFrame,
    inventory: pd.DataFrame,
    lead_times: pd.DataFrame,
    sku_master: pd.DataFrame,
    horizon: int = 14,
    alpha: float | None = None,
) -> pd.DataFrame:
    daily = aggregate_sales_daily(sales)

    # Keys from union of inventory and sales pairs
    sales_keys = daily[["store_id", "sku_id"]].drop_duplicates() if not daily.empty else pd.DataFrame(columns=["store_id", "sku_id"])
    inv_keys = inventory[["store_id", "sku_id"]].drop_duplicates() if not inventory.empty else pd.DataFrame(columns=["store_id", "sku_id"])
    keys = pd.concat([sales_keys, inv_keys], ignore_index=True).drop_duplicates()

    rows = []
    for rec in keys.itertuples(index=False):
        store_id = getattr(rec, "store_id")
        sku_id = getattr(rec, "sku_id")

        series = get_series_for_pair(daily, store_id, sku_id)
        if series.size >= 1:
            fc, level, used_alpha, resid_std = forecast_ses(series, horizon=int(horizon), alpha=alpha)
        else:
            level = 0.0
            resid_std = 0.0
            fc = np.zeros(int(horizon), dtype=float)

        on_hand, in_transit = latest_inventory_for_pair(inventory, store_id, sku_id)
        lt_days = lead_time_for_sku(lead_times, sku_id)
        case_pack, moq = sku_specs(sku_master, sku_id)

        metrics = reorder_metrics(
            forecast_next_days=fc,
            lead_time_days=lt_days,
            on_hand=on_hand,
            in_transit=in_transit,
            case_pack=case_pack,
            moq=moq,
            resid_std=resid_std,
        )

        stockout_in_days = estimate_stockout_days(metrics["stock"], fc, fallback_level=level)

        rows.append({
            "store_id": store_id,
            "sku_id": sku_id,
            "lead_time_days": float(lt_days),
            "on_hand": float(on_hand),
            "in_transit": float(in_transit),
            "mu_L": float(metrics["mu_L"]),
            "sigma_L": float(metrics["sigma_L"]),
            "safety_stock": float(metrics["safety_stock"]),
            "ROP": float(metrics["ROP"]),
            "stock": float(metrics["stock"]),
            "ROQ": float(metrics["ROQ"]),
            "stockout_in_days": float(stockout_in_days),
        })

    out_df = pd.DataFrame(rows)
    out_df = out_df.sort_values(["store_id", "sku_id"]).reset_index(drop=True)
    return out_df


def main() -> int:
    args = parse_args()
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    # Load data from CSV or database based on source argument
    print(f"Loading data from: {args.source.upper()}")
    if args.source == "db":
        sales, inventory, lead_times, sku_master = load_data(
            source="db",
            start_date=args.start_date,
            end_date=args.end_date,
        )
        print(f"Loaded from database: sales={len(sales)}, inventory={len(inventory)}, "
              f"lead_times={len(lead_times)}, sku_master={len(sku_master)}")
    else:
        sales_path = Path(args.sales)
        inventory_path = Path(args.inventory)
        lead_times_path = Path(args.lead_times)
        sku_master_path = Path(args.sku_master)
        sales, inventory, lead_times, sku_master = load_data(
            source="csv",
            csv_sales_path=sales_path,
            csv_inventory_path=inventory_path,
            csv_lead_times_path=lead_times_path,
            csv_sku_master_path=sku_master_path,
        )
        print(f"Loaded from CSV: sales={len(sales)}, inventory={len(inventory)}, "
              f"lead_times={len(lead_times)}, sku_master={len(sku_master)}")

    out_df = build_replenishment_plan(
        sales=sales,
        inventory=inventory,
        lead_times=lead_times,
        sku_master=sku_master,
        horizon=int(args.horizon),
        alpha=args.alpha,
    )

    out_path = out_dir / "replenishment_plan.csv"
    out_df.to_csv(out_path, index=False)

    total_rows = int(len(out_df))
    roq_positive = int((out_df["ROQ"] > 0).sum()) if total_rows else 0
    print(f"Wrote {total_rows} rows to {out_path}")
    print(f"Rows with ROQ>0: {roq_positive}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())


