import os
import json
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd
import streamlit as st
from dotenv import load_dotenv

from pipeline_lib import compute_plan
from db_config import get_engine
from db_queries import load_sales, load_inventory, load_lead_times, load_sku_master


load_dotenv()


st.set_page_config(page_title="Store Stockout Planner", layout="wide")
st.title("Store Stockout Planner")


def _default_config() -> dict:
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


def _validate_config(cfg: dict) -> list:
    errs = []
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


out_dir = Path("./out"); out_dir.mkdir(parents=True, exist_ok=True)
config_path = out_dir / "config_last.json"
if "config" not in st.session_state:
    if config_path.exists():
        try:
            st.session_state["config"] = json.loads(config_path.read_text())
        except Exception:
            st.session_state["config"] = _default_config()
    else:
        st.session_state["config"] = _default_config()


# Sidebar: Data source toggle and MySQL filters
with st.sidebar:
    st.subheader("Data Source")
    data_source = st.radio("Select source", ["CSV", "MySQL"], horizontal=True)

    # CSV uploaders (preferred if provided)
    st.markdown("Uploaded CSVs are preferred if both CSV and DB are provided.")
    up_sales = st.file_uploader("Upload sales.csv", type=["csv"], key="up_sales")
    up_inventory = st.file_uploader("Upload inventory.csv", type=["csv"], key="up_inventory")
    up_lead = st.file_uploader("Upload lead_times.csv", type=["csv"], key="up_lead")
    up_sku = st.file_uploader("Upload sku_master.csv", type=["csv"], key="up_sku")

    if data_source == "MySQL":
        st.divider()
        st.caption("MySQL filters (applied at query where possible)")
        # Default date range: last 90 days
        today = pd.Timestamp.utcnow().normalize()
        start_default = (today - pd.Timedelta(days=90)).date()
        end_default = today.date()
        date_rng = st.date_input("Date range", (start_default, end_default))
        start_date: Optional[str] = None
        end_date: Optional[str] = None
        if isinstance(date_rng, (list, tuple)) and len(date_rng) == 2:
            start_date = str(date_rng[0])
            end_date = str(date_rng[1])
        else:
            start_date = str(start_default)
            end_date = str(end_default)

        # Optional: fetch distinct values for convenience
        stores_options = []
        skus_options = []
        try:
            eng = get_engine()
            stores_df = pd.read_sql_query(
                "SELECT DISTINCT store_id FROM fact_sales LIMIT 10000", eng
            )
            stores_options = sorted(stores_df["store_id"].astype(int).tolist())
            skus_df = pd.read_sql_query(
                "SELECT DISTINCT sku_id FROM dim_sku LIMIT 10000", eng
            )
            skus_options = sorted(pd.to_numeric(skus_df["sku_id"], errors="coerce").dropna().astype(int).tolist())
        except Exception:
            pass

        sel_stores = st.multiselect("Stores", options=stores_options)
        sel_skus = st.multiselect("SKUs", options=skus_options)
    else:
        start_date = None
        end_date = None
        sel_stores = []
        sel_skus = []


# Header: Configuration and badges
cfg_col, badge_col = st.columns([1, 3])
with cfg_col:
    cfg_exp = st.expander("⚙️ Configuration", expanded=False)
with badge_col:
    defaults = _default_config()
    cur = st.session_state["config"]
    deltas = []
    if cur.get("service_level_global") != defaults["service_level_global"]:
        deltas.append(f"SL {int(cur['service_level_global']*100)}%")
    if int(cur.get("supplier_delay_days", 0)) > 0:
        deltas.append(f"+{int(cur['supplier_delay_days'])}d delay")
    if float(cur.get("budget_cap", 0)) > 0:
        deltas.append(f"Budget {cur['budget_cap']}")
    if int(cur.get("promo_uplift_pct", 0)) != 0:
        deltas.append(f"Promo {int(cur['promo_uplift_pct'])}%/{int(cur.get('promo_days',7))}d")

    # DB status badge (hide password)
    if data_source == "MySQL":
        host = os.getenv("DB_HOST", "?")
        dbn = os.getenv("DB_NAME", "?")
        deltas.append(f"DB {host} · {dbn}")

    st.caption(" · ".join(deltas) if deltas else "Defaults active")

