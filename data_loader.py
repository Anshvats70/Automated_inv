"""
Unified data loader module for loading sales, inventory, lead_times, and sku_master data
from either CSV files or MySQL database.
"""
from __future__ import annotations

from pathlib import Path
from typing import Optional, Tuple
import pandas as pd
from sqlalchemy.engine import Engine

from db_config import get_engine
from db_queries import load_sales, load_inventory, load_lead_times, load_sku_master


def load_data_from_csv(
    sales_path: str | Path,
    inventory_path: str | Path,
    lead_times_path: str | Path,
    sku_master_path: str | Path,
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """
    Load data from CSV files.
    
    Args:
        sales_path: Path to sales.csv
        inventory_path: Path to inventory.csv
        lead_times_path: Path to lead_times.csv
        sku_master_path: Path to sku_master.csv
        
    Returns:
        Tuple of (sales_df, inventory_df, lead_times_df, sku_master_df)
    """
    sales = pd.read_csv(sales_path)
    inventory = pd.read_csv(inventory_path)
    lead_times = pd.read_csv(lead_times_path)
    sku_master = pd.read_csv(sku_master_path)

    # Parse date columns
    if "sales_date" in sales:
        sales["sales_date"] = pd.to_datetime(sales["sales_date"], errors="coerce")
    if "as_of_ts" in inventory:
        inventory["as_of_ts"] = pd.to_datetime(inventory["as_of_ts"], errors="coerce")

    # Handle missing values with appropriate defaults
    if not sales.empty:
        sales = sales.fillna({"qty": 0, "price": 0, "promo_flag": 0})
    if not inventory.empty:
        inventory = inventory.fillna({"on_hand": 0, "in_transit": 0})
    if not lead_times.empty:
        lead_times = lead_times.fillna({"lead_time_days": 7, "lead_time_std": 1.0})
    if not sku_master.empty:
        sku_master = sku_master.fillna({"case_pack": 1, "shelf_life_days": 365, "moq": 0, "perishable_flag": 0})

    # Coerce numerics (store_id and sku_id are VARCHAR in database, keep as strings)
    if "qty" in sales:
        sales["qty"] = pd.to_numeric(sales["qty"], errors="coerce").fillna(0).astype(float)
    if "price" in sales:
        sales["price"] = pd.to_numeric(sales["price"], errors="coerce").fillna(0).astype(float)
    if "promo_flag" in sales:
        sales["promo_flag"] = pd.to_numeric(sales["promo_flag"], errors="coerce").fillna(0).astype(int)
    
    for c in ("on_hand", "in_transit"):
        if c in inventory:
            inventory[c] = pd.to_numeric(inventory[c], errors="coerce").fillna(0).astype(float)
    
    for c in ("lead_time_days", "lead_time_std"):
        if c in lead_times:
            lead_times[c] = pd.to_numeric(lead_times[c], errors="coerce").fillna(7 if c == "lead_time_days" else 1.0).astype(float)
    
    for c in ("case_pack", "shelf_life_days", "moq", "perishable_flag"):
        if c in sku_master:
            sku_master[c] = pd.to_numeric(sku_master[c], errors="coerce").fillna(1 if c == "case_pack" else (365 if c == "shelf_life_days" else 0)).astype(int if c != "case_pack" else float)

    return sales, inventory, lead_times, sku_master


def load_data_from_db(
    engine: Optional[Engine] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    stores: Optional[list] = None,
    skus: Optional[list] = None,
    as_of_latest: bool = True,
    limit: Optional[int] = None,
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """
    Load data from MySQL database.
    
    Args:
        engine: SQLAlchemy engine (if None, will create one from environment variables)
        start_date: Filter sales from this date (YYYY-MM-DD format)
        end_date: Filter sales to this date (YYYY-MM-DD format)
        stores: List of store IDs to filter
        skus: List of SKU IDs to filter
        as_of_latest: If True, get latest inventory snapshot per (store, sku)
        limit: Maximum number of records to fetch per table (default: 5 for preview)
        
    Returns:
        Tuple of (sales_df, inventory_df, lead_times_df, sku_master_df)
    """
    if engine is None:
        engine = get_engine()
    
    # Load data from database with optional limit
    preview_limit = limit if limit is not None else 5  # Default to 5 records for preview
    sales = load_sales(
        engine, 
        start_date=start_date, 
        end_date=end_date, 
        stores=stores, 
        skus=skus,
        limit=preview_limit
    )
    inventory = load_inventory(engine, as_of_latest=as_of_latest, limit=preview_limit)
    lead_times_df = load_lead_times(engine, limit=preview_limit)
    sku_master = load_sku_master(engine, limit=preview_limit)
    
    # Apply additional filters if needed (for stores/skus not handled by query)
    if stores:
        inventory = inventory[inventory["store_id"].isin(stores)]
    if skus:
        inventory = inventory[inventory["sku_id"].isin(skus)]
        lead_times_df = lead_times_df[lead_times_df["sku_id"].isin(skus)]
        sku_master = sku_master[sku_master["sku_id"].isin(skus)]
    
    # Normalize types (same as CSV loading for consistency)
    if "sales_date" in sales:
        sales["sales_date"] = pd.to_datetime(sales["sales_date"], errors="coerce")
    if "as_of_ts" in inventory:
        inventory["as_of_ts"] = pd.to_datetime(inventory["as_of_ts"], errors="coerce")
    
    # Handle missing values with appropriate defaults
    if not sales.empty:
        sales = sales.fillna({"qty": 0, "price": 0, "promo_flag": 0})
    if not inventory.empty:
        inventory = inventory.fillna({"on_hand": 0, "in_transit": 0})
    if not lead_times_df.empty:
        lead_times_df = lead_times_df.fillna({"lead_time_days": 7, "lead_time_std": 1.0})
    if not sku_master.empty:
        sku_master = sku_master.fillna({"case_pack": 1, "shelf_life_days": 365, "moq": 0, "perishable_flag": 0})
    
    # Coerce numerics (store_id and sku_id are VARCHAR in database, keep as strings)
    if "qty" in sales:
        sales["qty"] = pd.to_numeric(sales["qty"], errors="coerce").fillna(0).astype(float)
    if "price" in sales:
        sales["price"] = pd.to_numeric(sales["price"], errors="coerce").fillna(0).astype(float)
    if "promo_flag" in sales:
        sales["promo_flag"] = pd.to_numeric(sales["promo_flag"], errors="coerce").fillna(0).astype(int)
    
    for c in ("on_hand", "in_transit"):
        if c in inventory:
            inventory[c] = pd.to_numeric(inventory[c], errors="coerce").fillna(0).astype(float)
    
    for c in ("lead_time_days", "lead_time_std"):
        if c in lead_times_df:
            lead_times_df[c] = pd.to_numeric(lead_times_df[c], errors="coerce").fillna(7 if c == "lead_time_days" else 1.0).astype(float)
    
    for c in ("case_pack", "shelf_life_days", "moq", "perishable_flag"):
        if c in sku_master:
            sku_master[c] = pd.to_numeric(sku_master[c], errors="coerce").fillna(1 if c == "case_pack" else (365 if c == "shelf_life_days" else 0)).astype(int if c != "case_pack" else float)
    
    return sales, inventory, lead_times_df, sku_master


def load_data(
    source: str = "csv",
    csv_sales_path: str | Path = "./data/sales.csv",
    csv_inventory_path: str | Path = "./data/inventory.csv",
    csv_lead_times_path: str | Path = "./data/lead_times.csv",
    csv_sku_master_path: str | Path = "./data/sku_master.csv",
    db_engine: Optional[Engine] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    stores: Optional[list] = None,
    skus: Optional[list] = None,
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """
    Unified data loader that can load from CSV or database.
    
    Args:
        source: Data source, either "csv" or "db" (database)
        csv_*_path: Paths to CSV files (used if source="csv")
        db_engine: SQLAlchemy engine (used if source="db", created from env if None)
        start_date: Filter sales from this date (database only)
        end_date: Filter sales to this date (database only)
        stores: Filter by store IDs (database only)
        skus: Filter by SKU IDs (database only)
        
    Returns:
        Tuple of (sales_df, inventory_df, lead_times_df, sku_master_df)
    """
    if source.lower() == "db" or source.lower() == "database":
        return load_data_from_db(
            engine=db_engine,
            start_date=start_date,
            end_date=end_date,
            stores=stores,
            skus=skus,
        )
    else:  # default to CSV
        return load_data_from_csv(
            sales_path=csv_sales_path,
            inventory_path=csv_inventory_path,
            lead_times_path=csv_lead_times_path,
            sku_master_path=csv_sku_master_path,
        )

