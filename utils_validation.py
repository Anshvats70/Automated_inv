from __future__ import annotations

from typing import Dict, List

import pandas as pd


def required_columns() -> Dict[str, List[str]]:
    return {
        "sales.csv": ["sales_date", "store_id", "sku_id", "qty", "price", "promo_flag"],
        "inventory.csv": ["as_of_ts", "store_id", "sku_id", "on_hand", "in_transit"],
        "lead_times.csv": ["supplier_id", "sku_id", "lead_time_days", "lead_time_std"],
        "sku_master.csv": ["sku_id", "category", "brand", "case_pack", "shelf_life_days", "moq", "perishable_flag"],
    }


def validate_schema(df: pd.DataFrame, expected_cols: List[str], name: str) -> None:
    got = list(df.columns)
    missing = [c for c in expected_cols if c not in got]
    extra = [c for c in got if c not in expected_cols]
    msgs: List[str] = []
    if missing:
        msgs.append(f"Missing columns: {', '.join(missing)}")
    if extra:
        msgs.append(f"Unexpected columns: {', '.join(extra)}")
    if msgs:
        raise ValueError(f"{name} schema invalid. " + " | ".join(msgs))


def _coerce_numeric(df: pd.DataFrame, cols: List[str], kind: str, name: str) -> pd.DataFrame:
    out = df.copy()
    for c in cols:
        if c not in out.columns:
            continue
        if kind == "int":
            # Convert to numeric, coercing errors to NaN
            out[c] = pd.to_numeric(out[c], errors="coerce")
            
            # Check for non-numeric values that couldn't be converted
            non_numeric_mask = pd.isna(out[c]) & (df[c].astype(str).str.strip() != '')
            if non_numeric_mask.any():
                bad = out[non_numeric_mask].head(5)
                raise ValueError(f"{name}: Non-numeric values in integer column '{c}'. Examples:\n{bad}")
            
            # Round and convert to nullable int type (handles NaN values)
            out[c] = out[c].round().astype("Int64")
            
        elif kind == "float":
            out[c] = pd.to_numeric(out[c], errors="coerce")
            
            # Check for non-numeric values that couldn't be converted
            non_numeric_mask = pd.isna(out[c]) & (df[c].astype(str).str.strip() != '')
            if non_numeric_mask.any():
                bad = out[non_numeric_mask].head(5)
                raise ValueError(f"{name}: Non-numeric values in float column '{c}'. Examples:\n{bad}")
    return out


def coerce_types(df: pd.DataFrame, name: str) -> pd.DataFrame:
    expected = required_columns()
    if name not in expected:
        return df.copy()

    out = df.copy()
    if name == "sales.csv":
        out["sales_date"] = pd.to_datetime(out["sales_date"], errors="coerce")
        if out["sales_date"].isna().any():
            bad = out[out["sales_date"].isna()].head(5)
            raise ValueError(f"sales.csv: Unparseable sales_date. Examples:\n{bad}")
        # store_id and sku_id are VARCHAR in database, keep as strings
        out = _coerce_numeric(out, ["qty", "promo_flag"], "int", name)
        out = _coerce_numeric(out, ["price"], "float", name)

    elif name == "inventory.csv":
        out["as_of_ts"] = pd.to_datetime(out["as_of_ts"], errors="coerce")
        if out["as_of_ts"].isna().any():
            bad = out[out["as_of_ts"].isna()].head(5)
            raise ValueError(f"inventory.csv: Unparseable as_of_ts. Examples:\n{bad}")
        # store_id and sku_id are VARCHAR in database, keep as strings
        out = _coerce_numeric(out, ["on_hand", "in_transit"], "int", name)

    elif name == "lead_times.csv":
        # supplier_id and sku_id are VARCHAR in database, keep as strings
        out = _coerce_numeric(out, ["lead_time_days"], "int", name)
        out = _coerce_numeric(out, ["lead_time_std"], "float", name)

    elif name == "sku_master.csv":
        # sku_id is VARCHAR in database, keep as string
        out = _coerce_numeric(out, ["case_pack", "shelf_life_days", "moq", "perishable_flag"], "int", name)
        # category/brand left as strings

    return out


