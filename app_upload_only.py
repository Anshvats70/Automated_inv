import io
import json
import os
from pathlib import Path
from typing import Optional, Dict

import numpy as np
import pandas as pd
import streamlit as st
from dotenv import load_dotenv
import requests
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

# RBAC: simple in-memory roles and permissions
ROLES_TO_PERMS = {
    "admin": {"USER_MANAGE", "CONFIG_MANAGE", "PO_CREATE", "PO_APPROVE", "REPORT_VIEW"},
    "buyer": {"PO_CREATE", "REPORT_VIEW"},
    "viewer": {"REPORT_VIEW"},
}

DEFAULT_USERS = {
    # email: {password, full_name, roles}
    "admin@example.com": {"password": "admin", "full_name": "Admin", "roles": ["admin"]},
    "buyer@example.com": {"password": "buyer", "full_name": "Buyer", "roles": ["buyer"]},
    "viewer@example.com": {"password": "viewer", "full_name": "Viewer", "roles": ["viewer"]},
}


def _compute_permissions(roles):
    perms = set()
    for r in roles:
        perms |= ROLES_TO_PERMS.get(r, set())
    return sorted(perms)


def _ensure_user_store():
    if "_users" not in st.session_state:
        st.session_state["_users"] = DEFAULT_USERS.copy()


def _login(email: str, password: str) -> tuple[bool, str]:
    _ensure_user_store()
    user = st.session_state["_users"].get(email)
    if not user or user.get("password") != password:
        return False, "Invalid credentials"
    st.session_state["auth_user"] = {
        "email": email,
        "full_name": user.get("full_name", ""),
        "roles": user.get("roles", []),
        "perms": _compute_permissions(user.get("roles", [])),
    }
    return True, "Logged in"


def _logout():
    st.session_state.pop("auth_user", None)


def _require_perm(perm: str) -> bool:
    user = st.session_state.get("auth_user")
    return bool(user and perm in set(user.get("perms", [])))


load_dotenv()
st.set_page_config(page_title="Store Stockout Planner (Upload-Only Demo)", layout="wide")

# Sidebar: Login/Logout and WhoAmI
with st.sidebar:
    st.subheader("Session")
    _ensure_user_store()
    if "auth_user" not in st.session_state:
        with st.form("login_form", clear_on_submit=False):
            email = st.text_input("Email", value="buyer@example.com")
            pw = st.text_input("Password", type="password", value="buyer")
            do_login = st.form_submit_button("Login")
            if do_login:
                ok, msg = _login(email.strip(), pw)
                if ok:
                    st.success("Logged in")
                else:
                    st.error(msg)
    else:
        u = st.session_state["auth_user"]
        st.caption(f"Signed in as {u['full_name']} · {u['email']}")
        st.caption(f"Roles: {', '.join(u['roles'])}")
        st.caption(f"Perms: {', '.join(u['perms'])}")
        if st.button("Logout"):
            _logout()
            st.experimental_rerun()

    # Admin: user management
    if _require_perm("USER_MANAGE"):
        st.divider()
        st.subheader("Admin · Users")
        users = st.session_state["_users"]

        # Create / Update user form
        with st.form("user_form"):
            st.caption("Create or update a user")
            sel_email = st.text_input("Email", key="user_email")
            full_name = st.text_input("Full name", key="user_full_name")
            password = st.text_input("Password", type="password", help="Leave blank to keep existing", key="user_pw")
            role_opts = list(ROLES_TO_PERMS.keys())
            roles = st.multiselect("Roles", options=role_opts, default=["viewer"])
            c1, c2 = st.columns(2)
            submit = c1.form_submit_button("Save user")
            del_btn = c2.form_submit_button("Delete user")

            if submit:
                email_key = sel_email.strip().lower()
                if not email_key:
                    st.error("Email is required")
                else:
                    user = users.get(email_key, {"password": "", "full_name": "", "roles": []})
                    if password.strip():
                        user["password"] = password
                    if full_name.strip():
                        user["full_name"] = full_name
                    user["roles"] = roles or ["viewer"]
                    users[email_key] = user
                    st.success(f"Saved user {email_key}")
            if del_btn:
                email_key = sel_email.strip().lower()
                if email_key in users:
                    if email_key == st.session_state.get("auth_user", {}).get("email"):
                        st.error("Cannot delete the current logged-in user")
                    else:
                        users.pop(email_key, None)
                        st.success(f"Deleted user {email_key}")

        # Current users table
        if users:
            df_users = pd.DataFrame([
                {"email": e, "full_name": u.get("full_name", ""), "roles": ",".join(u.get("roles", []))}
                for e, u in users.items()
            ])
            st.dataframe(df_users, use_container_width=True, height=200)

        # UI Spec Preview input
        st.divider()
        st.subheader("Admin · UI Spec Preview")
        ui_text = st.text_area("Paste UI Spec JSON", value="", height=200, help="Paste the UI spec JSON (see prompts/*.md)")
        if st.button("Preview UI Spec"):
            try:
                spec = json.loads(ui_text)
                st.session_state["_ui_spec_preview"] = spec
                st.success("Loaded UI spec. Scroll down to preview.")
            except Exception as e:
                st.error(f"Invalid JSON: {e}")

