import argparse
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Tuple, Optional

import numpy as np
import pandas as pd


@dataclass
class DemandStats:
    mean_daily: float
    std_daily: float
    count_days: int


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Store Stockout Planner (offline)")
    parser.add_argument("--data-dir", required=True, type=str, help="Absolute path to directory containing input CSVs")
    parser.add_argument("--output", required=True, type=str, help="Absolute path for output replenishment_plan.csv")
    parser.add_argument("--service-level", default=0.95, type=float, help="Target service level (e.g., 0.95)")
    parser.add_argument("--alpha", default=0.3, type=float, help="SES smoothing factor in (0,1]")
    parser.add_argument("--use-ses", default=True, type=lambda x: str(x).lower() in {"1","true","yes","y"}, help="Use SES for mean daily demand")
    return parser.parse_args()


def get_z_for_service_level(service_level: float) -> float:
    # Common one-sided z-values for cycle service levels
    mapping = {
        0.90: 1.2816,
        0.95: 1.6449,
        0.975: 1.9599,
        0.99: 2.3263,
    }
    # Snap to common keys if close, else default 0.95
    closest = min(mapping.keys(), key=lambda k: abs(k - service_level))
    if abs(closest - service_level) <= 0.01:
        return mapping[closest]
    return mapping[0.95]


def single_exponential_smoothing(values: np.ndarray, alpha: float) -> float:
    if values.size == 0:
        return 0.0
    level = float(values[0])
    for obs in values[1:]:
        level = alpha * float(obs) + (1.0 - alpha) * level
    return level  # Forecast for next period


def compute_demand_stats_for_groups(sales_df: pd.DataFrame, use_ses: bool, alpha: float) -> Dict[Tuple[int, str], DemandStats]:
    # Expect columns: sales_date, store_id, sku_id, qty
    sales_df = sales_df.copy()
    sales_df["sales_date"] = pd.to_datetime(sales_df["sales_date"])  # normalize

    results: Dict[Tuple[int, str], DemandStats] = {}

    for (store_id, sku_id), g in sales_df.groupby(["store_id", "sku_id"], sort=False):
        daily = g.groupby("sales_date", as_index=True)["qty"].sum().sort_index()
        if daily.empty:
            results[(int(store_id), str(sku_id))] = DemandStats(mean_daily=0.0, std_daily=0.0, count_days=0)
            continue

        # Reindex to continuous daily series to reflect zero-demand days
        full_idx = pd.date_range(daily.index.min(), daily.index.max(), freq="D")
        daily_full = daily.reindex(full_idx, fill_value=0.0).astype(float)

        if use_ses and daily_full.size >= 2:
            mean_daily = single_exponential_smoothing(daily_full.values, alpha)
        else:
            mean_daily = float(daily_full.mean())

        # Sample std over daily demand; if only 1 day, std = 0
        std_daily = float(daily_full.std(ddof=1)) if daily_full.size >= 2 else 0.0

        results[(int(store_id), str(sku_id))] = DemandStats(
            mean_daily=max(mean_daily, 0.0),
            std_daily=max(std_daily, 0.0),
            count_days=int(daily_full.size),
        )

    return results


def round_up_order(qty: float, moq: float, case_pack: float) -> int:
    target = max(0.0, qty)
    threshold = max(target, float(moq) if pd.notna(moq) else 0.0)

    pack = int(case_pack) if pd.notna(case_pack) and case_pack else 1
    pack = max(pack, 1)

    if pack > 1:
        rounded = int(np.ceil(threshold / pack) * pack)
    else:
        rounded = int(np.ceil(threshold))
    return int(max(0, rounded))


def load_inputs(data_dir: Path) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    sales = pd.read_csv(data_dir / "sales.csv")
    inventory = pd.read_csv(data_dir / "inventory.csv")
    lead_times = pd.read_csv(data_dir / "lead_times.csv")
    sku_master = pd.read_csv(data_dir / "sku_master.csv")

    # Normalize dtypes
    if "sales_date" in sales:
        sales["sales_date"] = pd.to_datetime(sales["sales_date"]).dt.date
    sales["qty"] = pd.to_numeric(sales["qty"], errors="coerce").fillna(0).astype(float)

    if "as_of_ts" in inventory:
        inventory["as_of_ts"] = pd.to_datetime(inventory["as_of_ts"])  # not used in calc, but parsed
    for col in ("on_hand", "in_transit"):
        inventory[col] = pd.to_numeric(inventory[col], errors="coerce").fillna(0).astype(float)

    for col in ("lead_time_days", "lead_time_std"):
        lead_times[col] = pd.to_numeric(lead_times[col], errors="coerce").astype(float)

    for col in ("case_pack", "moq"):
        sku_master[col] = pd.to_numeric(sku_master[col], errors="coerce").astype(float)

    return sales, inventory, lead_times, sku_master