def validate_values(df: pd.DataFrame, name: str) -> None:
    if name == "sales.csv":
        # Only validate non-null values
        if df["qty"].notna().any() and (df["qty"].dropna() < 0).any():
            raise ValueError("sales.csv: qty must be >= 0.")
        if df["price"].notna().any() and (df["price"].dropna() < 0).any():
            raise ValueError("sales.csv: price must be >= 0.")
        if df["promo_flag"].notna().any():
            bad_flags = ~df["promo_flag"].dropna().isin([0, 1])
            if bad_flags.any():
                raise ValueError("sales.csv: promo_flag must be 0 or 1.")

    elif name == "inventory.csv":
        # Only validate non-null values
        if df["on_hand"].notna().any() and (df["on_hand"].dropna() < 0).any():
            raise ValueError("inventory.csv: on_hand must be >= 0.")
        if df["in_transit"].notna().any() and (df["in_transit"].dropna() < 0).any():
            raise ValueError("inventory.csv: in_transit must be >= 0.")

    elif name == "lead_times.csv":
        # Only validate non-null values
        if df["lead_time_days"].notna().any() and (df["lead_time_days"].dropna() < 1).any():
            raise ValueError("lead_times.csv: lead_time_days must be >= 1.")
        if df["lead_time_std"].notna().any() and (df["lead_time_std"].dropna() < 0).any():
            raise ValueError("lead_times.csv: lead_time_std must be >= 0.")

    elif name == "sku_master.csv":
        # Only validate non-null values
        if df["case_pack"].notna().any() and (df["case_pack"].dropna() < 1).any():
            raise ValueError("sku_master.csv: case_pack must be >= 1.")
        if df["moq"].notna().any() and (df["moq"].dropna() < 0).any():
            raise ValueError("sku_master.csv: moq must be >= 0.")
        if df["perishable_flag"].notna().any():
            bad_flags = ~df["perishable_flag"].dropna().isin([0, 1])
            if bad_flags.any():
                raise ValueError("sku_master.csv: perishable_flag must be 0 or 1.")


def default_config() -> Dict:
    return {
        "service_level_global": 0.95,
        "abc_overrides_enabled": False,
        "service_level_abc": {"A": 0.975, "B": 0.95, "C": 0.90},
        "lead_time_days_default": 7,
        "lead_time_std_days": 1.0,
        "supplier_delay_days": 0,
        "forecast_horizon_days": 14,
        "ses_alpha": 0.2,
        "apply_moq": True,
        "apply_case_pack": True,
        "shelf_life_cap_days": 0,
        "budget_cap": 0.0,
        "promo_uplift_pct": 30,
        "promo_days": 7,
        "price_cut_pct": 0,
        "default_store_filter": "All",
        "default_risk_filter": "All",
    }


def validate_config(cfg: Dict) -> List[str]:
    errs: List[str] = []
    if cfg.get("service_level_global") not in [0.90, 0.95, 0.975]:
        errs.append("Service level must be 0.90, 0.95, or 0.975")
    if not (1 <= int(cfg.get("lead_time_days_default", 7)) <= 60):
        errs.append("Lead time must be 1–60 days")
    if not (0 <= float(cfg.get("lead_time_std_days", 1.0)) <= 10):
        errs.append("Lead time std must be 0–10 days")
    if not (0 <= int(cfg.get("supplier_delay_days", 0)) <= 14):
        errs.append("Supplier delay must be 0–14 days")
    if not (7 <= int(cfg.get("forecast_horizon_days", 14)) <= 60):
        errs.append("Horizon must be 7–60 days")
    if not (0.05 <= float(cfg.get("ses_alpha", 0.2)) <= 0.5):
        errs.append("SES alpha must be 0.05–0.5")
    if int(cfg.get("shelf_life_cap_days", 0)) < 0:
        errs.append("Shelf-life cap must be ≥ 0")
    if float(cfg.get("budget_cap", 0.0)) < 0:
        errs.append("Budget cap must be ≥ 0")
    if not (-50 <= int(cfg.get("promo_uplift_pct", 30)) <= 200):
        errs.append("Promo uplift % must be between -50 and 200")
    if not (0 <= int(cfg.get("promo_days", 7)) <= 60):
        errs.append("Promo days must be 0–60")
    if not (-90 <= int(cfg.get("price_cut_pct", 0)) <= 90):
        errs.append("Price cut % must be between -90 and 90")
    return errs


