import io
import json
from pathlib import Path
from typing import Optional, Dict

import numpy as np
import pandas as pd
import streamlit as st
from dotenv import load_dotenv

from data_templates import build_demo_pack
from utils_validation import (
    required_columns,
    validate_schema,
    validate_values,
    coerce_types,
    default_config,
    validate_config,
)
from pipeline_lib import compute_plan


load_dotenv()
st.set_page_config(page_title="Store Stockout Planner (Upload-Only Demo)", layout="wide")

# Theming and soft styling
st.markdown(
    """
    <style>
    :root { --primary:#6d28d9; --accent:#06b6d4; --ok:#22c55e; --warn:#f59e0b; --error:#ef4444; }
    .block-container { padding-top: 0.6rem; }
    .stButton>button {
        background: linear-gradient(90deg, var(--primary), var(--accent));
        color: #fff; border: 0; border-radius: 10px; padding: .6rem 1rem;
        box-shadow: 0 2px 8px rgba(0,0,0,.12);
    }
    .step-card {
        padding: 1rem; border-radius: 14px; background: #ffffff;
        border: 1px solid rgba(0,0,0,.06); box-shadow: 0 1px 6px rgba(0,0,0,.06);
        margin-bottom: .8rem;
    }
    .badge { display:inline-block; padding: .20rem .55rem; border-radius: 999px; font-size: .82rem; color:#fff; margin-right:.35rem; }
    .badge-ok { background: var(--ok); }
    .badge-err { background: var(--error); }
    .pill { display:inline-flex; align-items:center; gap:.4rem; padding:.25rem .6rem; border-radius:999px; background: rgba(0,0,0,.04); }
    .step-title { font-weight:700; font-size:1.1rem; margin-bottom:.35rem; }
    </style>
    """,
    unsafe_allow_html=True,
)

st.title("🌈 Store Stockout Planner — Upload-Only Demo")


out_dir = Path("./out"); out_dir.mkdir(parents=True, exist_ok=True)
config_path = out_dir / "config_last.json"
if "config" not in st.session_state:
    if config_path.exists():
        try:
            st.session_state["config"] = json.loads(config_path.read_text())
        except Exception:
            st.session_state["config"] = default_config()
    else:
        st.session_state["config"] = default_config()


@st.cache_data(show_spinner=False)
def _build_demo_pack_cached() -> bytes:
    return build_demo_pack(zip_path="demo_pack.zip").getvalue()


@st.cache_data(show_spinner=False)
def _read_csv_cached(name: str, content: bytes) -> pd.DataFrame:
    return pd.read_csv(io.BytesIO(content))


def _status_badge(ok: bool) -> str:
    return "✅" if ok else "❌"


with st.container():
    st.markdown('<div class="step-card"><div class="step-title">🧰 Step 1: Download Templates</div>'
                '<div>Download these CSVs, fill with your data, then upload all four to continue.</div></div>', unsafe_allow_html=True)
    st.download_button(
        "⬇️ Download Demo Pack (ZIP)",
        data=_build_demo_pack_cached(),
        file_name="demo_pack.zip",
        mime="application/zip",
        use_container_width=True,
        help="Contains sales.csv, inventory.csv, lead_times.csv, sku_master.csv",
    )

st.divider()

st.markdown('<div class="step-card"><div class="step-title">🗂️ Step 2: Upload All Files</div></div>', unsafe_allow_html=True)
col_uploads = st.columns(4)
with col_uploads[0]:
    up_sales = st.file_uploader("sales.csv", type=["csv"], key="up_sales", accept_multiple_files=False)
with col_uploads[1]:
    up_inventory = st.file_uploader("inventory.csv", type=["csv"], key="up_inventory", accept_multiple_files=False)
with col_uploads[2]:
    up_lead = st.file_uploader("lead_times.csv", type=["csv"], key="up_lead", accept_multiple_files=False)
with col_uploads[3]:
    up_sku = st.file_uploader("sku_master.csv", type=["csv"], key="up_sku", accept_multiple_files=False)

uploaded: Dict[str, Optional[pd.DataFrame]] = {
    "sales.csv": None,
    "inventory.csv": None,
    "lead_times.csv": None,
    "sku_master.csv": None,
}
errors: Dict[str, str] = {}
req_cols = required_columns()


def _try_load(name: str, fh) -> Optional[pd.DataFrame]:
    if fh is None:
        return None
    try:
        df = _read_csv_cached(name, fh.getvalue())
        validate_schema(df, req_cols[name], name)
        df = coerce_types(df, name)
        validate_values(df, name)
        return df
    except Exception as e:
        errors[name] = str(e)
        return None


uploaded["sales.csv"] = _try_load("sales.csv", up_sales)
uploaded["inventory.csv"] = _try_load("inventory.csv", up_inventory)
uploaded["lead_times.csv"] = _try_load("lead_times.csv", up_lead)
uploaded["sku_master.csv"] = _try_load("sku_master.csv", up_sku)