def build_replenishment_plan(
    sales: pd.DataFrame,
    inventory: pd.DataFrame,
    lead_times: pd.DataFrame,
    sku_master: pd.DataFrame,
    service_level: float,
    use_ses: bool,
    alpha: float,
) -> pd.DataFrame:
    z = get_z_for_service_level(service_level)

    # Demand stats per (store, sku)
    demand_stats = compute_demand_stats_for_groups(sales, use_ses=use_ses, alpha=alpha)

    # Base keys from union of inventory and sales
    sales_keys = sales[["store_id", "sku_id"]].drop_duplicates()
    inv_keys = inventory[["store_id", "sku_id"]].drop_duplicates()
    keys = pd.concat([sales_keys, inv_keys], ignore_index=True).drop_duplicates()

    # Prepare inventory map
    inv = inventory.groupby(["store_id", "sku_id"], as_index=False).agg({
        "on_hand": "sum",
        "in_transit": "sum",
    })

    base = keys.merge(inv, on=["store_id", "sku_id"], how="left").fillna({"on_hand": 0.0, "in_transit": 0.0})

    # Lead time per sku_id (aggregate if multiple suppliers)
    lt = lead_times.groupby("sku_id", as_index=False).agg({
        "lead_time_days": "mean",
        "lead_time_std": "mean",
    })

    base = base.merge(lt, on="sku_id", how="left")
    base["lead_time_days"].fillna(7.0, inplace=True)
    base["lead_time_std"].fillna(0.0, inplace=True)

    # SKU attributes
    attrs = sku_master[["sku_id", "case_pack", "moq", "shelf_life_days", "perishable_flag"]].copy()
    base = base.merge(attrs, on="sku_id", how="left")
    base["case_pack"].fillna(1.0, inplace=True)
    base["moq"].fillna(0.0, inplace=True)

    # Compute per row
    out_rows = []
    for row in base.itertuples(index=False):
        key = (int(getattr(row, "store_id")), str(getattr(row, "sku_id")))
        stats: Optional[DemandStats] = demand_stats.get(key, DemandStats(0.0, 0.0, 0))

        mu_d = float(stats.mean_daily)
        sigma_d = float(stats.std_daily)

        mean_L = float(getattr(row, "lead_time_days"))
        std_L = float(getattr(row, "lead_time_std"))
        var_L = std_L ** 2

        mu_L = mu_d * mean_L
        sigma_L = float(np.sqrt(max(0.0, mean_L * (sigma_d ** 2) + (mu_d ** 2) * var_L)))

        safety_stock = z * sigma_L
        ROP = mu_L + safety_stock

        on_hand = float(getattr(row, "on_hand"))
        in_transit = float(getattr(row, "in_transit"))
        stock = on_hand + in_transit

        raw_roq = max(0.0, ROP - stock)
        roq = round_up_order(raw_roq, getattr(row, "moq"), getattr(row, "case_pack"))

        # Stockout in days based on current stock and expected daily demand
        stockout_in_days = float(stock / mu_d) if mu_d > 0 else np.nan

        out_rows.append({
            "store_id": key[0],
            "sku_id": key[1],
            "lead_time_days": mean_L,
            "on_hand": on_hand,
            "in_transit": in_transit,
            "mu_L": mu_L,
            "sigma_L": sigma_L,
            "safety_stock": safety_stock,
            "ROP": ROP,
            "stock": stock,
            "ROQ": int(roq),
            "stockout_in_days": stockout_in_days,
        })

    out_df = pd.DataFrame(out_rows)

    # Order columns as specified
    cols = [
        "store_id", "sku_id", "lead_time_days", "on_hand", "in_transit",
        "mu_L", "sigma_L", "safety_stock", "ROP", "stock", "ROQ", "stockout_in_days",
    ]
    out_df = out_df.reindex(columns=cols)

    # Sort for readability
    return out_df.sort_values(["store_id", "sku_id"]).reset_index(drop=True)


def main() -> None:
    args = parse_args()
    data_dir = Path(args.data_dir)
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    sales, inventory, lead_times, sku_master = load_inputs(data_dir)
    plan_df = build_replenishment_plan(
        sales=sales,
        inventory=inventory,
        lead_times=lead_times,
        sku_master=sku_master,
        service_level=float(args.service_level),
        use_ses=bool(args.use_ses),
        alpha=float(args.alpha),
    )

    plan_df.to_csv(output_path, index=False)
    print(f"Wrote replenishment plan to: {output_path}")


if __name__ == "__main__":
    main()


