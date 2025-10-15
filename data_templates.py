from __future__ import annotations

import io
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Tuple

import numpy as np
import pandas as pd
from zipfile import ZipFile, ZIP_DEFLATED


def _today_midnight_utc() -> datetime:
    return datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)


def make_sales_template(rows: int = 50, stores: int = 2, skus: int = 5, days: int = 30, seed: int = 42) -> pd.DataFrame:
    """
    Columns: sales_date,store_id,sku_id,qty,price,promo_flag
    - sales_date: last `days` days in UTC
    - qty: 5–20, ints
    - price: 49.00–149.00
    - promo_flag: 0/1 with small chance of 1s
    """
    rng = np.random.default_rng(seed)
    base_date = _today_midnight_utc().date()
    all_days = [base_date - timedelta(days=i) for i in range(days)][::-1]
    store_ids = list(range(1, stores + 1))
    sku_ids = list(range(1001, 1001 + skus))

    grid = [(d, s, k) for d in all_days for s in store_ids for k in sku_ids]
    if rows and rows < len(grid):
        rng.shuffle(grid)
        grid = grid[:rows]

    qty = rng.integers(5, 21, size=len(grid))
    price = rng.uniform(49.0, 149.0, size=len(grid)).round(2)
    promo = (rng.random(size=len(grid)) < 0.15).astype(int)

    df = pd.DataFrame(grid, columns=["sales_date", "store_id", "sku_id"])
    df["qty"] = qty.astype(int)
    df["price"] = price.astype(float)
    df["promo_flag"] = promo.astype(int)
    return df[["sales_date", "store_id", "sku_id", "qty", "price", "promo_flag"]]


def make_inventory_template(stores: int = 2, skus: int = 5, seed: int = 42) -> pd.DataFrame:
    """
    Columns: as_of_ts,store_id,sku_id,on_hand,in_transit
    - as_of_ts: today midnight UTC
    - on_hand: 20–100
    - in_transit: 0–40
    """
    rng = np.random.default_rng(seed + 1)
    as_of = _today_midnight_utc()
    store_ids = list(range(1, stores + 1))
    sku_ids = list(range(1001, 1001 + skus))
    grid = [(as_of, s, k) for s in store_ids for k in sku_ids]
    on_hand = rng.integers(20, 101, size=len(grid))
    in_transit = rng.integers(0, 41, size=len(grid))
    df = pd.DataFrame(grid, columns=["as_of_ts", "store_id", "sku_id"])
    df["on_hand"] = on_hand.astype(int)
    df["in_transit"] = in_transit.astype(int)
    return df[["as_of_ts", "store_id", "sku_id", "on_hand", "in_transit"]]


def make_lead_times_template(skus: int = 5, seed: int = 42) -> pd.DataFrame:
    """
    Columns: supplier_id,sku_id,lead_time_days,lead_time_std
    - lead_time_days: 5–10
    - lead_time_std: 1.0–2.0
    """
    rng = np.random.default_rng(seed + 2)
    sku_ids = list(range(1001, 1001 + skus))
    supplier_pool = [10, 11, 12]
    supplier_ids = rng.choice(supplier_pool, size=len(sku_ids), replace=True)
    lead_days = rng.integers(5, 11, size=len(sku_ids)).astype(int)
    lead_std = (rng.uniform(1.0, 2.0, size=len(sku_ids))).round(2)
    df = pd.DataFrame(
        {
            "supplier_id": supplier_ids.astype(int),
            "sku_id": sku_ids,
            "lead_time_days": lead_days,
            "lead_time_std": lead_std.astype(float),
        }
    )
    return df[["supplier_id", "sku_id", "lead_time_days", "lead_time_std"]]


def make_sku_master_template(skus: int = 5, seed: int = 42) -> pd.DataFrame:
    """
    Columns: sku_id,category,brand,case_pack,shelf_life_days,moq,perishable_flag
    - case_pack: 6, 12, 24
    - moq: 0, 12, 24
    - perishable_flag: mix of 0/1
    - shelf_life_days: 14 for perishables else >=90
    """
    rng = np.random.default_rng(seed + 3)
    sku_ids = list(range(1001, 1001 + skus))
    categories = ["Beverage", "Snack", "Grocery", "Dairy", "Produce"]
    brands = ["BrandA", "BrandB", "BrandC", "BrandD", "BrandE"]
    case_pack_choices = [6, 12, 24]
    moq_choices = [0, 12, 24]
    perishable = (rng.random(size=len(sku_ids)) < 0.3).astype(int)

    data = []
    for i, sku in enumerate(sku_ids):
        cat = random.choice(categories)
        br = random.choice(brands)
        cp = int(random.choice(case_pack_choices))
        moq = int(random.choice(moq_choices))
        per_flag = int(perishable[i])
        shelf_life = 14 if per_flag == 1 else int(random.choice([90, 120, 180, 365]))
        data.append((sku, cat, br, cp, shelf_life, moq, per_flag))
    df = pd.DataFrame(
        data,
        columns=["sku_id", "category", "brand", "case_pack", "shelf_life_days", "moq", "perishable_flag"],
    )
    return df[["sku_id", "category", "brand", "case_pack", "shelf_life_days", "moq", "perishable_flag"]]