st.subheader("Validation Checklist")
for name in ["sales.csv", "inventory.csv", "lead_times.csv", "sku_master.csv"]:
    df = uploaded[name]
    ok = df is not None
    if ok:
        st.markdown(
            f"<span class='badge badge-ok'>Schema</span><span class='badge badge-ok'>Values</span> <b>{name}</b> · rows={len(df)}",
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            f"<span class='badge badge-err'>Invalid</span> <b>{name}</b>",
            unsafe_allow_html=True,
        )
        if name in errors:
            st.error(errors[name])

prev_cols = st.columns(4)
for idx, name in enumerate(["sales.csv", "inventory.csv", "lead_times.csv", "sku_master.csv"]):
    df = uploaded[name]
    with prev_cols[idx]:
        if df is not None:
            st.caption(f"{name} preview (first 5 rows)")
            st.dataframe(df.head(5), use_container_width=True, height=200)

st.divider()

st.markdown('<div class="step-card"><div class="step-title">⚙️ Step 3: Configuration</div></div>', unsafe_allow_html=True)
cfg_col, badge_col = st.columns([1, 3])
with badge_col:
    defaults = default_config()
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

with cfg_col:
    cfg_exp = st.expander("⚙️ Open configuration", expanded=False)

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
        # Row 1: compact checkboxes
        p1, p2 = st.columns(2)
        with p1:
            cfg["apply_moq"] = bool(st.checkbox("MOQ", value=bool(cfg["apply_moq"])) )
        with p2:
            cfg["apply_case_pack"] = bool(st.checkbox("Case pack", value=bool(cfg["apply_case_pack"])) )

        # Row 2: numeric inputs
        p3, p4 = st.columns(2)
        with p3:
            cfg["shelf_life_cap_days"] = int(st.number_input("Shelf-life cap (days)", min_value=0, value=int(cfg["shelf_life_cap_days"])) )
        with p4:
            cfg["budget_cap"] = float(st.number_input("Budget cap", min_value=0.0, value=float(cfg["budget_cap"])) )

        st.subheader("What-Ifs")
        w1, w2, w3 = st.columns(3)
        with w1:
            cfg["promo_uplift_pct"] = int(st.number_input("Promo %", min_value=-50, max_value=200, value=int(cfg["promo_uplift_pct"])) )
        with w2:
            cfg["promo_days"] = int(st.number_input("Promo days", min_value=0, max_value=60, value=int(cfg["promo_days"])) )
        with w3:
            cfg["price_cut_pct"] = int(st.number_input("Price cut %", min_value=-90, max_value=90, value=int(cfg["price_cut_pct"])) )

        st.subheader("Default Filters")
        cfg["default_store_filter"] = st.text_input("Default store filter", value=str(cfg["default_store_filter"]))
        cfg["default_risk_filter"] = st.selectbox("Default risk", ["All","HIGH","MED","SAFE"], index=["All","HIGH","MED","SAFE"].index(cfg["default_risk_filter"]))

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
            st.session_state["config"] = default_config()
            st.success("Reset to defaults. Close config to continue.")
        elif do_cancel:
            st.info("Canceled changes.")
        elif do_save or do_apply:
            errors_cfg = validate_config(cfg)
            if errors_cfg:
                for e in errors_cfg:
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

exp_cfg = st.session_state.get("config", default_config())
st.download_button(
    "Export JSON",
    data=json.dumps(exp_cfg, indent=2),
    file_name="config_export.json",
    mime="application/json",
    key="export_config_btn",
)


st.divider()
st.markdown('<div class="step-card"><div class="step-title">🚀 Step 4: Compute</div></div>', unsafe_allow_html=True)
all_ok = all(uploaded[k] is not None for k in uploaded)
if not all_ok:
    st.caption("Upload all four CSVs with valid schema/values to enable Compute.")

if st.button("Compute Plan", disabled=(not all_ok)):
    try:
        eff_cfg = st.session_state.get("_config_applied") or st.session_state["config"]

        sales_df = uploaded["sales.csv"].copy()
        inv_df = uploaded["inventory.csv"].copy()
        lt_df = uploaded["lead_times.csv"].copy()
        sku_df = uploaded["sku_master.csv"].copy()

        # ABC overrides (optional)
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

        st.dataframe(plan_df.head(200), width="stretch")

        out_path = out_dir / "replenishment_plan.csv"
        plan_df.to_csv(out_path, index=False)
        st.success(f"Saved to {out_path.resolve()}")

        st.session_state["_last_plan"] = plan_df
        st.session_state["_last_sales"] = sales_df
    except Exception as e:
        st.error(f"Failed to build plan: {e}")