# Gate: require REPORT_VIEW to proceed further
if not _require_perm("REPORT_VIEW"):
    st.info("Access denied: You don’t have permission to view reports. Required: REPORT_VIEW.")
    st.stop()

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
    skip_sales_first = st.checkbox("Skip first row", value=True, help="Ignore the first data row during validation (useful if an extra header/blank row exists)")
with col_uploads[1]:
    up_inventory = st.file_uploader("inventory.csv", type=["csv"], key="up_inventory", accept_multiple_files=False)
    skip_inventory_first = st.checkbox("Skip first row", value=True, key="skip_inventory_first", help="Ignore the first data row in inventory.csv")
with col_uploads[2]:
    up_lead = st.file_uploader("lead_times.csv", type=["csv"], key="up_lead", accept_multiple_files=False)
    skip_lead_first = st.checkbox("Skip first row", value=True, key="skip_lead_first", help="Ignore the first data row in lead_times.csv")
with col_uploads[3]:
    up_sku = st.file_uploader("sku_master.csv", type=["csv"], key="up_sku", accept_multiple_files=False)
    skip_sku_first = st.checkbox("Skip first row", value=True, key="skip_sku_first", help="Ignore the first data row in sku_master.csv")

uploaded: Dict[str, Optional[pd.DataFrame]] = {
    "sales.csv": None,
    "inventory.csv": None,
    "lead_times.csv": None,
    "sku_master.csv": None,
}
errors: Dict[str, str] = {}
req_cols = required_columns()


def _try_load(name: str, fh, skip_first: bool = False) -> Optional[pd.DataFrame]:
    if fh is None:
        return None
    try:
        df = _read_csv_cached(name, fh.getvalue())
        if skip_first and len(df) > 0:
            df = df.iloc[1:].reset_index(drop=True)
        validate_schema(df, req_cols[name], name)
        df = coerce_types(df, name)
        validate_values(df, name)
        return df
    except Exception as e:
        errors[name] = str(e)
        return None


