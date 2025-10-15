from __future__ import annotations

from typing import Dict, Iterable, List, Optional, Tuple, Union
import numpy as np
import pandas as pd

from forecast import forecast_ses
from replenish import reorder_metrics


ABC_DEFAULT_LEVELS: Dict[str, float] = {"A": 0.975, "B": 0.95, "C": 0.90}


def _aggregate_sales_daily(sales: pd.DataFrame) -> pd.DataFrame:
    if sales.empty:
        return pd.DataFrame(columns=["store_id", "sku_id", "sales_date", "qty"]).astype({"qty": float})
    s = sales.copy()
    s["sales_date"] = pd.to_datetime(s["sales_date"], errors="coerce")
    s["qty"] = pd.to_numeric(s["qty"], errors="coerce").fillna(0).astype(float)
    daily = (
        s.groupby(["store_id", "sku_id", "sales_date"], as_index=False)["qty"].sum()
         .sort_values(["store_id", "sku_id", "sales_date"]).reset_index(drop=True)
    )
    return daily


def _continuous_series(daily: pd.DataFrame, store_id, sku_id) -> np.ndarray:
    g = daily[(daily["store_id"] == store_id) & (daily["sku_id"] == sku_id)]
    if g.empty:
        return np.array([], dtype=float)
    g = g.sort_values("sales_date")
    idx = pd.date_range(g["sales_date"].min(), g["sales_date"].max(), freq="D")
    s = g.set_index("sales_date")["qty"].reindex(idx, fill_value=0.0).astype(float)
    return s.values


def _latest_inventory(inventory: pd.DataFrame, store_id, sku_id) -> Tuple[float, float]:
    g = inventory[(inventory["store_id"] == store_id) & (inventory["sku_id"] == sku_id)]
    if g.empty:
        return 0.0, 0.0
    g = g.copy().sort_values("as_of_ts")
    row = g.iloc[-1]
    return float(row.get("on_hand", 0.0)), float(row.get("in_transit", 0.0))


def _lead_time_for_sku(lead_times: pd.DataFrame, sku_id, default_days: float, add_delay_days: float) -> Tuple[float, Optional[str]]:
    g = lead_times[lead_times["sku_id"] == sku_id]
    supplier_id = None
    if g.empty:
        return float(default_days + add_delay_days), supplier_id
    supplier_id = str(g.iloc[0].get("supplier_id", "")) if "supplier_id" in g.columns else None
    lt = float(g["lead_time_days"].mean()) if "lead_time_days" in g else float(default_days)
    return float(lt + add_delay_days), supplier_id


def _sku_specs(sku_master: pd.DataFrame, sku_id) -> Tuple[float, float, Optional[int], Optional[int], Optional[str]]:
    g = sku_master[sku_master["sku_id"] == sku_id]
    if g.empty:
        return 1.0, 0.0, None, None, None
    row = g.iloc[0]
    case_pack = float(row.get("case_pack", 1.0)) if pd.notna(row.get("case_pack", np.nan)) else 1.0
    moq = float(row.get("moq", 0.0)) if pd.notna(row.get("moq", np.nan)) else 0.0
    shelf_life_days = int(row.get("shelf_life_days")) if pd.notna(row.get("shelf_life_days", np.nan)) else None
    perishable_flag = int(row.get("perishable_flag")) if pd.notna(row.get("perishable_flag", np.nan)) else None
    category = str(row.get("category")) if "category" in row else None
    return case_pack, moq, shelf_life_days, perishable_flag, category


def _unit_price_from_sales(sales: pd.DataFrame, sku_id) -> float:
    g = sales[sales["sku_id"] == sku_id]
    if g.empty or "price" not in g:
        return 1.0
    prices = pd.to_numeric(g["price"], errors="coerce")
    p = float(prices.dropna().tail(10).mean()) if prices.notna().any() else 1.0
    return max(p, 0.01)


def _apply_whatifs(forecast_vec: np.ndarray, promo_uplift_pct: float, promo_days: int, price_cut_pct: float) -> np.ndarray:
    out = forecast_vec.copy()
    if promo_days > 0 and promo_uplift_pct != 0.0:
        out[:promo_days] = out[:promo_days] * (1.0 + float(promo_uplift_pct))
    if price_cut_pct != 0.0:
        out = out * (1.0 + float(price_cut_pct))
    return out


def _service_level_for_sku(sku_id, abc_overrides: Optional[Union[Dict[str, str], pd.DataFrame]], default_level: float) -> float:
    if abc_overrides is None:
        return float(default_level)
    if isinstance(abc_overrides, dict):
        cls = abc_overrides.get(str(sku_id))
        return float(ABC_DEFAULT_LEVELS.get(str(cls).upper(), default_level)) if cls is not None else float(default_level)
    if isinstance(abc_overrides, pd.DataFrame):
        m = abc_overrides
        if "sku_id" in m.columns and "abc_class" in m.columns:
            g = m[m["sku_id"] == sku_id]
            if not g.empty:
                cls = str(g.iloc[0]["abc_class"]).upper()
                return float(ABC_DEFAULT_LEVELS.get(cls, default_level))
    return float(default_level)


