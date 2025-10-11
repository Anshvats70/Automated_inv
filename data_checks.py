from __future__ import annotations

from typing import Iterable, Optional

import numpy as np
import pandas as pd


class DataValidationError(ValueError):
    pass


def _ensure_columns(df: pd.DataFrame, required: Iterable[str], name: str) -> None:
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise DataValidationError(f"{name}: missing required columns: {missing}; present={list(df.columns)}")


def _validate_non_null(df: pd.DataFrame, cols: Iterable[str], name: str) -> None:
    null_cols = []
    for c in cols:
        if df[c].isna().any():
            null_cols.append((c, int(df[c].isna().sum())))
    if null_cols:
        details = ", ".join([f"{c}({n})" for c, n in null_cols])
        raise DataValidationError(f"{name}: nulls in critical fields -> {details}")


def _parse_date_column(df: pd.DataFrame, col: str, name: str) -> None:
    if col not in df.columns:
        raise DataValidationError(f"{name}: expected date column '{col}' not found")
    # Coerce errors to NaT to detect bad rows
    parsed = pd.to_datetime(df[col], errors="coerce")
    bad_mask = parsed.isna() & df[col].notna()
    if bool(bad_mask.any()):
        bad_examples = df.loc[bad_mask, col].astype(str).head(5).tolist()
        raise DataValidationError(
            f"{name}: failed to parse '{col}' for {int(bad_mask.sum())} rows. Examples: {bad_examples}"
        )
    # Assign back (ok if all NaN on empty frames)
    df[col] = parsed


def validate_sales_df(sales: pd.DataFrame) -> None:
    name = "sales.csv"
    required = ["sales_date", "store_id", "sku_id", "qty"]
    _ensure_columns(sales, required, name)
    _parse_date_column(sales, "sales_date", name)
    _validate_non_null(sales, ["store_id", "sku_id", "qty"], name)

    # qty should be numeric and non-negative
    qty = pd.to_numeric(sales["qty"], errors="coerce")
    bad_qty_mask = qty.isna() | (qty < 0)
    if bool(bad_qty_mask.any()):
        raise DataValidationError(
            f"{name}: invalid 'qty' for {int(bad_qty_mask.sum())} rows (NaN or negative)."
        )

    # duplicates by (sales_date, store_id, sku_id)
    dup_mask = sales.duplicated(subset=["sales_date", "store_id", "sku_id"], keep=False)
    if bool(dup_mask.any()):
        examples = (
            sales.loc[dup_mask, ["sales_date", "store_id", "sku_id"]]
            .drop_duplicates()
            .head(10)
            .to_dict(orient="records")
        )
        raise DataValidationError(
            f"{name}: duplicate rows found on keys (sales_date, store_id, sku_id). Examples: {examples}"
        )


def validate_inventory_df(inventory: pd.DataFrame) -> None:
    name = "inventory.csv"
    required = ["as_of_ts", "store_id", "sku_id", "on_hand", "in_transit"]
    _ensure_columns(inventory, required, name)
    if inventory.empty:
        raise DataValidationError(f"{name}: no rows found; inventory snapshot is required")
    _parse_date_column(inventory, "as_of_ts", name)
    _validate_non_null(inventory, ["on_hand", "in_transit"], name)

    # on_hand, in_transit should be numeric and >= 0
    for c in ("on_hand", "in_transit"):
        vals = pd.to_numeric(inventory[c], errors="coerce")
        bad = vals.isna() | (vals < 0)
        if bool(bad.any()):
            raise DataValidationError(f"{name}: invalid '{c}' for {int(bad.sum())} rows (NaN or negative)")

    # latest snapshot exists (max as_of_ts present and has rows)
    if inventory["as_of_ts"].isna().all():
        raise DataValidationError(f"{name}: all 'as_of_ts' values are NaT after parsing")
    latest_ts = inventory["as_of_ts"].max()
    latest_rows = inventory.loc[inventory["as_of_ts"] == latest_ts]
    if latest_rows.empty:
        raise DataValidationError(f"{name}: failed to locate rows for latest snapshot at {latest_ts}")


def validate_lead_times_df(lead_times: pd.DataFrame) -> None:
    name = "lead_times.csv"
    required = ["sku_id", "lead_time_days"]
    _ensure_columns(lead_times, required, name)
    _validate_non_null(lead_times, ["sku_id", "lead_time_days"], name)

    ltd = pd.to_numeric(lead_times["lead_time_days"], errors="coerce")
    bad_days = ltd.isna() | (ltd <= 0)
    if bool(bad_days.any()):
        bad_items = lead_times.loc[bad_days, ["sku_id", "lead_time_days"]].head(10).to_dict(orient="records")
        raise DataValidationError(
            f"{name}: 'lead_time_days' must be > 0 for all rows. Examples: {bad_items}"
        )

    if "lead_time_std" in lead_times.columns:
        lts = pd.to_numeric(lead_times["lead_time_std"], errors="coerce")
        bad_std = lts.isna() | (lts < 0)
        if bool(bad_std.any()):
            examples = lead_times.loc[bad_std, ["sku_id", "lead_time_std"]].head(10).to_dict(orient="records")
            raise DataValidationError(
                f"{name}: 'lead_time_std' must be >= 0 where provided. Examples: {examples}"
            )


def validate_sku_master_df(sku_master: pd.DataFrame) -> None:
    name = "sku_master.csv"
    required = ["sku_id", "case_pack", "moq"]
    _ensure_columns(sku_master, required, name)
    _validate_non_null(sku_master, ["sku_id", "case_pack", "moq"], name)

    cp = pd.to_numeric(sku_master["case_pack"], errors="coerce")
    moq = pd.to_numeric(sku_master["moq"], errors="coerce")
    bad_cp = cp.isna() | (cp < 1)
    bad_moq = moq.isna() | (moq < 0)
    if bool(bad_cp.any()):
        examples = sku_master.loc[bad_cp, ["sku_id", "case_pack"]].head(10).to_dict(orient="records")
        raise DataValidationError(f"{name}: 'case_pack' must be >= 1. Examples: {examples}")
    if bool(bad_moq.any()):
        examples = sku_master.loc[bad_moq, ["sku_id", "moq"]].head(10).to_dict(orient="records")
        raise DataValidationError(f"{name}: 'moq' must be >= 0. Examples: {examples}")

    if "perishable_flag" in sku_master.columns:
        bad_per = ~sku_master["perishable_flag"].isin([0, 1, True, False]) & sku_master["perishable_flag"].notna()
        if bool(bad_per.any()):
            examples = sku_master.loc[bad_per, ["sku_id", "perishable_flag"]].head(10).to_dict(orient="records")
            raise DataValidationError(
                f"{name}: 'perishable_flag' must be 0/1 or boolean where provided. Examples: {examples}"
            )


def validate_all(sales: pd.DataFrame, inventory: pd.DataFrame, lead_times: pd.DataFrame, sku_master: pd.DataFrame) -> None:
    """Run all validations. Raises DataValidationError (ValueError) on first failure."""
    validate_sales_df(sales)
    validate_inventory_df(inventory)
    validate_lead_times_df(lead_times)
    validate_sku_master_df(sku_master)