uploaded["sales.csv"] = _try_load("sales.csv", up_sales, skip_first=bool(skip_sales_first))
uploaded["inventory.csv"] = _try_load("inventory.csv", up_inventory, skip_first=bool(skip_inventory_first))
uploaded["lead_times.csv"] = _try_load("lead_times.csv", up_lead, skip_first=bool(skip_lead_first))
uploaded["sku_master.csv"] = _try_load("sku_master.csv", up_sku, skip_first=bool(skip_sku_first))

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
        if not _require_perm("CONFIG_MANAGE"):
            st.warning("You don’t have access to change configuration. Required: CONFIG_MANAGE")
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
            if _require_perm("CONFIG_MANAGE"):
                st.session_state["config"] = default_config()
                st.success("Reset to defaults. Close config to continue.")
            else:
                st.error("Access denied (CONFIG_MANAGE)")
        elif do_cancel:
            st.info("Canceled changes.")
        elif do_save or do_apply:
            if not _require_perm("CONFIG_MANAGE"):
                st.error("Access denied (CONFIG_MANAGE)")
            else:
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

        # Risk filter (All/HIGH/MED/SAFE)
        risk_options = ["All", "HIGH", "MED", "SAFE"]
        try:
            default_risk = str(eff_cfg.get("default_risk_filter", "All"))
            idx = risk_options.index(default_risk) if default_risk in risk_options else 0
        except Exception:
            idx = 0
        risk_filter = st.radio("Risk filter", risk_options, horizontal=True, index=idx)
        view_df = plan_df if risk_filter == "All" else plan_df[plan_df["risk"] == risk_filter]

        # KPI cards on filtered view
        try:
            high_mask = (view_df["ROQ"] > 0) & (view_df["stockout_in_days"] <= view_df["lead_time_days"])
            med_mask = (view_df["ROQ"] > 0) & ~high_mask
            safe_mask = ~(view_df["ROQ"] > 0)
            k1, k2, k3, k4 = st.columns(4)
            k1.metric("🔴 HIGH", int(high_mask.sum()))
            k2.metric("🟠 MED", int(med_mask.sum()))
            k3.metric("🟢 SAFE", int(safe_mask.sum()))
            k4.metric("📦 Units to order", int(view_df["ROQ"].sum()))
        except Exception:
            pass

        st.dataframe(view_df.head(200), use_container_width=True)

        out_path = out_dir / "replenishment_plan.csv"
        plan_df.to_csv(out_path, index=False)
        st.success(f"Saved to {out_path.resolve()}")

        st.session_state["_last_plan"] = plan_df
        st.session_state["_last_sales"] = sales_df
    except Exception as e:
        st.error(f"Failed to build plan: {e}")



