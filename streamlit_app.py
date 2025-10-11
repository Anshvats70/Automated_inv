import streamlit as st
import pandas as pd
import numpy as np
from pathlib import Path
import json

from pipeline import load_csvs
from pipeline_lib import compute_plan


st.set_page_config(page_title="Store Stockout Planner", layout="wide")
st.title("Store Stockout Planner (Offline MVP)")
st.caption("Local, offline demo")

# Configuration defaults and persistence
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

# Header: Configuration control and badge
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
        # Note: export button must be outside the form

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

    # Export current config (outside the form to avoid Streamlit form restriction)
    exp_cfg = st.session_state.get("config", _default_config())
    st.download_button(
        "Export JSON",
        data=json.dumps(exp_cfg, indent=2),
        file_name="config_export.json",
        mime="application/json",
        key="export_config_btn",
    )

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

    

if st.button("Run Planner"):
    try:
        sales, inventory, lead_times, sku_master = load_csvs(
            Path(sales_path), Path(inventory_path), Path(lead_times_path), Path(sku_master_path)
        )
        eff_cfg = st.session_state.get("_config_applied") or st.session_state["config"]
        # ABC overrides by Pareto if enabled
        abc_df = None
        if bool(eff_cfg.get("abc_overrides_enabled", False)):
            s = sales.copy()
            s["sales_date"] = pd.to_datetime(s.get("sales_date"), errors="coerce")
            cutoff = pd.Timestamp.today().normalize() - pd.Timedelta(days=90)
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
            sales=sales,
            inventory=inventory,
            lead_times=lead_times,
            sku_master=sku_master,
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

        # KPI cards with subtle emojis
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

        # Show ABC class counts if computed
        if abc_df is not None and not abc_df.empty:
            counts = abc_df["abc_class"].value_counts().reindex(["A","B","C"]).fillna(0).astype(int)
            st.caption(f"ABC classes: A={counts.get('A',0)}  B={counts.get('B',0)}  C={counts.get('C',0)}")

        st.dataframe(plan_df.head(200), use_container_width=True)

        out_dir = Path("./out")
        out_dir.mkdir(parents=True, exist_ok=True)
        out_path = out_dir / "replenishment_plan.csv"
        plan_df.to_csv(out_path, index=False)
        st.write(f"Saved to {out_path.resolve()}")

        # Persist for detail drawer
        st.session_state["_last_plan"] = plan_df
        st.session_state["_last_sales"] = sales

        # Draft PO export grouped by supplier
        st.subheader("Export Draft POs")
        po_src = plan_df[plan_df["ROQ"] > 0].copy()
        if not po_src.empty:
            # Ensure supplier_id exists
            if "supplier_id" not in po_src.columns:
                po_src["supplier_id"] = "NA"
            po_group = po_src.groupby(["supplier_id", "store_id", "sku_id"], as_index=False)["ROQ"].sum().rename(columns={"ROQ": "qty"})
            # Map lead_time_days for requested ETA (per store, sku)
            lead_map = plan_df.drop_duplicates(subset=["store_id", "sku_id"]) [["store_id", "sku_id", "lead_time_days"]]
            po_group = po_group.merge(lead_map, on=["store_id", "sku_id"], how="left")
            today = pd.Timestamp.today().normalize()
            supplier_delay = 0  # no UI control here; adjust if added
            po_group["requested_eta"] = (today + pd.to_timedelta((po_group["lead_time_days"].fillna(7).astype(float) + supplier_delay).round().astype(int), unit="D")).dt.date.astype(str)
            po_export = po_group[["supplier_id", "store_id", "sku_id", "qty", "requested_eta"]]

            datestr = pd.Timestamp.today().strftime("%Y%m%d")
            st.download_button(
                label="Export draft POs (CSV)",
                data=po_export.to_csv(index=False),
                file_name=f"draft_pos_{datestr}.csv",
                mime="text/csv",
            )

            # Supplier summary: num_lines, total_units, est_cost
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

                # Bullet metrics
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