with cfg_exp:
    with st.form(key="config_form"):
        cfg = dict(st.session_state["config"])  # start from current
        st.subheader("Service Levels")
        cfg["service_level_global"] = st.selectbox("Global service level", [0.90, 0.95, 0.975], index=[0.90,0.95,0.975].index(cfg["service_level_global"]))
        cfg["abc_overrides_enabled"] = st.checkbox("Use ABC overrides", value=bool(cfg.get("abc_overrides_enabled", False)))
        colA, colB, colC = st.columns(3)
        with colA:
            cfg["service_level_abc"]["A"] = float(st.number_input("A", min_value=0.80, max_value=0.999, value=float(cfg["service_level_abc"].get("A",0.975)), step=0.005))
        with colB:
            cfg["service_level_abc"]["B"] = float(st.number_input("B", min_value=0.80, max_value=0.999, value=float(cfg["service_level_abc"].get("B",0.95)), step=0.005))
        with colC:
            cfg["service_level_abc"]["C"] = float(st.number_input("C", min_value=0.80, max_value=0.999, value=float(cfg["service_level_abc"].get("C",0.90)), step=0.005))

        st.subheader("Lead Time")
        lt1, lt2, lt3 = st.columns(3)
        with lt1:
            cfg["lead_time_days_default"] = int(st.number_input("Lead time (days)", min_value=1, max_value=60, value=int(cfg["lead_time_days_default"]), step=1))
        with lt2:
            cfg["lead_time_std_days"] = float(st.number_input("Lead time std (days)", min_value=0.0, max_value=10.0, value=float(cfg["lead_time_std_days"]), step=0.5))
        with lt3:
            cfg["supplier_delay_days"] = int(st.slider("Supplier delay (days)", min_value=0, max_value=14, value=int(cfg["supplier_delay_days"])) )

        st.subheader("Forecast")
        f1, f2 = st.columns(2)
        with f1:
            cfg["forecast_horizon_days"] = int(st.number_input("Horizon (days)", min_value=7, max_value=60, value=int(cfg["forecast_horizon_days"])) )
        with f2:
            cfg["ses_alpha"] = float(st.number_input("SES alpha", min_value=0.05, max_value=0.5, value=float(cfg["ses_alpha"]), step=0.05))

        st.subheader("Ordering Policy")
        p1, p2, p3, p4 = st.columns(4)
        with p1:
            cfg["apply_moq"] = bool(st.checkbox("Enforce MOQ", value=bool(cfg["apply_moq"])) )
        with p2:
            cfg["apply_case_pack"] = bool(st.checkbox("Case pack rounding", value=bool(cfg["apply_case_pack"])) )
        with p3:
            cfg["shelf_life_cap_days"] = int(st.number_input("Shelf-life cap (days)", min_value=0, value=int(cfg["shelf_life_cap_days"])) )
        with p4:
            cfg["budget_cap"] = float(st.number_input("Budget cap", min_value=0.0, value=float(cfg["budget_cap"])) )

        st.subheader("What-Ifs")
        w1, w2, w3 = st.columns(3)
        with w1:
            cfg["promo_uplift_pct"] = int(st.number_input("Promo uplift %", min_value=-50, max_value=200, value=int(cfg["promo_uplift_pct"])) )
        with w2:
            cfg["promo_days"] = int(st.number_input("Promo days", min_value=0, max_value=60, value=int(cfg["promo_days"])) )
        with w3:
            cfg["price_cut_pct"] = int(st.number_input("Price cut %", min_value=-90, max_value=90, value=int(cfg["price_cut_pct"])) )

        st.subheader("Default Filters")
        cfg["default_store_filter"] = st.text_input("Default store filter", value=str(cfg["default_store_filter"]))
        cfg["default_risk_filter"] = st.selectbox("Default risk", ["All","HIGH","MED","SAFE"], index=["All","HIGH","MED","SAFE"].index(cfg["default_risk_filter"]))

        # Import/Export
        imp = st.file_uploader("Import JSON config", type=["json"]) 
        if imp is not None:
            try:
                imported = json.loads(imp.getvalue())
                for k,v in imported.items():
                    if k in cfg:
                        cfg[k] = v
                st.info("Imported config applied to form (not saved yet)")
            except Exception as e:
                st.error(f"Failed to import config: {e}")

        c1, c2, c3, c4 = st.columns(4)
        do_save = c1.form_submit_button("Save")
        do_apply = c2.form_submit_button("Apply")
        do_reset = c3.form_submit_button("Reset to defaults")
        do_cancel = c4.form_submit_button("Cancel")

        if do_reset:
            st.session_state["config"] = _default_config()
            st.success("Reset to defaults. Close config to continue.")
        elif do_cancel:
            st.info("Canceled changes.")
        elif do_save or do_apply:
            errors = _validate_config(cfg)
            if errors:
                for e in errors:
                    st.error(e)
            else:
                if do_save:
                    st.session_state["config"] = cfg
                    try:
                        config_path.write_text(json.dumps(cfg, indent=2))
                    except Exception:
                        pass
                    st.success("Configuration saved.")
                else:
                    st.session_state["_config_applied"] = cfg
                    st.success("Configuration applied for this run.")

    # Export current config (outside the form)
    exp_cfg = st.session_state.get("config", _default_config())
    st.download_button(
        "Export JSON",
        data=json.dumps(exp_cfg, indent=2),
        file_name="config_export.json",
        mime="application/json",
        key="export_config_btn",
    )