# Persistent results view with filtering and download (no re-compute needed)
if "_last_plan" in st.session_state and isinstance(st.session_state["_last_plan"], pd.DataFrame):
    st.divider()
    st.subheader("Results")
    plan_df = st.session_state["_last_plan"].copy()
    eff_cfg = st.session_state.get("_config_applied") or st.session_state.get("config", default_config())

    risk_options = ["All", "HIGH", "MED", "SAFE"]
    try:
        default_risk = str(eff_cfg.get("default_risk_filter", "All"))
        idx = risk_options.index(default_risk) if default_risk in risk_options else 0
    except Exception:
        idx = 0
    risk_filter = st.radio("Risk filter", risk_options, horizontal=True, index=idx, key="risk_filter_persist")
    view_df = plan_df if risk_filter == "All" else plan_df[plan_df["risk"] == risk_filter]

    try:
        high_mask = (view_df["ROQ"] > 0) & (view_df["stockout_in_days"] <= view_df["lead_time_days"])
        med_mask = (view_df["ROQ"] > 0) & ~high_mask
        safe_mask = ~(view_df["ROQ"] > 0)
        k1, k2, k3, k4 = st.columns(4)
        k1.metric("🔴 HIGH", int(high_mask.sum()))
        k2.metric("🟠 MED", int(med_mask.sum()))
        k3.metric("🟢 SAFE", int(safe_mask.sum()))
        k4.metric("📦 Units to order", int(view_df["ROQ"].sum()))
    except Exception:
        pass

    st.dataframe(view_df.head(200), use_container_width=True)

    with st.expander("📐 Formulas used", expanded=False):
        st.markdown(
            """
            - Lead time days: \(L = \lceil\text{lead\_time\_days}\rceil\)
            - Demand over lead time: \(\mu_L = \sum_{d=1}^{L} \hat{y}_{t+d}\)
            - Variability over lead time (Normal approx): \(\sigma_L \approx \text{resid\_std} \cdot \sqrt{L}\)
            - Service level z-score (approx): 0.90→1.2816, 0.95→1.6449, 0.975→1.9599
            - Safety stock: \(SS = z \cdot \sigma_L\)
            - Reorder point: \(ROP = \mu_L + SS\)
            - Available stock: \(stock = on\_hand + in\_transit\)
            - Raw reorder qty: \(raw\_ROQ = \max(ROP - stock,\, 0)\)
            - Final ROQ (policy): apply MOQ and round up to `case_pack`
            - Stockout-in-days: first day where cumulative forecast exceeds current stock (fractional interpolation)
            """
        )

    # Downloads for filtered view
    st.download_button(
        label="Download filtered (CSV)",
        data=view_df.to_csv(index=False),
        file_name="replenishment_plan_filtered.csv",
        mime="text/csv",
        use_container_width=True,
    )

    # Draft PO export based on filtered rows
    st.subheader("Export Draft POs")
    po_src = view_df[view_df["ROQ"] > 0].copy()
    if not po_src.empty:
        if "supplier_id" not in po_src.columns:
            po_src["supplier_id"] = "NA"
        po_group = po_src.groupby(["supplier_id", "store_id", "sku_id"], as_index=False)["ROQ"].sum().rename(columns={"ROQ": "qty"})
        lead_map = view_df.drop_duplicates(subset=["store_id", "sku_id"]) [["store_id", "sku_id", "lead_time_days"]]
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

        # Create Stock Transfer to MATI via third-party API (Purchase Order endpoint)
        st.divider()
        st.subheader("Create Stock Transfer")
        if not _require_perm("PO_CREATE"):
            st.warning("You don’t have access to create purchase orders. Required: PO_CREATE")
        else:
            def _post_purchase_order(payload: dict) -> tuple[bool, str, int]:
                url = os.getenv("PO_API_URL", "").strip()
                token = os.getenv("PO_API_TOKEN", "").strip()
                warehouse = os.getenv("PO_WAREHOUSE", "").strip()
                if not url:
                    return False, "PO_API_URL is not set", 0
                headers = {
                    "Authorization": token,
                    "warehouse": warehouse,
                    "Content-Type": "application/json",
                }
                try:
                    resp = requests.post(url, headers=headers, json=payload, timeout=30)
                    ok = 200 <= resp.status_code < 300
                    return ok, resp.text, resp.status_code
                except Exception as e:
                    return False, str(e), 0

            if st.button("Create stocktransfer to MATI", use_container_width=True):
                # Create one PO per supplier_id based on the filtered export
                groups = po_export.groupby("supplier_id")
                created, failed = 0, 0
                for supplier, g in groups:
                    # Build payload per provided cURL schema
                    delivery_date = pd.to_datetime(g["requested_eta"].min(), errors="coerce")
                    if pd.isna(delivery_date):
                        delivery_str = pd.Timestamp.utcnow().strftime("%m/%d/%Y 17:55")
                    else:
                        delivery_str = pd.Timestamp(delivery_date).strftime("%m/%d/%Y 17:55")

                    payload = {
                        "warehouse": os.getenv("PO_WAREHOUSE", "BLR01"),
                        "create_supplier": True,
                        "supplier_id": str(supplier),
                        "supplier_reference": str(supplier),
                        "create_supplier_attributes": True,
                        "supplier_name": os.getenv("PO_SUPPLIER_NAME", str(supplier)),
                        "supplier_phone": int(os.getenv("PO_SUPPLIER_PHONE", "9999999999")),
                        "supplier_email": os.getenv("PO_SUPPLIER_EMAIL", "supplier@example.com"),
                        "supplier_tin": os.getenv("PO_SUPPLIER_TIN", "GST000000000"),
                        "supplier_address": os.getenv("PO_SUPPLIER_ADDRESS", "Address"),
                        "supplier_payment_terms": os.getenv("PO_SUPPLIER_PAYMENT", "Cash On Delivery"),
                        "supplier_extra_fields": {},
                        "create_sale_order": False,
                        "po_reference": f"PO-{datestr}-{supplier}",
                        "po_delivery_date": delivery_str,
                        "po_type": "Normal",
                        "extra_fields": {},
                        "items": [],
                    }

                    # Build items using g.iterrows to access by column name
                    items = []
                    for idx_row, row in g.iterrows():
                        items.append({
                            "sku": str(row["sku_id"]),
                            "supplier_code": str(supplier),
                            "order_quantity": int(row["qty"]),
                            "sgst_tax": 0, "cgst_tax": 0, "igst_tax": 0, "utgst_tax": 0, "cess_tax": 0, "apmc_tax": 0,
                            "aux_data": {"line_reference": f"{len(items)+1:03d}", "manufacturer_name": os.getenv("PO_MANUFACTURER", "")},
                            "line_extra_fields": {}
                        })
                    payload["items"] = items

                    ok, msg, code = _post_purchase_order(payload)
                    if ok:
                        created += 1
                    else:
                        failed += 1
                        st.error(f"Supplier {supplier}: API {code} -> {msg}")
                if created and not failed:
                    st.success(f"Created {created} purchase order(s) in MATI.")
                elif created:
                    st.warning(f"Partially created: {created} succeeded, {failed} failed. Check errors above.")
                else:
                    st.error("Failed to create any purchase orders.")
    else:
        st.caption("No lines with ROQ > 0 to export.")

