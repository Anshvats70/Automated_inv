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
from data_loader import load_data, load_data_from_db
from stockone_inventory_sync import StockOneInventorySync


load_dotenv()
st.set_page_config(page_title="Store Stockout Planner - Database Sync", layout="wide")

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

st.title("🌈 Store Stockout Planner — Database Sync")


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
def _load_data_from_db_cached(limit: int = 5) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Cache database loading to avoid repeated queries."""
    return load_data_from_db(
        engine=None,
        start_date=None,
        end_date=None,
        stores=None,
        skus=None,
        as_of_latest=False,  # Get all inventory records, not just latest
        limit=limit
    )


def _status_badge(ok: bool) -> str:
    return "✅" if ok else "❌"


with st.container():
    st.markdown('<div class="step-card"><div class="step-title">🗂️ Step 1: Sync Data from Database</div>'
                '<div>Click the sync button below to load the latest data from your database tables.</div></div>', unsafe_allow_html=True)
    
    # Database connection status
    try:
        from db_config import get_engine
        from sqlalchemy import text
        engine = get_engine()
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        st.success("✅ Database connection active")
        db_available = True
    except Exception as e:
        st.error(f"❌ Database connection failed: {e}")
        st.info("Please check your .env configuration and database server status.")
        db_available = False
    
    # Sync button with loading state
    col1, col2 = st.columns(2)
    
    with col1:
        if st.button("🔄 Sync Data from Database", use_container_width=True, type="primary", disabled=not db_available):
            with st.spinner("Loading data from database..."):
                try:
                    # Clear cache and load fresh data
                    _load_data_from_db_cached.clear()
                    sales_df, inventory_df, lead_times_df, sku_master_df = _load_data_from_db_cached()
                    
                    # Store in session state
                    st.session_state["sales_data"] = sales_df
                    st.session_state["inventory_data"] = inventory_df
                    st.session_state["lead_times_data"] = lead_times_df
                    st.session_state["sku_master_data"] = sku_master_df
                    
                    st.success(f"✅ Data synced successfully! Loaded {len(sales_df)} sales, {len(inventory_df)} inventory, {len(lead_times_df)} lead times, and {len(sku_master_df)} SKU records.")
                    
                    # Force refresh
                    st.rerun()
                except Exception as e:
                    st.error(f"❌ Failed to sync data from database: {e}")
                    st.info("Please check your database connection and .env configuration.")
    
    with col2:
        if st.button("📁 Load Data from CSV Files", use_container_width=True, type="secondary"):
            with st.spinner("Loading data from CSV files..."):
                try:
                    from data_loader import load_data_from_csv
                    sales_df, inventory_df, lead_times_df, sku_master_df = load_data_from_csv(
                        "./data/sales.csv",
                        "./data/inventory.csv", 
                        "./data/lead_times.csv",
                        "./data/sku_master.csv"
                    )
                    
                    # Store in session state
                    st.session_state["sales_data"] = sales_df
                    st.session_state["inventory_data"] = inventory_df
                    st.session_state["lead_times_data"] = lead_times_df
                    st.session_state["sku_master_data"] = sku_master_df
                    
                    st.success(f"✅ Data loaded from CSV! Loaded {len(sales_df)} sales, {len(inventory_df)} inventory, {len(lead_times_df)} lead times, and {len(sku_master_df)} SKU records.")
                    
                    # Force refresh
                    st.rerun()
                except Exception as e:
                    st.error(f"❌ Failed to load data from CSV files: {e}")
                    st.info("Please check that the CSV files exist in the ./data/ directory.")

st.divider()

# StockOne Inventory Sync Section
st.markdown('<div class="step-card"><div class="step-title">📦 StockOne Inventory Sync</div><div>Sync inventory data from StockOne API to inventory table</div></div>', unsafe_allow_html=True)

# User ID input for StockOne sync
col1, col2 = st.columns([1, 2])
with col1:
    stockone_user_id = st.number_input("Sorting Hub User ID", min_value=1, value=123, step=1, key="stockone_user_id")

with col2:
    st.caption("Enter the user_id of the sorting hub to sync inventory from StockOne")

# StockOne sync button
if st.button("🔄 Sync StockOne Inventory", use_container_width=True, type="secondary"):
    with st.spinner(f"Syncing StockOne inventory for user {stockone_user_id}..."):
        try:
            # Initialize StockOne sync
            stockone_sync = StockOneInventorySync()
            
            # Check if user has warehouse code
            warehouse_code = stockone_sync.get_warehouse_code(stockone_user_id)
            
            if not warehouse_code:
                st.error(f"❌ No warehouse code found for user_id: {stockone_user_id}")
                st.info("Please check the shorting_hubs table in your database")
            else:
                st.info(f"Warehouse Code: {warehouse_code}")
                
                # Perform StockOne sync
                stockone_sync.get_inventory(stockone_user_id)
                
                st.success(f"✅ StockOne inventory sync completed for user {stockone_user_id}!")
                st.info(f"Warehouse: {warehouse_code}")
                
                # Show sync info
                st.caption(f"""
                **StockOne Sync Details:**
                - User ID: {stockone_user_id}
                - Warehouse: {warehouse_code}
                - Data stored in: inventory table
                - Timestamp: {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}
                """)
                
                # Auto-refresh inventory data
                st.info("🔄 Refreshing inventory data...")
                try:
                    # Reload inventory data from database (get all records, not just latest)
                    from data_loader import load_data_from_db
                    _, inventory_df, _, _ = load_data_from_db(
                        engine=None,
                        start_date=None,
                        end_date=None,
                        stores=None,
                        skus=None,
                        as_of_latest=False  # Get all records, not just latest
                    )
                    st.session_state["inventory_data"] = inventory_df
                    st.success("✅ Inventory data refreshed!")
                    st.rerun()
                except Exception as refresh_error:
                    st.warning(f"⚠️ Could not refresh inventory data: {refresh_error}")
                    st.info("Please click 'Sync Data from Database' to reload inventory data")
                
        except Exception as e:
            st.error(f"❌ StockOne sync failed: {e}")
            with st.expander("Error Details"):
                st.code(str(e))

st.divider()

# Initialize session state for data
if "sales_data" not in st.session_state:
    st.session_state["sales_data"] = None
if "inventory_data" not in st.session_state:
    st.session_state["inventory_data"] = None
if "lead_times_data" not in st.session_state:
    st.session_state["lead_times_data"] = None
if "sku_master_data" not in st.session_state:
    st.session_state["sku_master_data"] = None

# Validate loaded data
uploaded: Dict[str, Optional[pd.DataFrame]] = {
    "sales.csv": st.session_state["sales_data"],
    "inventory.csv": st.session_state["inventory_data"],
    "lead_times.csv": st.session_state["lead_times_data"],
    "sku_master.csv": st.session_state["sku_master_data"],
}
errors: Dict[str, str] = {}
req_cols = required_columns()

# Debug information
if st.session_state["sales_data"] is not None:
    st.caption(f"Debug: Sales data loaded - {len(st.session_state['sales_data'])} rows")
else:
    st.caption("Debug: Sales data is None")


def _validate_data(df: Optional[pd.DataFrame], name: str) -> Optional[pd.DataFrame]:
    if df is None or df.empty:
        return None
    try:
        validate_schema(df, req_cols[name], name)
        df = coerce_types(df, name)
        validate_values(df, name)
        return df
    except Exception as e:
        errors[name] = str(e)
        return None


# Validate all loaded data
for name, df in uploaded.items():
    uploaded[name] = _validate_data(df, name)

st.markdown('<div class="step-card"><div class="step-title">📊 Step 2: Data Validation</div><div>Data loaded from database tables</div></div>', unsafe_allow_html=True)
st.subheader("Validation Checklist")
table_names = {
    "sales.csv": "Sales Table",
    "inventory.csv": "Inventory Table", 
    "lead_times.csv": "Lead Times Table",
    "sku_master.csv": "SKU Master Table"
}
for name in ["sales.csv", "inventory.csv", "lead_times.csv", "sku_master.csv"]:
    df = uploaded[name]
    display_name = table_names[name]
    ok = df is not None and not df.empty
    if ok:
        st.markdown(
            f"<span class='badge badge-ok'>Schema</span><span class='badge badge-ok'>Values</span> <b>{display_name}</b> · rows={len(df)}",
            unsafe_allow_html=True,
        )
    else:
        if df is not None and df.empty:
            st.markdown(
                f"<span class='badge badge-err'>Empty</span> <b>{display_name}</b>",
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                f"<span class='badge badge-err'>Not Loaded</span> <b>{display_name}</b>",
                unsafe_allow_html=True,
            )
        if name in errors:
            st.error(errors[name])

# Create 2x2 grid layout for data previews
table_names = {
    "sales.csv": "Sales Table",
    "inventory.csv": "Inventory Table", 
    "lead_times.csv": "Lead Times Table",
    "sku_master.csv": "SKU Master Table"
}

# First row: Sales and Inventory
row1_cols = st.columns(2)
with row1_cols[0]:
    df = uploaded["sales.csv"]
    if df is not None and not df.empty:
        st.caption(f"{table_names['sales.csv']} preview (showing first 5 of {len(df)} total rows)")
        st.dataframe(df.head(5), use_container_width=True, height=200)
    else:
        st.caption(f"{table_names['sales.csv']} - No data loaded")
        st.info("Click 'Sync Data from Database' to load data")

with row1_cols[1]:
    df = uploaded["inventory.csv"]
    if df is not None and not df.empty:
        st.caption(f"{table_names['inventory.csv']} preview (showing first 5 of {len(df)} total rows)")
        st.dataframe(df.head(5), use_container_width=True, height=200)
    else:
        st.caption(f"{table_names['inventory.csv']} - No data loaded")
        st.info("Click 'Sync Data from Database' to load data")

# Second row: Lead Times and SKU Master
row2_cols = st.columns(2)
with row2_cols[0]:
    df = uploaded["lead_times.csv"]
    if df is not None and not df.empty:
        st.caption(f"{table_names['lead_times.csv']} preview (showing first 5 of {len(df)} total rows)")
        st.dataframe(df.head(5), use_container_width=True, height=200)
    else:
        st.caption(f"{table_names['lead_times.csv']} - No data loaded")
        st.info("Click 'Sync Data from Database' to load data")

with row2_cols[1]:
    df = uploaded["sku_master.csv"]
    if df is not None and not df.empty:
        st.caption(f"{table_names['sku_master.csv']} preview (showing first 5 of {len(df)} total rows)")
        st.dataframe(df.head(5), use_container_width=True, height=200)
    else:
        st.caption(f"{table_names['sku_master.csv']} - No data loaded")
        st.info("Click 'Sync Data from Database' to load data")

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
all_ok = all(uploaded[k] is not None and not uploaded[k].empty for k in uploaded)
if not all_ok:
    st.caption("Sync all four data tables from database with valid schema/values to enable Compute.")

if st.button("Compute Plan", disabled=(not all_ok)):
    try:
        eff_cfg = st.session_state.get("_config_applied") or st.session_state["config"]

        # Use data from session state (either from database or CSV)
        sales_df = uploaded["sales.csv"].copy()
        inv_df = uploaded["inventory.csv"].copy()
        lt_df = uploaded["lead_times.csv"].copy()
        sku_df = uploaded["sku_master.csv"].copy()
        
        # Debug information
        st.write("**Debug Info:**")
        st.write(f"- Sales data shape: {sales_df.shape}")
        st.write(f"- Inventory data shape: {inv_df.shape}")
        st.write(f"- Lead times data shape: {lt_df.shape}")
        st.write(f"- SKU master data shape: {sku_df.shape}")
        
        # Check for empty dataframes
        if sales_df.empty or inv_df.empty or lt_df.empty or sku_df.empty:
            st.error("One or more datasets are empty!")
            st.write(f"Sales empty: {sales_df.empty}")
            st.write(f"Inventory empty: {inv_df.empty}")
            st.write(f"Lead times empty: {lt_df.empty}")
            st.write(f"SKU master empty: {sku_df.empty}")
        else:
            # Validate required columns exist
            required_sales = ['sales_date', 'store_id', 'sku_id', 'qty', 'price', 'promo_flag']
            required_inv = ['as_of_ts', 'store_id', 'sku_id', 'on_hand', 'in_transit']
            required_lt = ['supplier_id', 'sku_id', 'lead_time_days', 'lead_time_std']
            required_sku = ['sku_id', 'category', 'brand', 'case_pack', 'shelf_life_days', 'moq', 'perishable_flag']
            
            missing_sales = [col for col in required_sales if col not in sales_df.columns]
            missing_inv = [col for col in required_inv if col not in inv_df.columns]
            missing_lt = [col for col in required_lt if col not in lt_df.columns]
            missing_sku = [col for col in required_sku if col not in sku_df.columns]
            
            if missing_sales or missing_inv or missing_lt or missing_sku:
                st.error("Missing required columns!")
                if missing_sales: st.write(f"Sales missing: {missing_sales}")
                if missing_inv: st.write(f"Inventory missing: {missing_inv}")
                if missing_lt: st.write(f"Lead times missing: {missing_lt}")
                if missing_sku: st.write(f"SKU master missing: {missing_sku}")
            else:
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

                # Store plan in session state for PO creation
                st.session_state["_last_plan"] = plan_df
                st.session_state["_last_sales"] = sales_df
                st.session_state["plan_computed"] = True

                # Save plan to CSV
                out_path = out_dir / "replenishment_plan.csv"
                plan_df.to_csv(out_path, index=False)
                st.success(f"Saved to {out_path.resolve()}")
    except Exception as e:
        st.error(f"Failed to build plan: {e}")
        with st.expander("Error Details", expanded=True):
            import traceback
            st.code(str(e))
            st.write("**Full Error Traceback:**")
            st.code(traceback.format_exc())

# Display plan and PO creation section if plan exists
if st.session_state.get("plan_computed", False) and "_last_plan" in st.session_state:
    plan_df = st.session_state["_last_plan"]
    
    # KPI cards
    try:
        # Use the risk column that's already calculated in compute_plan
        high_mask = plan_df["risk"] == "HIGH"
        med_mask = plan_df["risk"] == "MED"
        safe_mask = plan_df["risk"] == "SAFE"
        k1, k2, k3, k4 = st.columns(4)
        k1.metric("🔴 HIGH", int(high_mask.sum()))
        k2.metric("🟠 MED", int(med_mask.sum()))
        k3.metric("🟢 SAFE", int(safe_mask.sum()))
        k4.metric("📦 Units to order", int(plan_df["ROQ"].sum()))
    except Exception:
        pass
    
    # Initialize selection state if not exists
    if "selected_items" not in st.session_state:
        st.session_state["selected_items"] = set()
    
    # Display plan with selection mechanism
    st.subheader("📋 Replenishment Plan - Select Items for PO Creation")
    
    # Add selection controls
    col1, col2, col3 = st.columns([1, 1, 2])
    with col1:
        if st.button("Select All HIGH Risk", use_container_width=True):
            high_risk_items = plan_df[plan_df["risk"] == "HIGH"].index.tolist()
            st.session_state["selected_items"] = set(high_risk_items)
            st.rerun()
    
    with col2:
        if st.button("Clear Selection", use_container_width=True):
            st.session_state["selected_items"] = set()
            st.rerun()
    
    with col3:
        selected_count = len(st.session_state["selected_items"])
        st.caption(f"Selected: {selected_count} items")
    
    # Create editable dataframe with checkboxes
    def create_editable_df(df):
        editable_df = df.copy()
        editable_df["Select"] = [i in st.session_state["selected_items"] for i in df.index]
        return editable_df
    
    # Display the plan with selection
    editable_plan = create_editable_df(plan_df)
    
    # Use st.data_editor for interactive selection
    edited_plan = st.data_editor(
        editable_plan,
        column_config={
            "Select": st.column_config.CheckboxColumn(
                "Select for PO",
                help="Select items to include in Purchase Order",
                default=False,
            ),
            "store_id": st.column_config.TextColumn("Store ID", width="small"),
            "sku_id": st.column_config.TextColumn("SKU ID", width="medium"),
            "risk": st.column_config.TextColumn("Risk", width="small"),
            "ROQ": st.column_config.NumberColumn("Order Qty", width="small"),
            "unit_price": st.column_config.NumberColumn("Unit Price", format="$%.2f", width="small"),
            "po_cost": st.column_config.NumberColumn("Total Cost", format="$%.2f", width="small"),
        },
        hide_index=True,
        use_container_width=True,
        height=400
    )
    
    # Update selection state based on edited dataframe
    selected_indices = edited_plan[edited_plan["Select"] == True].index.tolist()
    st.session_state["selected_items"] = set(selected_indices)
    
    # Show selection summary
    if selected_indices:
        selected_items_df = plan_df.iloc[selected_indices]
        total_cost = selected_items_df["po_cost"].sum()
        total_quantity = selected_items_df["ROQ"].sum()
        
        st.info(f"**Selection Summary:** {len(selected_indices)} items selected | Total Quantity: {total_quantity:.0f} units | Total Cost: ${total_cost:.2f}")
        
        # PO Configuration
        with st.expander("⚙️ Purchase Order Configuration", expanded=False):
            col1, col2 = st.columns(2)
            with col1:
                warehouse = st.text_input("Warehouse Code", value="up006_rbl_sul", help="StockOne warehouse code (sent in header)")
                supplier_name = st.text_input("Supplier Name", value="up090_lko_mat", help="Supplier name for the PO")
                supplier_ref = st.text_input("Supplier Reference", value="up090_lko_mat", help="Supplier reference number")
                po_reference = st.text_input("PO Reference", value="", help="Purchase Order reference number")
            with col2:
                po_delivery_date = st.date_input("PO Delivery Date", help="Expected delivery date")
                po_type = st.selectbox("PO Type", ["StockTransfer", "normal"], index=0, help="Type of Purchase Order")
                ship_to = st.text_area("Ship To Address", value="", help="Shipping address")
                auth_method = st.selectbox("Authentication Method", ["stockone", "firebase"], help="API authentication method")
        
        # Create PO button
        if st.button("📝 Create Purchase Order", type="primary", use_container_width=True):
            with st.spinner("Creating Purchase Order..."):
                try:
                    # Import PO generator
                    from stockone_po_generator import create_po_from_selection
                    
                    # Format delivery date to DD/MM/YYYY
                    formatted_delivery_date = po_delivery_date.strftime("%d/%m/%Y") if po_delivery_date else ""
                    
                    # Generate PO
                    po_result = create_po_from_selection(
                        selected_items_df=selected_items_df,
                        warehouse=warehouse,
                        supplier_name=supplier_name,
                        supplier_reference=supplier_ref,
                        po_reference=po_reference,
                        po_delivery_date=formatted_delivery_date,
                        po_type=po_type,
                        ship_to=ship_to,
                        auth_method=auth_method
                    )
                    
                    st.success(f"✅ Purchase Order created successfully!")
                    st.balloons()
                    
                    # Display PO response
                    with st.expander("📋 API Response", expanded=True):
                        st.json(po_result)
                    
                    # Store PO in session state
                    st.session_state["_last_po"] = {
                        "items": selected_items_df,
                        "total_cost": total_cost,
                        "total_quantity": total_quantity,
                        "warehouse": warehouse,
                        "supplier_name": supplier_name,
                        "supplier_reference": supplier_ref,
                        "po_reference": po_reference,
                        "po_delivery_date": formatted_delivery_date,
                        "po_type": po_type,
                        "ship_to": ship_to,
                        "auth_method": auth_method,
                        "api_response": po_result,
                        "created_at": pd.Timestamp.now()
                    }
                    
                except Exception as e:
                    st.error(f"❌ Failed to create Purchase Order: {e}")
                    st.exception(e)
                    
                    # Still store local PO for reference
                    st.session_state["_last_po"] = {
                        "items": selected_items_df,
                        "total_cost": total_cost,
                        "total_quantity": total_quantity,
                        "warehouse": warehouse,
                        "supplier_name": supplier_name,
                        "supplier_reference": supplier_ref,
                        "po_reference": po_reference,
                        "po_delivery_date": po_delivery_date.strftime("%d/%m/%Y") if po_delivery_date else "",
                        "po_type": po_type,
                        "ship_to": ship_to,
                        "auth_method": auth_method,
                        "error": str(e),
                        "created_at": pd.Timestamp.now()
                    }
        
        # View PO Details button (always available)
        if st.button("📋 View Purchase Order Details", type="secondary", use_container_width=True):
            with st.expander("📋 Purchase Order Details", expanded=True):
                st.subheader("Purchase Order Summary")
                
                col1, col2, col3 = st.columns(3)
                with col1:
                    st.metric("Items", len(selected_items_df))
                with col2:
                    st.metric("Total Quantity", f"{total_quantity:.0f}")
                with col3:
                    st.metric("Total Cost", f"${total_cost:.2f}")
                
                st.subheader("PO Information")
                info_col1, info_col2 = st.columns(2)
                with info_col1:
                    if warehouse:
                        st.info(f"🏭 **Warehouse:** {warehouse}")
                    if supplier_name:
                        st.info(f"🏢 **Supplier Name:** {supplier_name}")
                    if supplier_ref:
                        st.info(f"📋 **Supplier Reference:** {supplier_ref}")
                    if po_reference:
                        st.info(f"📄 **PO Reference:** {po_reference}")
                with info_col2:
                    if po_delivery_date:
                        st.info(f"📅 **Delivery Date:** {po_delivery_date.strftime('%d/%m/%Y')}")
                    if po_type:
                        st.info(f"📦 **PO Type:** {po_type}")
                    if ship_to:
                        st.info(f"🚚 **Ship To:** {ship_to}")
                
                st.subheader("Item Details")
                st.dataframe(
                    selected_items_df[["store_id", "sku_id", "risk", "ROQ", "unit_price", "po_cost"]],
                    use_container_width=True,
                    hide_index=True
                )
    else:
        st.warning("⚠️ Please select items to create a Purchase Order")

# Error handling for the compute plan section
if st.session_state.get("plan_computed", False) == False:
    try:
        pass  # This will be handled by the compute plan button above
    except Exception as e:
        st.error(f"Failed to build plan: {e}")
        with st.expander("Error Details", expanded=True):
            import traceback
            st.code(str(e))
            st.write("**Data Summary:**")
            st.write(f"- Sales rows: {len(sales_df) if 'sales_df' in locals() else 'N/A'}")
            st.write(f"- Inventory rows: {len(inv_df) if 'inv_df' in locals() else 'N/A'}")
            st.write(f"- Lead times rows: {len(lt_df) if 'lt_df' in locals() else 'N/A'}")
            st.write(f"- SKU master rows: {len(sku_df) if 'sku_df' in locals() else 'N/A'}")
            
            if 'sales_df' in locals() and not sales_df.empty:
                st.write("**Sales columns:**", list(sales_df.columns))
                st.write("**Sales data sample:**")
                st.dataframe(sales_df.head(3))
            if 'inv_df' in locals() and not inv_df.empty:
                st.write("**Inventory columns:**", list(inv_df.columns))
                st.write("**Inventory data sample:**")
                st.dataframe(inv_df.head(3))
            if 'lt_df' in locals() and not lt_df.empty:
                st.write("**Lead times columns:**", list(lt_df.columns))
                st.write("**Lead times data sample:**")
                st.dataframe(lt_df.head(3))
            if 'sku_df' in locals() and not sku_df.empty:
                st.write("**SKU master columns:**", list(sku_df.columns))
                st.write("**SKU master data sample:**")
                st.dataframe(sku_df.head(3))
            st.write("**Full Error Traceback:**")
            st.code(traceback.format_exc())