# CSV path fallback inputs
data_dir = Path("./data")
sales_path = st.text_input(
    "Path to sales.csv",
    value=str(data_dir / "sales.csv"),
    help="Columns: sales_date, store_id, sku_id, qty, price, promo_flag",
)
inventory_path = st.text_input(
    "Path to inventory.csv",
    value=str(data_dir / "inventory.csv"),
    help="Columns: as_of_ts, store_id, sku_id, on_hand, in_transit",
)
lead_times_path = st.text_input(
    "Path to lead_times.csv",
    value=str(data_dir / "lead_times.csv"),
    help="Columns: supplier_id, sku_id, lead_time_days, lead_time_std",
)
sku_master_path = st.text_input(
    "Path to sku_master.csv",
    value=str(data_dir / "sku_master.csv"),
    help="Columns: sku_id, category, brand, case_pack, shelf_life_days, moq, perishable_flag",
)


def _read_uploaded_csv(f) -> Optional[pd.DataFrame]:
    if f is None:
        return None
    try:
        return pd.read_csv(f)
    except Exception as e:
        st.error(f"Failed to read uploaded CSV: {e}")
        return None


if st.button("Compute"):
    try:
        # Prefer uploaded CSVs if provided
        sales_df = _read_uploaded_csv(up_sales)
        inv_df = _read_uploaded_csv(up_inventory)
        lt_df = _read_uploaded_csv(up_lead)
        sku_df = _read_uploaded_csv(up_sku)

        if all(df is not None for df in (sales_df, inv_df, lt_df, sku_df)):
            pass  # already loaded
        elif data_source == "CSV":
            # Fallback to paths
            sales_df = pd.read_csv(Path(sales_path))
            inv_df = pd.read_csv(Path(inventory_path))
            lt_df = pd.read_csv(Path(lead_times_path))
            sku_df = pd.read_csv(Path(sku_master_path))
        else:
            # MySQL fetch
            eng = get_engine()
            sales_df = load_sales(eng, start_date=start_date, end_date=end_date, stores=sel_stores or None, skus=sel_skus or None)
            inv_df = load_inventory(eng, as_of_latest=True)
            lt_df = load_lead_times(eng)
            sku_df = load_sku_master(eng)

            # If store/SKU filters provided and IN expansion unsupported, filter in pandas as a fallback
            if sel_stores:
                sales_df = sales_df[sales_df["store_id"].isin(sel_stores)]
                inv_df = inv_df[inv_df["store_id"].isin(sel_stores)]
            if sel_skus:
                sales_df = sales_df[sales_df["sku_id"].isin(sel_skus)]
                inv_df = inv_df[inv_df["sku_id"].isin(sel_skus)]
                lt_df = lt_df[lt_df["sku_id"].isin(sel_skus)]
                sku_df = sku_df[sku_df["sku_id"].isin(sel_skus)]

        # Normalize types similar to existing app
        if "sales_date" in sales_df:
            sales_df["sales_date"] = pd.to_datetime(sales_df.get("sales_date"), errors="coerce")
        if "as_of_ts" in inv_df:
            inv_df["as_of_ts"] = pd.to_datetime(inv_df.get("as_of_ts"), errors="coerce")
        if "qty" in sales_df:
            sales_df["qty"] = pd.to_numeric(sales_df.get("qty"), errors="coerce").fillna(0).astype(float)
        for c in ("on_hand", "in_transit"):
            if c in inv_df:
                inv_df[c] = pd.to_numeric(inv_df.get(c), errors="coerce").fillna(0).astype(float)

        eff_cfg = st.session_state.get("_config_applied") or st.session_state["config"]

        abc_df = None
        if bool(eff_cfg.get("abc_overrides_enabled", False)):
            s = sales_df.copy()
            s["sales_date"] = pd.to_datetime(s.get("sales_date"), errors="coerce")
            cutoff = pd.Timestamp.utcnow().normalize() - pd.Timedelta(days=90)
            s = s[s["sales_date"] >= cutoff]
            s["qty"] = pd.to_numeric(s.get("qty", 0), errors="coerce").fillna(0.0)
            s["price"] = pd.to_numeric(s.get("price", 1), errors="coerce").fillna(1.0)
            val = s.groupby("sku_id", as_index=False).apply(lambda g: float((g["qty"] * g["price"]).sum()))
            val = val.rename(columns={0: "value"}).sort_values("value", ascending=False).reset_index(drop=True)
            total = float(val["value"].sum()) or 1.0
            cum = val["value"].cumsum() / total
            cls = np.where(cum <= 0.70, "A", np.where(cum <= 0.90, "B", "C"))
            abc_df = pd.DataFrame({"sku_id": val["sku_id"], "abc_class": cls})

        plan_df = compute_plan(
            sales=sales_df,
            inventory=inv_df,
            lead_times=lt_df,
            sku_master=sku_df,
            horizon=int(eff_cfg.get("forecast_horizon_days", 14)),
            alpha=float(eff_cfg.get("ses_alpha", 0.2)),
            service_level_global=float(eff_cfg.get("service_level_global", 0.95)),
            abc_overrides=abc_df,
            lead_time_std=float(eff_cfg.get("lead_time_std_days", 1.0)),
            supplier_delay_days=int(eff_cfg.get("supplier_delay_days", 0)),
            apply_moq=bool(eff_cfg.get("apply_moq", True)),
            apply_case_pack=bool(eff_cfg.get("apply_case_pack", True)),
            budget_cap=float(eff_cfg.get("budget_cap", 0.0)),
            promo_uplift_pct=float(eff_cfg.get("promo_uplift_pct", 0)/100.0),
            promo_days=int(eff_cfg.get("promo_days", 7)),
            price_cut_pct=float(eff_cfg.get("price_cut_pct", 0)/100.0),
            shelf_life_cap_days=int(eff_cfg.get("shelf_life_cap_days", 0)) if int(eff_cfg.get("shelf_life_cap_days", 0))>0 else None,
        )

        st.success(f"Plan built. Rows: {len(plan_df)} | ROQ>0: {(plan_df['ROQ']>0).sum()}")

        # KPI cards
        try:
            high_mask = (plan_df["ROQ"] > 0) & (plan_df["stockout_in_days"] <= plan_df["lead_time_days"])
            med_mask = (plan_df["ROQ"] > 0) & ~high_mask
            safe_mask = ~(plan_df["ROQ"] > 0)
            k1, k2, k3, k4 = st.columns(4)
            k1.metric("🔴 HIGH", int(high_mask.sum()))
            k2.metric("🟠 MED", int(med_mask.sum()))
            k3.metric("🟢 SAFE", int(safe_mask.sum()))
            k4.metric("📦 Units to order", int(plan_df["ROQ"].sum()))
        except Exception:
            pass

        # ABC class counts
        if abc_df is not None and not abc_df.empty:
            counts = abc_df["abc_class"].value_counts().reindex(["A","B","C"]).fillna(0).astype(int)
            st.caption(f"ABC classes: A={counts.get('A',0)}  B={counts.get('B',0)}  C={counts.get('C',0)}")

        st.dataframe(plan_df.head(200), use_container_width=True)

        out_dir = Path("./out"); out_dir.mkdir(parents=True, exist_ok=True)
        out_path = out_dir / "replenishment_plan.csv"
        plan_df.to_csv(out_path, index=False)
        st.write(f"Saved to {out_path.resolve()}")

        st.session_state["_last_plan"] = plan_df
        st.session_state["_last_sales"] = sales_df

        # Draft PO export grouped by supplier
        st.subheader("Export Draft POs")
        po_src = plan_df[plan_df["ROQ"] > 0].copy()
        if not po_src.empty:
            if "supplier_id" not in po_src.columns:
                po_src["supplier_id"] = "NA"
            po_group = po_src.groupby(["supplier_id", "store_id", "sku_id"], as_index=False)["ROQ"].sum().rename(columns={"ROQ": "qty"})
            lead_map = plan_df.drop_duplicates(subset=["store_id", "sku_id"]) [["store_id", "sku_id", "lead_time_days"]]
            po_group = po_group.merge(lead_map, on=["store_id", "sku_id"], how="left")
            today = pd.Timestamp.utcnow().normalize()
            supplier_delay = 0
            po_group["requested_eta"] = (today + pd.to_timedelta((po_group["lead_time_days"].fillna(7).astype(float) + supplier_delay).round().astype(int), unit="D")).dt.date.astype(str)
            po_export = po_group[["supplier_id", "store_id", "sku_id", "qty", "requested_eta"]]

            datestr = pd.Timestamp.utcnow().strftime("%Y%m%d")
            st.download_button(
                label="Export draft POs (CSV)",
                data=po_export.to_csv(index=False),
                file_name=f"draft_pos_{datestr}.csv",
                mime="text/csv",
            )

            summary = po_export.groupby("supplier_id", as_index=False).agg(
                num_lines=("sku_id", "count"), total_units=("qty", "sum")
            )
            if "est_cost" in po_src.columns:
                cost_sum = po_src.groupby("supplier_id", as_index=False)["est_cost"].sum().rename(columns={"est_cost": "est_cost"})
                summary = summary.merge(cost_sum, on="supplier_id", how="left")
            st.dataframe(summary, use_container_width=True)
        else:
            st.caption("No lines with ROQ > 0 to export.")
    except Exception as e:
        st.error(f"Failed to build plan: {e}")


