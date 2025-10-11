import numpy as np
import pandas as pd

from pipeline_lib import compute_plan


def _mock_inputs() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    # 1 store, 3 SKUs with identical demand profiles
    days = pd.date_range("2025-09-01", periods=28, freq="D")
    rows = []
    for sku in ["skuA", "skuB", "skuC"]:
        for d in days:
            rows.append({
                "sales_date": d,
                "store_id": 101,
                "sku_id": sku,
                "qty": 10.0,
                "price": 2.0,
                "promo_flag": 0,
            })
    sales = pd.DataFrame(rows)

    inventory = pd.DataFrame({
        "as_of_ts": [pd.Timestamp("2025-10-01")] * 3,
        "store_id": [101, 101, 101],
        "sku_id": ["skuA", "skuB", "skuC"],
        "on_hand": [0.0, 0.0, 0.0],
        "in_transit": [0.0, 0.0, 0.0],
    })

    lead_times = pd.DataFrame({
        "supplier_id": ["sup", "sup", "sup"],
        "sku_id": ["skuA", "skuB", "skuC"],
        "lead_time_days": [7.0, 7.0, 7.0],
        "lead_time_std": [1.0, 1.0, 1.0],
    })

    sku_master = pd.DataFrame({
        "sku_id": ["skuA", "skuB", "skuC"],
        "category": ["Cat"]*3,
        "brand": ["Brand"]*3,
        "case_pack": [1, 1, 1],
        "shelf_life_days": [365, 365, 365],
        "moq": [0, 0, 0],
        "perishable_flag": [0, 0, 0],
    })

    return sales, inventory, lead_times, sku_master


def test_abc_overrides_change_service_levels_and_rop():
    sales, inventory, lead_times, sku_master = _mock_inputs()

    # Baseline: no ABC overrides, all at global 0.95
    plan_base = compute_plan(
        sales=sales,
        inventory=inventory,
        lead_times=lead_times,
        sku_master=sku_master,
        horizon=14,
        alpha=0.2,
        service_level_global=0.95,
        abc_overrides=None,
        lead_time_std=1.0,
        supplier_delay_days=0,
        apply_moq=True,
        apply_case_pack=True,
        budget_cap=None,
    )
    assert set(plan_base["sku_id"]) == {"skuA", "skuB", "skuC"}

    # With ABC overrides A>B>C
    abc_map = pd.DataFrame({"sku_id": ["skuA", "skuB", "skuC"], "abc_class": ["A", "B", "C"]})
    plan_abc = compute_plan(
        sales=sales,
        inventory=inventory,
        lead_times=lead_times,
        sku_master=sku_master,
        horizon=14,
        alpha=0.2,
        service_level_global=0.95,
        abc_overrides=abc_map,
        lead_time_std=1.0,
        supplier_delay_days=0,
        apply_moq=True,
        apply_case_pack=True,
        budget_cap=None,
    )

    rowA = plan_abc[plan_abc["sku_id"] == "skuA"].iloc[0]
    rowB = plan_abc[plan_abc["sku_id"] == "skuB"].iloc[0]
    rowC = plan_abc[plan_abc["sku_id"] == "skuC"].iloc[0]

    # All else equal, safety stock and ROP must follow A > B > C
    assert rowA["safety_stock"] > rowB["safety_stock"] > rowC["safety_stock"], "SS should follow A > B > C with higher service levels"
    assert rowA["ROP"] > rowB["ROP"] > rowC["ROP"], "ROP should follow A > B > C due to SS differences"