def build_demo_pack(zip_path: str | None = "demo_pack.zip", seed: int = 42) -> io.BytesIO:
    """
    Build a demo ZIP containing:
      - sales.csv
      - inventory.csv
      - lead_times.csv
      - sku_master.csv

    Returns an in-memory BytesIO always. Also writes to ./out/<zip_path> if zip_path is provided.
    """
    sales = make_sales_template(rows=200, stores=2, skus=5, days=30, seed=seed)
    inventory = make_inventory_template(stores=2, skus=5, seed=seed)
    lead = make_lead_times_template(skus=5, seed=seed)
    sku = make_sku_master_template(skus=5, seed=seed)

    def _csv_bytes(df: pd.DataFrame) -> bytes:
        return df.to_csv(index=False).encode("utf-8")

    mem_zip = io.BytesIO()
    with ZipFile(mem_zip, mode="w", compression=ZIP_DEFLATED) as zf:
        zf.writestr("sales.csv", _csv_bytes(sales))
        zf.writestr("inventory.csv", _csv_bytes(inventory))
        zf.writestr("lead_times.csv", _csv_bytes(lead))
        zf.writestr("sku_master.csv", _csv_bytes(sku))
    mem_zip.seek(0)

    if zip_path:
        out_dir = Path("./out"); out_dir.mkdir(parents=True, exist_ok=True)
        disk_path = out_dir / Path(zip_path).name
        with open(disk_path, "wb") as f:
            f.write(mem_zip.getvalue())
        mem_zip.seek(0)

    return mem_zip



# --- Synthetic data generator (alphanumeric SKU IDs) ---
def generate_synthetic_data(
    *,
    num_skus: int = 100,
    num_stores: int = 10,
    num_sales_rows: int = 1000,
    start_date: str = "2025-09-01",
    end_date: str = "2025-10-01",
    seed: int = 42,
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    rng = np.random.default_rng(seed)

    # SKU master
    sku_ids = [f"sku_{i:03d}" for i in range(1, num_skus + 1)]
    categories = rng.choice(["Beverages", "Snacks", "Household", "Bakery", "Produce", "Dairy"], size=num_skus)
    brands = [f"Brand{chr(65 + (i % 26))}" for i in range(num_skus)]
    sku_master = pd.DataFrame({
        "sku_id": sku_ids,
        "category": categories,
        "brand": brands,
        "case_pack": rng.integers(6, 30, size=num_skus).astype(int),
        "shelf_life_days": rng.integers(90, 730, size=num_skus).astype(int),
        "moq": rng.integers(0, 24, size=num_skus).astype(int),
        "perishable_flag": rng.integers(0, 2, size=num_skus).astype(int),
    })

    # Suppliers: ensure at least +5 extra unique IDs
    num_suppliers = max(10, num_skus // 10) + 5
    supplier_ids = [f"sup_{i:02d}" for i in range(1, num_suppliers + 1)]
    lead_times = pd.DataFrame({
        "supplier_id": rng.choice(supplier_ids, size=num_skus),
        "sku_id": sku_ids,
        "lead_time_days": rng.integers(3, 15, size=num_skus).astype(int),
        "lead_time_std": np.round(rng.uniform(0.5, 2.5, size=num_skus), 1),
    })

    # Inventory snapshot for all store, sku pairs (or large subset)
    stores = [s for s in range(101, 101 + num_stores)]
    inv_rows = []
    as_of = pd.Timestamp(end_date).normalize()
    for store in stores:
        for sku in sku_ids:
            inv_rows.append({
                "as_of_ts": as_of,
                "store_id": store,
                "sku_id": sku,
                "on_hand": int(rng.integers(5, 120)),
                "in_transit": int(rng.integers(0, 30)),
            })
    inventory = pd.DataFrame(inv_rows)

    # Sales: randomly sample store/sku/day combinations
    days = pd.date_range(start_date, end_date, freq="D")
    sales_rows = []
    for _ in range(num_sales_rows):
        d = rng.choice(days)
        d_iso = pd.Timestamp(d).date().isoformat()
        sales_rows.append({
            "sales_date": d_iso,
            "store_id": int(rng.choice(stores)),
            "sku_id": str(rng.choice(sku_ids)),
            "qty": int(max(0, rng.poisson(6))),
            "price": float(np.round(rng.uniform(0.99, 29.99), 2)),
            "promo_flag": int(rng.integers(0, 2)),
        })
    sales = pd.DataFrame(sales_rows)

    return sales, inventory, lead_times, sku_master


def write_synthetic_to_data_dir(
    target_dir: Path,
    *,
    num_skus: int = 100,
    num_stores: int = 10,
    num_sales_rows: int = 1000,
    seed: int = 42,
) -> None:
    sales, inventory, lead_times, sku_master = generate_synthetic_data(
        num_skus=num_skus,
        num_stores=num_stores,
        num_sales_rows=num_sales_rows,
        seed=seed,
    )
    target_dir.mkdir(parents=True, exist_ok=True)
    sales.to_csv(target_dir / "sales.csv", index=False)
    inventory.to_csv(target_dir / "inventory.csv", index=False)
    lead_times.to_csv(target_dir / "lead_times.csv", index=False)
    sku_master.to_csv(target_dir / "sku_master.csv", index=False)