def _estimate_stockout_days(stock: float, forecast: np.ndarray, fallback_level: float) -> float:
    if stock <= 0:
        return 0.0
    if forecast.size == 0:
        return np.inf if fallback_level <= 0 else float(stock / max(fallback_level, 1e-9))
    cum = np.cumsum(forecast)
    idx = np.argmax(cum >= stock)
    if cum[idx] < stock:
        return np.inf if fallback_level <= 0 else float(stock / max(fallback_level, 1e-9))
    prev_cum = float(cum[idx - 1]) if idx > 0 else 0.0
    day_demand = float(forecast[idx])
    if day_demand <= 0:
        return float(idx + 1)
    remaining = stock - prev_cum
    frac = remaining / day_demand
    return float(idx) + float(frac)


def compute_plan(
    sales: pd.DataFrame,
    inventory: pd.DataFrame,
    lead_times: pd.DataFrame,
    sku_master: pd.DataFrame,
    *,
    horizon: int = 14,
    alpha: float | None = None,
    # Backward-compatible arg names
    forecast_horizon: int | None = None,
    ses_alpha: float | None = None,
    service_level_global: float = 0.95,
    abc_overrides: Optional[Union[Dict[str, str], pd.DataFrame]] = None,
    lead_time_std: float = 1.0,
    supplier_delay_days: int = 0,
    apply_moq: bool = True,
    apply_case_pack: bool = True,
    budget_cap: Optional[float] = None,
    # new config params
    promo_uplift_pct: float = 0.0,
    promo_days: int = 0,
    price_cut_pct: float = 0.0,
    shelf_life_cap_days: Optional[int] = None,
) -> pd.DataFrame:
    """Compute replenishment plan and apply greedy budget allocator if budget_cap provided."""
    try:
        inv = inventory.copy()
        inv["as_of_ts"] = pd.to_datetime(inv["as_of_ts"], errors="coerce")
        for c in ["on_hand", "in_transit"]:
            inv[c] = pd.to_numeric(inv[c], errors="coerce").fillna(0).astype(float)

        lt = lead_times.copy()
        lt["lead_time_days"] = pd.to_numeric(lt.get("lead_time_days", 7), errors="coerce").fillna(7).astype(float)

        sku = sku_master.copy()
        sku["case_pack"] = pd.to_numeric(sku.get("case_pack", 1), errors="coerce").fillna(1).astype(float)
        sku["moq"] = pd.to_numeric(sku.get("moq", 0), errors="coerce").fillna(0).astype(float)
        if "perishable_flag" not in sku.columns:
            sku["perishable_flag"] = 0

        daily = _aggregate_sales_daily(sales)

        sales_keys = daily[["store_id", "sku_id"]].drop_duplicates() if not daily.empty else pd.DataFrame(columns=["store_id", "sku_id"])
        inv_keys = inv[["store_id", "sku_id"]].drop_duplicates() if not inv.empty else pd.DataFrame(columns=["store_id", "sku_id"])
        keys = pd.concat([sales_keys, inv_keys], ignore_index=True).drop_duplicates()

        # Resolve horizon/alpha allowing legacy names
        eff_horizon = int(forecast_horizon if forecast_horizon is not None else horizon)
        eff_alpha = float(ses_alpha if ses_alpha is not None else (alpha if alpha is not None else 0.2))

        rows: List[Dict[str, float]] = []
        for rec in keys.itertuples(index=False):
            store_id = getattr(rec, "store_id")
            sku_id = getattr(rec, "sku_id")

            series = _continuous_series(daily, store_id, sku_id)
            if series.size >= 1:
                fc, level, used_alpha, resid_std = forecast_ses(series, horizon=eff_horizon, alpha=eff_alpha)
            else:
                level = 0.0
                resid_std = 0.0
                fc = np.zeros(eff_horizon, dtype=float)

            # apply what-ifs on forecast before metrics
            fc = _apply_whatifs(fc, promo_uplift_pct=float(promo_uplift_pct), promo_days=int(promo_days), price_cut_pct=float(price_cut_pct))

            on_hand, in_transit = _latest_inventory(inv, store_id, sku_id)
            lt_days, supplier_id = _lead_time_for_sku(lt, sku_id, default_days=7.0, add_delay_days=float(supplier_delay_days))
            case_pack, moq, shelf_life_days, perishable_flag, category = _sku_specs(sku, sku_id)

            svc = _service_level_for_sku(sku_id, abc_overrides=abc_overrides, default_level=service_level_global)

            metrics = reorder_metrics(
                forecast_next_days=fc,
                lead_time_days=lt_days,
                on_hand=on_hand,
                in_transit=in_transit,
                case_pack=case_pack,
                moq=moq,
                resid_std=max(resid_std, float(lead_time_std)),
                service_level=svc,
                apply_case_pack=apply_case_pack,
                apply_moq=apply_moq,
            )

            # Shelf-life cap for perishables when configured
            if shelf_life_cap_days is not None and int(shelf_life_cap_days) > 0 and int(perishable_flag or 0) == 1:
                daily_level = float(level)
                max_stock_allowed = daily_level * float(shelf_life_cap_days)
                cap_roq = max(0.0, max_stock_allowed - metrics["stock"])
                # reuse rounding logic via reorder_metrics with one-shot target
                cap_metrics = reorder_metrics(
                    forecast_next_days=[cap_roq],
                    lead_time_days=0,
                    on_hand=0,
                    in_transit=0,
                    case_pack=case_pack,
                    moq=moq,
                    resid_std=0.0,
                    service_level=svc,
                    apply_case_pack=apply_case_pack,
                    apply_moq=apply_moq,
                )
                metrics["ROQ"] = min(metrics["ROQ"], cap_metrics["ROQ"])

            stockout_in_days = _estimate_stockout_days(metrics["stock"], fc, fallback_level=level)
            unit_price = _unit_price_from_sales(sales, sku_id)

            risk = "SAFE"
            if metrics["ROQ"] > 0 and stockout_in_days <= lt_days:
                risk = "HIGH"
            elif metrics["ROQ"] > 0:
                risk = "MED"

            # ABC class default to B unless provided
            abc_class = "B"
            if isinstance(abc_overrides, dict):
                abc_class = str(abc_overrides.get(str(sku_id), "B")).upper()
            elif isinstance(abc_overrides, pd.DataFrame) and "abc_class" in abc_overrides.columns:
                g = abc_overrides[abc_overrides["sku_id"] == sku_id]
                if not g.empty:
                    abc_class = str(g.iloc[0]["abc_class"]).upper()

            rows.append({
                "store_id": store_id,
                "sku_id": sku_id,
                "supplier_id": supplier_id,
                "category": category,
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
                "unit_price": float(unit_price),
                "risk": risk,
                "abc_class": abc_class,
            })

        out = pd.DataFrame(rows)
        if out.empty:
            return out

        # Greedy budget allocator (only apply when a positive cap is provided)
        if budget_cap is not None and float(budget_cap) > 0:
            df = out.copy()
            # priority maps
            risk_prio = {"HIGH": 0, "MED": 1, "SAFE": 2}
            abc_prio = {"A": 0, "B": 1, "C": 2}
            df["_risk_prio"] = df["risk"].map(risk_prio).fillna(2)
            df["_abc_prio"] = df["abc_class"].map(abc_prio).fillna(1)
            df["_need"] = (df["ROP"] - df["stock"]).clip(lower=0.0)

            remaining = float(budget_cap)
            alloc = np.zeros(len(df), dtype=float)
            clipped = np.zeros(len(df), dtype=bool)

            for idx in df.sort_values(["_risk_prio", "_abc_prio", "_need"], ascending=[True, True, False]).index:
                roq = float(df.at[idx, "ROQ"]) if np.isfinite(df.at[idx, "ROQ"]) else 0.0
                price = float(df.at[idx, "unit_price"]) if np.isfinite(df.at[idx, "unit_price"]) else 1.0
                price = max(price, 0.01)
                if remaining <= 0 or roq <= 0:
                    alloc[idx] = 0.0
                    clipped[idx] = roq > 0
                    continue
                max_qty = int(np.floor(remaining / price))
                qty = float(min(roq, max_qty))
                alloc[idx] = qty
                clipped[idx] = qty < roq
                remaining -= qty * price

            df["ROQ"] = alloc
            df["po_cost"] = df["ROQ"] * df["unit_price"]
            df["budget_used"] = float(budget_cap) - remaining
            df["budget_cap"] = float(budget_cap)
            df["clipped_by_budget"] = clipped
            out = df.drop(columns=["_risk_prio", "_abc_prio", "_need"], errors="ignore")

        # derive est_cost for completeness (same as po_cost if budget applied)
        if "po_cost" not in out.columns:
            out["po_cost"] = out["ROQ"] * out["unit_price"]
        if budget_cap is not None and float(budget_cap) > 0 and "budget_used" not in out.columns:
            out["budget_used"] = out["po_cost"].sum()
            out["budget_cap"] = float(budget_cap)
            out["clipped_by_budget"] = False

        out = out.sort_values(["store_id", "sku_id"]).reset_index(drop=True)
        return out
    except Exception as e:
        raise ValueError(f"compute_plan failed: {e}")


