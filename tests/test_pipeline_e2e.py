import numpy as np
import pandas as pd

from pipeline_lib import compute_plan


def _tiny_inputs():
    days = pd.date_range("2025-09-01", periods=14, freq="D")
    sales = pd.DataFrame({
        "sales_date": days,
        "store_id": [101]*len(days),
        "sku_id": ["sku_demo"]*len(days),
        "qty": [10.0]*len(days),
        "price": [2.5]*len(days),
        "promo_flag": [0]*len(days),
    })
    inventory = pd.DataFrame({
        "as_of_ts": [pd.Timestamp("2025-10-01")],
        "store_id": [101],
        "sku_id": ["sku_demo"],
        "on_hand": [30.0],
        "in_transit": [10.0],
    })
    lead_times = pd.DataFrame({
        "supplier_id": ["sup_demo"],
        "sku_id": ["sku_demo"],
        "lead_time_days": [7.0],
        "lead_time_std": [1.0],
    })
    sku_master = pd.DataFrame({
        "sku_id": ["sku_demo"],
        "category": ["Beverages"],
        "brand": ["BrandX"],
        "case_pack": [6],
        "shelf_life_days": [365],
        "moq": [12],
        "perishable_flag": [0],
    })
    return sales, inventory, lead_times, sku_master


def test_compute_plan_e2e_minimal():
    sales, inventory, lead_times, sku_master = _tiny_inputs()

    plan = compute_plan(
        sales=sales,
        inventory=inventory,
        lead_times=lead_times,
        sku_master=sku_master,
        service_level_global=0.95,
        forecast_horizon=14,
        ses_alpha=0.2,
    )

    # Required columns subset
    required_cols = {
        "store_id", "sku_id", "lead_time_days", "on_hand", "in_transit",
        "mu_L", "sigma_L", "safety_stock", "ROP", "stock", "ROQ", "stockout_in_days", "risk"
    }
    missing = required_cols - set(plan.columns)
    assert not missing, f"Plan missing required columns: {missing}"

    # ROQ sanity
    roq = float(plan.iloc[0]["ROQ"])
    assert roq >= 0, "ROQ must be non-negative"
    assert abs(roq - round(roq)) < 1e-9, "ROQ should be whole-number after rounding"

    # risk bucket sanity
    assert plan.iloc[0]["risk"] in {"HIGH", "MED", "SAFE"}, "Risk must be one of HIGH/MED/SAFE"


def test_budget_cap_clips_and_costs():
    sales, inventory, lead_times, sku_master = _tiny_inputs()

    # Small budget to force clipping
    budget_cap = 25.0  # currency, with price ~2.5 => at most 10 units

    plan = compute_plan(
        sales=sales,
        inventory=inventory,
        lead_times=lead_times,
        sku_master=sku_master,
        service_level_global=0.95,
        forecast_horizon=14,
        ses_alpha=0.2,
        budget_cap=budget_cap,
    )

    # Compute approximate cost if not provided: ROQ * latest price
    if "po_cost" in plan.columns:
        total_cost = float(plan["po_cost"].sum())
    else:
        price = float(sales[sales["sku_id"] == plan.iloc[0]["sku_id"]]["price"].tail(1).mean())
        total_cost = float(plan["ROQ"].sum()) * price

    assert total_cost <= budget_cap + 1e-6, "Total estimated cost should respect budget_cap"

    if "clipped_by_budget" in plan.columns:
        assert plan["clipped_by_budget"].isin([True, False]).all(), "clipped_by_budget must be boolean"
        assert plan["clipped_by_budget"].any(), "At least one row should be clipped by budget in this scenario"