# UI Spec live preview (below all content)
spec = st.session_state.get("_ui_spec_preview")
if spec and _require_perm("USER_MANAGE"):
    st.divider()
    st.subheader("UI Spec Preview")
    try:
        # Simple renderer: show key sections and a table of components
        page_id = spec.get("page_id", "?")
        title = spec.get("title", "Untitled")
        st.caption(f"page_id: {page_id}")
        st.markdown(f"**{title}**")
        comps = spec.get("components", [])
        if isinstance(comps, list) and comps:
            df_comps = pd.DataFrame([
                {"type": c.get("type"), "id": c.get("id"), "label": c.get("label") or c.get("title") or c.get("value")}
                for c in comps if isinstance(c, dict)
            ])
            st.dataframe(df_comps, use_container_width=True, height=240)
        else:
            st.info("No components in spec.")
        # Show raw JSON as well
        with st.expander("Raw JSON"):
            st.code(json.dumps(spec, indent=2))
    except Exception as e:
        st.error(f"Failed to render UI spec: {e}")

    # Interactive renderer (experimental)
    st.divider()
    st.subheader("Interactive Preview (Experimental)")

    def _get_last_plan_df():
        df = st.session_state.get("_last_plan")
        if isinstance(df, pd.DataFrame) and not df.empty:
            return df.copy()
        st.info("Compute a plan first to power interactive previews.")
        return None

    def _export_buttons(df: pd.DataFrame, base_name: str):
        c1, c2 = st.columns(2)
        c1.download_button(
            label="Download CSV",
            data=df.to_csv(index=False),
            file_name=f"{base_name}.csv",
            mime="text/csv",
        )
        import io as _io
        bio = _io.BytesIO()
        with pd.ExcelWriter(bio, engine="xlsxwriter") as writer:
            df.to_excel(writer, index=False, sheet_name="data")
        bio.seek(0)
        c2.download_button(
            label="Download Excel",
            data=bio.getvalue(),
            file_name=f"{base_name}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )

    page_id = spec.get("page_id", "")
    if page_id == "report_stockout":
        plan_df = _get_last_plan_df()
        if plan_df is not None:
            # Filters
            stores = sorted(plan_df.get("store_id", pd.Series(dtype=int)).unique().tolist()) if "store_id" in plan_df else []
            fcol1, fcol2, fcol3 = st.columns(3)
            facility = fcol1.selectbox("Facility (store_id)", options=["All"] + stores, index=0)
            horizon = int(fcol2.number_input("Horizon (days)", min_value=1, value=14))
            top_n = int(fcol3.number_input("Top N", min_value=5, value=20))

            if st.button("Run report"):
                df = plan_df.copy()
                if facility != "All" and "store_id" in df:
                    df = df[df["store_id"] == facility]
                # Derive rows: sku_id, days_cover (use stockout_in_days), risk_level, on_hand, incoming
                rows = pd.DataFrame({
                    "sku_id": df.get("sku_id"),
                    "days_cover": df.get("stockout_in_days", pd.Series([0]*len(df))).fillna(0.0),
                    "risk_level": df.get("risk", pd.Series(["MED"]*len(df))),
                    "on_hand": df.get("on_hand", 0),
                    "incoming": df.get("in_transit", 0),
                })
                # Order by risk then ascending cover
                risk_order = pd.Categorical(rows["risk_level"], categories=["HIGH", "MED", "SAFE"], ordered=True)
                rows = rows.assign(_risk=risk_order).sort_values(["_risk", "days_cover"], ascending=[True, True]).drop(columns=["_risk"]).head(top_n)
                st.session_state["_ui_stockout_rows"] = rows

            rows = st.session_state.get("_ui_stockout_rows")
            if isinstance(rows, pd.DataFrame) and not rows.empty:
                k1, k2 = st.columns(2)
                k1.metric("High risk", int((rows["risk_level"] == "HIGH").sum()))
                k2.metric("Medium risk", int((rows["risk_level"] == "MED").sum()))
                try:
                    st.bar_chart(rows.set_index("sku_id")["days_cover"])
                except Exception:
                    pass
                st.dataframe(rows, use_container_width=True)
                _export_buttons(rows, base_name="stockout_risk_report")
            else:
                st.caption("Run the report to see results.")
    else:
        # Generic renderer for other pages
        def _val(key, default=None):
            return spec.get(key, default)

        def _render_component(comp: dict):
            ctype = comp.get("type")
            cid = comp.get("id", "")
            label = comp.get("label") or comp.get("title") or comp.get("value") or cid
            if ctype == "Text":
                variant = comp.get("variant")
                if variant in ("h1", "h2", "h3"):
                    st.markdown(f"**{label}**")
                else:
                    st.write(label)
            elif ctype == "SectionTitle":
                st.subheader(str(label))
            elif ctype == "Divider":
                st.divider()
            elif ctype == "Input":
                itype = comp.get("inputType", "text")
                key = f"ui_{cid}"
                if itype == "password":
                    st.text_input(label, type="password", key=key)
                elif itype == "email":
                    st.text_input(label, key=key)
                else:
                    st.text_input(label, key=key)
            elif ctype == "Number":
                key = f"ui_{cid}"
                st.number_input(label, key=key, value=float(comp.get("default", 0)) if comp.get("default") is not None else 0.0)
            elif ctype == "Select":
                key = f"ui_{cid}"
                options = comp.get("options", [])
                opts = [o.get("v") if isinstance(o, dict) and "v" in o else o for o in options]
                st.selectbox(label, options=opts or ["-"], key=key)
            elif ctype == "MultiSelect":
                key = f"ui_{cid}"
                options = comp.get("options", [])
                opts = [o.get("v") if isinstance(o, dict) and "v" in o else o for o in options]
                st.multiselect(label, options=opts, key=key)
            elif ctype == "Button":
                st.button(comp.get("label", label), key=f"btn_{cid}")
            elif ctype == "ButtonGroup":
                btns = comp.get("items", [])
                cols = st.columns(len(btns) or 1)
                for i, b in enumerate(btns):
                    with cols[i]:
                        st.button(b.get("label", b.get("id", "Button")), key=f"btn_{b.get('id', i)}")
            elif ctype == "CardGrid":
                items = comp.get("items", [])
                cols_n = int(comp.get("columns", 3))
                for i in range(0, len(items), cols_n):
                    cols = st.columns(cols_n)
                    for col, item in zip(cols, items[i:i+cols_n]):
                        with col:
                            st.markdown(f"**{item.get('title','Card')}**\n\n{item.get('desc','')}")
                            st.button(item.get("cta", "Open"), key=f"card_{item.get('id', i)}")
            elif ctype == "FilterBar":
                fields = comp.get("fields", [])
                cols = st.columns(max(1, len(fields)))
                for i, fld in enumerate(fields):
                    with cols[i]:
                        _render_component(fld)
            elif ctype == "Table":
                data_expr = comp.get("data")
                df = st.session_state.get("_ui_table_data")
                if not isinstance(df, pd.DataFrame):
                    # try using last plan
                    df = st.session_state.get("_last_plan") if isinstance(st.session_state.get("_last_plan"), pd.DataFrame) else pd.DataFrame()
                st.dataframe(df.head(100), use_container_width=True)
            elif ctype == "Chart":
                st.caption(f"Chart placeholder: {label}")
            elif ctype == "Modal":
                with st.expander(comp.get("title", "Modal")):
                    for child in comp.get("content", []):
                        _render_component(child)
                    for f in comp.get("footer", []):
                        _render_component(f)

        st.caption(f"page_id: {_val('page_id','?')}")
        st.markdown(f"**{_val('title','Untitled')}**")
        for comp in spec.get("components", []):
            if isinstance(comp, dict):
                _render_component(comp)
        with st.expander("Raw JSON"):
            st.code(json.dumps(spec, indent=2))
