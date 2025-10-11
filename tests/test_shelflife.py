import numpy as np
import pandas as pd

from pipeline_lib import compute_plan


def _inputs_perishable_vs_non():
    days = pd.date_range("2025-09-01", periods=14, freq="D")
    # High demand to push large ROQ
    sales_rows = []
    for sku in ["sku_per", "sku_non"]:
        for d in days:
            sales_rows.append({
                "sales_date": d,
                "store_id": 101,
                "sku_id": sku,
                "qty": 20.0,  # high baseline demand
                "price": 3.0,
                "promo_flag": 0,
            })
    sales = pd.DataFrame(sales_rows)

    inventory = pd.DataFrame({
        "as_of_ts": [pd.Timestamp("2025-10-01"), pd.Timestamp("2025-10-01")],
        "store_id": [101, 101],
        "sku_id": ["sku_per", "sku_non"],
        "on_hand": [0.0, 0.0],
        "in_transit": [0.0, 0.0],
    })

    lead_times = pd.DataFrame({
        "supplier_id": ["sup", "sup"],
        "sku_id": ["sku_per", "sku_non"],
        "lead_time_days": [7.0, 7.0],
        "lead_time_std": [1.0, 1.0],
    })

    sku_master = pd.DataFrame({
        "sku_id": ["sku_per", "sku_non"],
        "category": ["Cat", "Cat"],
        "brand": ["Brand", "Brand"],
        "case_pack": [1, 1],
        "shelf_life_days": [14, 3650],  # perishable vs non-perishable
        "moq": [0, 0],
        "perishable_flag": [1, 0],
    })

    return sales, inventory, lead_times, sku_master


def test_shelf_life_caps_perishable_roq():
    sales, inventory, lead_times, sku_master = _inputs_perishable_vs_non()

    plan = compute_plan(
        sales=sales,
        inventory=inventory,
        lead_times=lead_times,
        sku_master=sku_master,
        service_level_global=0.95,
        forecast_horizon=14,
        ses_alpha=0.2,
        shelf_life_cap_days=14,  # enable capping
    )

    row_per = plan[plan["sku_id"] == "sku_per"].iloc[0]
    row_non = plan[plan["sku_id"] == "sku_non"].iloc[0]

    # With capping, perishable should have ROQ no greater than non-perishable under same conditions
    assert row_per["ROQ"] <= row_non["ROQ"], "Perishable ROQ should be capped at or below non-perishable ROQ with shelf-life cap"