# SKU Detail Drawer
if "_last_plan" in st.session_state and isinstance(st.session_state["_last_plan"], pd.DataFrame):
    plan_df = st.session_state["_last_plan"]
    sales_df = st.session_state.get("_last_sales", pd.DataFrame())
    with st.expander("SKU Detail"):
        if plan_df.empty:
            st.info("No plan data available. Compute a plan first.")
        else:
            stores = sorted(plan_df["store_id"].unique().tolist())
            skus = sorted(plan_df["sku_id"].unique().tolist())
            sel_store = st.selectbox("Store", options=stores)
            sel_sku = st.selectbox("SKU", options=skus)

            row = plan_df[(plan_df["store_id"] == sel_store) & (plan_df["sku_id"] == sel_sku)]
            if row.empty:
                st.warning("Selected Store/SKU not found in plan.")
            else:
                r = row.iloc[0]

                # Last 28 days sales and flat forecast line
                try:
                    import matplotlib.pyplot as plt
                    s = sales_df[(sales_df["store_id"] == sel_store) & (sales_df["sku_id"] == sel_sku)].copy()
                    s["sales_date"] = pd.to_datetime(s.get("sales_date"), errors="coerce")
                    last28 = s.sort_values("sales_date").tail(28)
                    x = last28["sales_date"].dt.date.astype(str).tolist()
                    y = last28.get("qty", pd.Series([0]*len(last28))).astype(float).tolist()
                    lvl = float(max(0.0, np.mean(y))) if len(y) > 0 else 0.0
                    fig, ax = plt.subplots(figsize=(6, 3))
                    ax.plot(x, y, marker="o", label="Sales (last 28d)")
                    if len(x) > 0:
                        ax.plot([x[0], x[-1]], [lvl, lvl], linestyle="--", label="Forecast level")
                    ax.set_xticklabels(x, rotation=45, ha="right")
                    ax.set_ylabel("Units")
                    ax.legend()
                    st.pyplot(fig, clear_figure=True)
                except Exception:
                    pass

                st.markdown(
                    f"- On hand: {int(r['on_hand'])}\n"
                    f"- In transit: {int(r['in_transit'])}\n"
                    f"- Lead time (days): {r['lead_time_days']:.1f}\n"
                    f"- μL: {r['mu_L']:.2f}\n"
                    f"- σL: {r['sigma_L']:.2f}\n"
                    f"- SS: {r['safety_stock']:.2f}\n"
                    f"- ROP: {r['ROP']:.2f}\n"
                    f"- ROQ: {int(r['ROQ'])}\n"
                    f"- Risk reason: {'Stockout <= lead time' if (r['ROQ']>0 and r['stockout_in_days']<=r['lead_time_days']) else ('Reorder recommended' if r['ROQ']>0 else 'Sufficient stock')}"
                )


