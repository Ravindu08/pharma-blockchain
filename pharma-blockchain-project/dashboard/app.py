"""PharmaChain AI — Role-Based Multi-Hop Pharmaceutical Traceability System.

Supports:
- NMRA (Regulator): Drug registration, organization management, fraud audit.
- PRODUCER (Manufacturer / Importer): Batch creation & initial dispatch.
- DISTRIBUTOR (SPC, MSD, Main & Sub-Distributors): Receive & forward stock with Multi-Hop Balance Gate.
- PHARMACIST (Hospital / Osusala / Retail): Verify stock, view full provenance chain, confirm receipt.
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path
from typing import Any

import pandas as pd
import requests
import streamlit as st

BASE_DIR = Path(__file__).resolve().parents[1]
PIPELINE_DIR = BASE_DIR / "integration" / "pipeline"
DASHBOARD_DIR = Path(__file__).resolve().parent
for path_entry in (str(PIPELINE_DIR), str(DASHBOARD_DIR)):
    if path_entry not in sys.path:
        sys.path.insert(0, path_entry)

import auth  # noqa: E402
import ledger_store  # noqa: E402
from process_transaction import API_BASE_URL, PipelineResult, process_transaction  # noqa: E402


st.set_page_config(
    page_title="PharmaChain AI | Multi-Hop Traceability & Fraud Detection",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

CUSTOM_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@300;400;500;600;700;800&family=JetBrains+Mono:wght@400;500;600&display=swap');

html, body, [class*="css"] {
    font-family: 'Plus Jakarta Sans', sans-serif;
}
code, pre, .mono-font {
    font-family: 'JetBrains Mono', monospace !important;
}
.stApp {
    background: radial-gradient(circle at 10% 20%, rgba(14, 23, 42, 0.96) 0%, rgba(3, 7, 18, 0.99) 90%);
    color: #F8FAFC;
}
.research-header {
    background: linear-gradient(135deg, rgba(30, 41, 59, 0.75) 0%, rgba(15, 23, 42, 0.85) 100%);
    border: 1px solid rgba(148, 163, 184, 0.18);
    border-radius: 16px;
    padding: 1.4rem 1.8rem;
    margin-bottom: 1.25rem;
    backdrop-filter: blur(12px);
    box-shadow: 0 8px 32px 0 rgba(0, 0, 0, 0.37);
}
.badge-research {
    display: inline-block;
    padding: 0.22rem 0.7rem;
    font-size: 0.72rem;
    font-weight: 700;
    letter-spacing: 0.05em;
    text-transform: uppercase;
    border-radius: 9999px;
    background: linear-gradient(135deg, #0ea5e9 0%, #3b82f6 100%);
    color: white;
    margin-right: 0.4rem;
}
.badge-role {
    display: inline-block;
    padding: 0.22rem 0.7rem;
    font-size: 0.72rem;
    font-weight: 700;
    border-radius: 9999px;
    background: rgba(16, 185, 129, 0.18);
    color: #34D399;
    border: 1px solid rgba(16, 185, 129, 0.35);
}
.stat-card {
    background: rgba(30, 41, 59, 0.55);
    border: 1px solid rgba(148, 163, 184, 0.14);
    border-radius: 12px;
    padding: 1.1rem;
    backdrop-filter: blur(8px);
}
.decision-card-genuine {
    background: linear-gradient(135deg, rgba(5, 150, 105, 0.2) 0%, rgba(16, 185, 129, 0.1) 100%);
    border: 2px solid #10B981;
    border-radius: 14px;
    padding: 1.3rem;
}
.decision-card-flagged {
    background: linear-gradient(135deg, rgba(225, 29, 72, 0.2) 0%, rgba(244, 63, 94, 0.1) 100%);
    border: 2px solid #F43F5E;
    border-radius: 14px;
    padding: 1.3rem;
}
.reason-pill {
    background: rgba(244, 63, 94, 0.15);
    border-left: 4px solid #F43F5E;
    padding: 0.6rem 1rem;
    border-radius: 4px;
    margin-bottom: 0.5rem;
    font-size: 0.9rem;
    color: #FECDD3;
}
.success-pill {
    background: rgba(16, 185, 129, 0.15);
    border-left: 4px solid #10B981;
    padding: 0.6rem 1rem;
    border-radius: 4px;
    margin-bottom: 0.5rem;
    font-size: 0.9rem;
    color: #A7F3D0;
}
.hop-card {
    background: rgba(30, 41, 59, 0.65);
    border: 1px solid rgba(56, 189, 248, 0.25);
    border-radius: 10px;
    padding: 0.85rem 1rem;
    margin-bottom: 0.5rem;
}
</style>
"""
st.markdown(CUSTOM_CSS, unsafe_allow_html=True)

ledger_store.initialize_store()


def render_header(user: dict[str, Any] | None = None) -> None:
    role_badge = (
        f'<span class="badge-role">● {user["role"]} | {user["org_name"]}</span>'
        if user
        else '<span class="badge-role">● Authentication Required</span>'
    )
    st.markdown(
        f"""
        <div class="research-header">
            <div style="display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap;">
                <div>
                    <span class="badge-research">PharmaChain AI v2.0</span>
                    {role_badge}
                    <h1 style="margin: 0.4rem 0 0.2rem 0; font-size: 1.85rem; font-weight: 800; color: #F8FAFC;">
                        AI-Enhanced Blockchain Pharmaceutical Traceability System
                    </h1>
                    <p style="margin: 0; color: #94A3B8; font-size: 0.92rem;">
                        Multi-Hop Supply Chain (NMRA ➔ Producer ➔ SPC / MSD / Distributors ➔ Pharmacy) with Pre-Commit AI Gate
                    </p>
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_verification_result(result: PipelineResult, payload: dict[str, Any]) -> None:
    """Shared renderer for Pre-Commit AI Gate verdict, XAI matrix, and Ledger PutState."""
    is_genuine = result.decision == "Genuine"
    card_class = "decision-card-genuine" if is_genuine else "decision-card-flagged"
    badge_color = "#10B981" if is_genuine else "#F43F5E"
    status_label = "VERIFIED GENUINE" if is_genuine else "FRAUD / ANOMALY FLAGGED"

    st.markdown(
        f"""
        <div class="{card_class}">
            <div style="display: flex; justify-content: space-between; align-items: center;">
                <div>
                    <span style="font-size: 0.78rem; font-weight: 700; color: {badge_color}; text-transform: uppercase;">
                        PRE-COMMIT CONSENSUS VERDICT
                    </span>
                    <h2 style="margin: 0.15rem 0; font-size: 1.85rem; font-weight: 800; color: white;">
                        {result.decision}
                    </h2>
                </div>
                <div>
                    <span style="font-size: 0.82rem; padding: 0.35rem 0.8rem; border-radius: 9999px; background: {badge_color}; color: white; font-weight: 700;">
                        {status_label}
                    </span>
                </div>
            </div>
            <div style="margin-top: 0.8rem; border-top: 1px solid rgba(255,255,255,0.1); padding-top: 0.7rem; font-size: 0.88rem; color: #E2E8F0;">
                <b>Ledger Action:</b> {'Committed to immutable ledger.' if result.transaction_written else 'BLOCKED: Rejected before ledger commit (Audit logged).'}
                {f' | <b>TX ID:</b> <code>{result.transaction_id}</code>' if result.transaction_id else ''}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown("<br>", unsafe_allow_html=True)
    tab_verdict, tab_models, tab_ledger = st.tabs(["🔍 Verification & XAI", "🤖 AI Model Diagnostics", "⛓️ Ledger Payload"])

    with tab_verdict:
        if result.reasons:
            for reason in result.reasons:
                st.markdown(f'<div class="reason-pill">⚠️ <b>Root Cause:</b> {reason}</div>', unsafe_allow_html=True)
        else:
            st.markdown(
                '<div class="success-pill">✓ <b>Approved:</b> Paperwork, NMRA Registry, Multi-Hop Balance, Chronology, and Movement Pattern all passed.</div>',
                unsafe_allow_html=True,
            )

        reg_format_ok = bool(payload["regNo"].upper().startswith("M") and payload["regNo"][1:].isdigit())
        qty_ratio_ok = bool(payload.get("produced_quantity", 0) >= payload["quantity"]) if payload.get("produced_quantity", 0) > 0 else True
        prod_dt = payload.get("production_date", "")
        ship_dt = payload.get("date", "")
        timing_ok = bool(ship_dt >= prod_dt) if (prod_dt and ship_dt) else True

        feature_data = [
            {
                "Feature": "NMRA Reg. Number Format",
                "Observed": payload["regNo"],
                "Baseline": "^M[0-9]+",
                "Status": "PASS ✅" if reg_format_ok else "ANOMALY ❌",
            },
            {
                "Feature": "Regulatory Validation",
                "Observed": payload["validation"],
                "Baseline": "FULL",
                "Status": "PASS ✅" if payload["validation"].upper() == "FULL" else "FLAGGED ⚠️",
            },
            {
                "Feature": "Shipment vs Produced Qty",
                "Observed": f"{payload['quantity']:,.0f}",
                "Baseline": f"≤ {payload.get('produced_quantity', 0):,.0f}" if payload.get("produced_quantity", 0) > 0 else "Batch Balance",
                "Status": "PASS ✅" if qty_ratio_ok else "OVERSOLD ❌",
            },
            {
                "Feature": "Timestamp Chronology",
                "Observed": ship_dt,
                "Baseline": f"≥ {prod_dt or 'N/A'}",
                "Status": "PASS ✅" if timing_ok else "IMPOSSIBLE ❌",
            },
        ]
        st.dataframe(pd.DataFrame(feature_data), use_container_width=True, hide_index=True)

    with tab_models:
        c1, c2 = st.columns(2)
        with c1:
            st.markdown("**Module A: NMRA Registry AI**")
            st.json(result.model_a_check)
        with c2:
            st.markdown("**Module B: Movement Anomaly AI**")
            st.json(result.model_b_check)
        st.markdown("**On-Chain / Registry Check:**")
        st.json(result.registry_check)

    with tab_ledger:
        if result.transaction_written and result.transaction_id:
            st.success(f"Transaction Committed: `{result.transaction_id}`")
            st.json(
                {
                    "docType": "transaction",
                    "txId": result.transaction_id,
                    "batchNo": payload.get("batch_no", ""),
                    "regNo": payload["regNo"],
                    "sender": payload["sender"],
                    "receiver": payload["receiver"],
                    "quantity": payload["quantity"],
                    "dateSent": payload["date"],
                    "status": "Genuine",
                }
            )
        else:
            st.warning("Transaction was NOT committed to the genuine ledger.")


# ---------------------------------------------------------
# 1. Authentication Screen
# ---------------------------------------------------------
if "user" not in st.session_state:
    st.session_state["user"] = None

user = st.session_state["user"]

if user is None:
    render_header(None)
    login_col, demo_col = st.columns([1.15, 1.0], gap="large")

    with login_col:
        tab_login, tab_register = st.tabs(["🔐 Sign In", "📝 Register New Organization User"])

        with tab_login:
            with st.form("login_form"):
                username = st.text_input("Username", placeholder="e.g., spc_admin or nmra_officer")
                password = st.text_input("Password", type="password", placeholder="Enter password")
                submitted = st.form_submit_button("Sign In", use_container_width=True)

            if submitted:
                auth_user = auth.authenticate_user(username, password)
                if auth_user:
                    st.session_state["user"] = auth_user
                    st.rerun()
                else:
                    st.error("Invalid username or password.")

        with tab_register:
            with st.form("register_form"):
                new_full_name = st.text_input("Full Name", placeholder="e.g., Kamal Silva")
                new_username = st.text_input("Username", placeholder="e.g., regional_msd_kandy")
                new_password = st.text_input("Password", type="password")
                new_role = st.selectbox("Supply Chain Role", list(auth.VALID_ROLES))
                new_org = st.text_input("Organization Name", placeholder="e.g., KANDY REGIONAL MSD")
                new_license = st.text_input("License / Registration No. (Optional)", placeholder="e.g., DIST-KND-009")
                reg_submit = st.form_submit_button("Create Account", use_container_width=True)

            if reg_submit:
                try:
                    created = auth.register_user(
                        username=new_username,
                        password=new_password,
                        full_name=new_full_name,
                        role=new_role,
                        org_name=new_org,
                        license_no=new_license,
                    )
                    st.session_state["user"] = created
                    st.success(f"Account created for {created['org_name']}!")
                    st.rerun()
                except Exception as err:
                    st.error(f"Registration failed: {err}")

    with demo_col:
        st.markdown("### ⚡ Quick Demo Login (Research / Viva)")
        st.caption("Default password for all demo accounts is `pharma123`. Click any role to log in immediately:")
        for demo in auth.get_demo_accounts():
            if st.button(f"{demo['label']} (`{demo['username']}`)", use_container_width=True, key=f"demo_{demo['username']}"):
                demo_user = auth.authenticate_user(demo["username"], "pharma123")
                if demo_user:
                    st.session_state["user"] = demo_user
                    st.rerun()

    st.stop()


# ---------------------------------------------------------
# 2. Logged-In Sidebar & Session Settings
# ---------------------------------------------------------
render_header(user)

with st.sidebar:
    st.markdown(f"### 👤 {user['full_name']}")
    st.markdown(f"**Role:** `{user['role']}`")
    st.markdown(f"**Organization:** {user['org_name']}")
    if user.get("license_no"):
        st.caption(f"License: `{user['license_no']}`")

    if st.button("🚪 Logout", use_container_width=True):
        st.session_state["user"] = None
        st.session_state.pop("last_result", None)
        st.session_state.pop("last_payload", None)
        st.rerun()

    st.markdown("---")
    st.markdown("### ⚙️ Ledger Mode")
    use_mock_data = st.checkbox("Use Persistent Local Ledger (Standalone)", value=True)
    write_to_bc = st.checkbox("Commit Genuine Transactions", value=True)
    persist_flagged = st.checkbox("Log Flagged Attempts to Audit Trail", value=True)

    st.markdown("---")
    st.markdown("### 📊 Live System Stats")
    st.metric("NMRA Registered Drugs", f"{ledger_store.count_drugs():,}")
    st.metric("Authorized Organizations", f"{len(ledger_store.list_organizations())}")


# ---------------------------------------------------------
# 3. Role-Specific Portals
# ---------------------------------------------------------
role = user["role"]
org_name = user["org_name"]


# ==================== NMRA PORTAL ====================
if role == "NMRA":
    tab_add, tab_search, tab_audit, tab_orgs = st.tabs(
        ["➕ Register New Drug", "🔍 NMRA Drug Registry", "🚨 Fraud & Audit Log", "🏢 Authorized Organizations"]
    )

    with tab_add:
        st.markdown("### 🏛️ Add Approved Drug to NMRA Registry")
        with st.form("nmra_add_drug_form"):
            c1, c2 = st.columns(2)
            with c1:
                reg_no = st.text_input("NMRA Registration No. *", placeholder="e.g., M009901")
                brand = st.text_input("Brand Name *", placeholder="e.g., PARACETAMOL 500")
                generic_name = st.text_input("Generic Name", placeholder="e.g., PARACETAMOL TABLETS BP 500MG")
            with c2:
                manufacturer = st.text_input("Manufacturer *", placeholder="e.g., STATE PHARMACEUTICALS MANUFACTURING CORP")
                country = st.text_input("Country of Origin *", placeholder="e.g., SRI LANKA")
                validation = st.selectbox("Validation Status *", ["FULL", "PROVISIONAL", "PENDING"])
            local_agent = st.text_input("Local Agent / Importer", placeholder="e.g., STATE PHARMACEUTICALS CORPORATION (SPC)")
            add_drug_btn = st.form_submit_button("✅ Register Drug on Ledger", use_container_width=True)

        if add_drug_btn:
            try:
                saved = ledger_store.add_drug(
                    brand=brand,
                    manufacturer=manufacturer,
                    reg_no=reg_no,
                    country=country,
                    validation=validation,
                    generic_name=generic_name,
                    local_agent=local_agent,
                    registered_by=org_name,
                )
                if not use_mock_data:
                    requests.post(
                        f"{API_BASE_URL}/registry",
                        json={
                            "brand": saved["brand"],
                            "manufacturer": saved["manufacturer"],
                            "regNo": saved["regNo"],
                            "country": saved["country"],
                            "validation": saved["validation"],
                        },
                        timeout=5,
                    )
                st.success(f"Registered `{saved['regNo']}` ({saved['brand']}) successfully!")
            except Exception as err:
                st.error(f"Could not register drug: {err}")

    with tab_search:
        st.markdown("### 🔍 Search Official NMRA Registry")
        query = st.text_input("Search by Reg No, Brand, Manufacturer, or Generic Name", placeholder="e.g., M007131 or ROSUVIL")
        drugs_list = ledger_store.search_drugs(query=query, limit=100)
        st.caption(f"Showing {len(drugs_list)} matching records.")
        st.dataframe(pd.DataFrame(drugs_list), use_container_width=True, hide_index=True)

    with tab_audit:
        st.markdown("### 🚨 Supply Chain Audit & Fraud Alerts")
        status_opt = st.selectbox("Filter by Status", ["All", "Flagged", "Genuine"])
        txs = ledger_store.get_recent_transactions(
            limit=50,
            status_filter=None if status_opt == "All" else status_opt,
        )
        if txs:
            df_tx = pd.DataFrame(txs)
            display_cols = [c for c in ["tx_id", "batch_no", "reg_no", "sender", "receiver", "quantity", "date_sent", "status", "reasons"] if c in df_tx.columns]
            st.dataframe(df_tx[display_cols], use_container_width=True, hide_index=True)
        else:
            st.info("No transactions recorded yet.")

    with tab_orgs:
        st.markdown("### 🏢 Authorized Supply Chain Organizations")
        orgs = ledger_store.list_organizations()
        st.dataframe(pd.DataFrame(orgs), use_container_width=True, hide_index=True)

        with st.form("add_org_form"):
            st.markdown("##### Register New Organization")
            oc1, oc2, oc3 = st.columns(3)
            with oc1:
                o_name = st.text_input("Organization Name")
            with oc2:
                o_type = st.selectbox("Type", ["DISTRIBUTOR", "PRODUCER", "PHARMACIST", "NMRA"])
            with oc3:
                o_lic = st.text_input("License No.")
            if st.form_submit_button("Add Organization"):
                try:
                    added_org = ledger_store.add_organization(o_name, o_type, o_lic)
                    st.success(f"Added {added_org['org_name']} ({added_org['org_type']})")
                    st.rerun()
                except Exception as err:
                    st.error(str(err))


# ==================== PRODUCER PORTAL ====================
elif role == "PRODUCER":
    tab_batch, tab_history = st.tabs(["🏭 Create Batch & Dispatch", "📦 My Batches & Outgoing Shipments"])

    with tab_batch:
        st.markdown(f"### 🏭 Producer Dispatch Portal — `{org_name}`")
        reg_lookup = st.text_input("Enter NMRA Drug Registration No.", value="M007131")
        drug_info = ledger_store.get_drug_by_reg_no(reg_lookup)

        if drug_info:
            st.success(f"Found NMRA Drug: **{drug_info['brand']}** | Manufacturer: **{drug_info['manufacturer']}** | Country: **{drug_info['country']}** | Validation: **{drug_info['validation']}**")
        else:
            st.warning("Drug not found in NMRA Registry. Submitting with an unregistered RegNo will be caught by the Pre-Commit AI Gate.")

        dist_orgs = [o["org_name"] for o in ledger_store.list_organizations("DISTRIBUTOR")]
        pharm_orgs = [o["org_name"] for o in ledger_store.list_organizations("PHARMACIST")]
        receiver_options = dist_orgs + pharm_orgs

        with st.form("producer_dispatch_form"):
            c1, c2 = st.columns(2)
            with c1:
                batch_no = st.text_input("Batch No.", value=f"BATCH-{reg_lookup.upper()}-{date.today().strftime('%m%d')}")
                produced_qty = st.number_input("Batch Produced Quantity", min_value=1, value=10000, step=500)
                production_date = st.date_input("Production Date", value=date(2025, 1, 1))
            with c2:
                receiver = st.selectbox("Receiver (SPC / MSD / Distributor)", receiver_options)
                dispatch_qty = st.number_input("Initial Dispatch Quantity", min_value=1, value=3000, step=100)
                dispatch_date = st.date_input("Dispatch Date", value=date(2025, 1, 15))

            brand_val = st.text_input("Brand Name", value=drug_info["brand"] if drug_info else "")
            mfg_val = st.text_input("Manufacturer", value=drug_info["manufacturer"] if drug_info else org_name)
            country_val = st.text_input("Country", value=drug_info["country"] if drug_info else "INDIA")
            validation_val = st.text_input("Validation", value=drug_info["validation"] if drug_info else "FULL")

            submit_batch = st.form_submit_button("⚡ Create Batch & Run Pre-Commit Verification", use_container_width=True)

        if submit_batch:
            if not ledger_store.get_batch(batch_no):
                try:
                    ledger_store.create_batch(
                        batch_no=batch_no,
                        reg_no=reg_lookup,
                        producer_org=org_name,
                        produced_quantity=float(produced_qty),
                        production_date=production_date.isoformat(),
                    )
                except Exception as err:
                    st.warning(f"Batch note: {err}")

            days_since = max(0, (dispatch_date - production_date).days)
            payload = {
                "brand": brand_val,
                "manufacturer": mfg_val,
                "regNo": reg_lookup,
                "country": country_val,
                "validation": validation_val,
                "sender": org_name,
                "receiver": receiver,
                "quantity": float(dispatch_qty),
                "date": dispatch_date.isoformat(),
                "produced_quantity": float(produced_qty),
                "production_date": production_date.isoformat(),
                "days_since_production": float(days_since),
                "batch_no": batch_no,
            }
            res = process_transaction(
                payload,
                use_mock_data=use_mock_data,
                write_to_blockchain=write_to_bc,
                persist_flagged=persist_flagged,
            )
            st.session_state["last_result"] = res
            st.session_state["last_payload"] = payload

        if "last_result" in st.session_state and st.session_state["last_result"] is not None:
            render_verification_result(st.session_state["last_result"], st.session_state["last_payload"])

    with tab_history:
        st.markdown("### 📦 Produced Batches & Available Balances")
        held = ledger_store.get_org_held_batches(org_name)
        if held:
            st.dataframe(pd.DataFrame(held), use_container_width=True, hide_index=True)
        else:
            st.info("No batches created yet for this organization.")

        st.markdown("### 🚚 Outgoing Dispatches")
        outgoing = ledger_store.get_outgoing_shipments(org_name)
        if outgoing:
            st.dataframe(pd.DataFrame(outgoing), use_container_width=True, hide_index=True)


# ==================== DISTRIBUTOR PORTAL (SPC / MSD / SUB-DISTRIBUTORS) ====================
elif role == "DISTRIBUTOR":
    tab_in, tab_forward, tab_out = st.tabs(
        ["📥 Incoming Shipments (Receive)", "🚚 Forward / Re-Distribute Stock", "📋 My Outgoing Dispatches"]
    )

    with tab_in:
        st.markdown(f"### 📥 Incoming Genuine Shipments for `{org_name}`")
        incoming = ledger_store.get_incoming_shipments(org_name)
        if incoming:
            for tx in incoming:
                confirmed_tag = "✅ Confirmed" if tx["receipt_confirmed"] else "⏳ Pending Confirmation"
                c1, c2 = st.columns([4, 1])
                with c1:
                    st.markdown(
                        f"""
                        <div class="hop-card">
                            <b>TX:</b> <code>{tx['tx_id']}</code> | <b>Batch:</b> <code>{tx['batch_no'] or 'N/A'}</code> | <b>RegNo:</b> <code>{tx['reg_no']}</code><br/>
                            <b>From:</b> {tx['sender']} ➔ <b>Qty:</b> {tx['quantity']:,.0f} units | <b>Date:</b> {tx['date_sent']} | <b>Status:</b> {confirmed_tag}
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
                with c2:
                    if not tx["receipt_confirmed"]:
                        if st.button("Confirm Receipt", key=f"conf_{tx['tx_id']}", use_container_width=True):
                            ledger_store.confirm_shipment_receipt(tx["tx_id"], org_name)
                            st.success("Receipt confirmed!")
                            st.rerun()
        else:
            st.info("No incoming shipments addressed to your organization yet.")

    with tab_forward:
        st.markdown(f"### 🚚 Forward Stock to Next Supply Chain Node (`{org_name}`)")
        held_batches = ledger_store.get_org_held_batches(org_name)
        dist_orgs = [o["org_name"] for o in ledger_store.list_organizations("DISTRIBUTOR") if o["org_name"] != org_name]
        pharm_orgs = [o["org_name"] for o in ledger_store.list_organizations("PHARMACIST")]
        next_receivers = dist_orgs + pharm_orgs

        if not held_batches:
            st.info("You currently hold no batches. Ask a Producer or upstream Distributor (e.g., SPC) to dispatch stock to you, or enter details manually below.")

        batch_options = {
            f"{b['batch_no']} | Reg: {b['reg_no']} | Available: {b['available_balance']:,.0f} units": b
            for b in held_batches
        }
        selected_label = st.selectbox("Select Held Batch (Multi-Hop Inventory)", list(batch_options.keys())) if batch_options else None
        selected_batch = batch_options[selected_label] if selected_label else None

        reg_default = selected_batch["reg_no"] if selected_batch else "M007131"
        drug_info = ledger_store.get_drug_by_reg_no(reg_default)

        with st.form("distributor_forward_form"):
            c1, c2 = st.columns(2)
            with c1:
                reg_no_in = st.text_input("NMRA Reg No.", value=reg_default)
                batch_no_in = st.text_input("Batch No.", value=selected_batch["batch_no"] if selected_batch else "")
                receiver_in = st.selectbox("Next Hop Receiver (MSD / Sub-Distributor / Pharmacy)", next_receivers)
            with c2:
                avail = selected_batch["available_balance"] if selected_batch else 10000.0
                st.info(f"Available Balance in Batch: **{avail:,.0f} units**")
                qty_in = st.number_input("Forward Quantity", min_value=1, value=int(min(1000, max(1, avail))), step=100)
                date_in = st.date_input("Dispatch Date", value=date(2025, 1, 20))

            submit_fwd = st.form_submit_button("⚡ Verify & Forward Shipment", use_container_width=True)

        if submit_fwd:
            d_rec = ledger_store.get_drug_by_reg_no(reg_no_in) or {}
            prod_date_str = selected_batch["production_date"] if selected_batch else "2024-12-01"
            prod_dt = date.fromisoformat(prod_date_str)
            payload = {
                "brand": d_rec.get("brand", "UNKNOWN"),
                "manufacturer": d_rec.get("manufacturer", "UNKNOWN"),
                "regNo": reg_no_in,
                "country": d_rec.get("country", "UNKNOWN"),
                "validation": d_rec.get("validation", "NONE"),
                "sender": org_name,
                "receiver": receiver_in,
                "quantity": float(qty_in),
                "date": date_in.isoformat(),
                "produced_quantity": float(selected_batch["produced_quantity"]) if selected_batch else 0.0,
                "production_date": prod_date_str,
                "days_since_production": float(max(0, (date_in - prod_dt).days)),
                "batch_no": batch_no_in,
            }
            res = process_transaction(
                payload,
                use_mock_data=use_mock_data,
                write_to_blockchain=write_to_bc,
                persist_flagged=persist_flagged,
            )
            st.session_state["last_result"] = res
            st.session_state["last_payload"] = payload

        if "last_result" in st.session_state and st.session_state["last_result"] is not None:
            render_verification_result(st.session_state["last_result"], st.session_state["last_payload"])

    with tab_out:
        st.markdown(f"### 📋 Outgoing Dispatches from `{org_name}`")
        outgoing = ledger_store.get_outgoing_shipments(org_name)
        if outgoing:
            st.dataframe(pd.DataFrame(outgoing), use_container_width=True, hide_index=True)
        else:
            st.info("No outgoing dispatches yet.")


# ==================== PHARMACIST PORTAL ====================
elif role == "PHARMACIST":
    tab_verify, tab_deliveries, tab_sandbox = st.tabs(
        ["🔍 Verify Drug & Provenance", "📥 Incoming Deliveries", "🧪 Research Demo Sandbox"]
    )

    with tab_verify:
        st.markdown("### 💊 Verify Medicine Authenticity & Full Supply Chain Trail")
        vc1, vc2 = st.columns(2)
        with vc1:
            lookup_tx = st.text_input("Verify by Transaction ID (`txId`)", placeholder="e.g., TX-001")
        with vc2:
            lookup_reg = st.text_input("Or Lookup NMRA Drug (`regNo`)", value="M007131")

        if lookup_tx.strip():
            tx_rec = ledger_store.get_transaction_by_id(lookup_tx.strip())
            if tx_rec:
                status_badge = "✅ GENUINE" if tx_rec["status"] == "Genuine" else "🚨 FLAGGED"
                st.markdown(f"#### Transaction `{tx_rec['tx_id']}` — {status_badge}")
                st.json(tx_rec)
                if tx_rec.get("batch_no"):
                    st.markdown(f"#### ⛓️ Multi-Hop Chain of Custody for Batch `{tx_rec['batch_no']}`")
                    chain = ledger_store.get_batch_provenance(tx_rec["batch_no"])
                    for idx, hop in enumerate(chain, start=1):
                        st.markdown(
                            f'<div class="hop-card"><b>Hop {idx}:</b> {hop["sender"]} ➔ {hop["receiver"]} | <b>Qty:</b> {hop["quantity"]:,.0f} | <b>Date:</b> {hop["date_sent"]} | <code>{hop["tx_id"]}</code></div>',
                            unsafe_allow_html=True,
                        )
            else:
                st.error(f"No transaction found with ID `{lookup_tx}`.")

        if lookup_reg.strip():
            drug = ledger_store.get_drug_by_reg_no(lookup_reg.strip())
            if drug:
                st.markdown("#### 🏛️ Official NMRA Registration Record")
                st.json(drug)
            else:
                st.error(f"Warning: `{lookup_reg}` is NOT registered in the NMRA database!")

    with tab_deliveries:
        st.markdown(f"### 📥 Deliveries Addressed to `{org_name}`")
        incoming = ledger_store.get_incoming_shipments(org_name)
        if incoming:
            for tx in incoming:
                confirmed_tag = "✅ Verified & Received" if tx["receipt_confirmed"] else "⏳ Awaiting Confirmation"
                c1, c2 = st.columns([4, 1])
                with c1:
                    st.markdown(
                        f"""
                        <div class="hop-card">
                            <b>TX:</b> <code>{tx['tx_id']}</code> | <b>Batch:</b> <code>{tx['batch_no'] or 'N/A'}</code> | <b>RegNo:</b> <code>{tx['reg_no']}</code><br/>
                            <b>From:</b> {tx['sender']} | <b>Qty:</b> {tx['quantity']:,.0f} | <b>Date:</b> {tx['date_sent']} | {confirmed_tag}
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
                with c2:
                    if not tx["receipt_confirmed"]:
                        if st.button("Confirm Receipt", key=f"ph_conf_{tx['tx_id']}", use_container_width=True):
                            ledger_store.confirm_shipment_receipt(tx["tx_id"], org_name)
                            st.success("Confirmed!")
                            st.rerun()
        else:
            st.info("No deliveries found for this pharmacy.")

    with tab_sandbox:
        st.markdown("### 🧪 Pre-Commit AI Gate Defense Demo Sandbox")
        st.caption("Run classic fraud scenarios to inspect Module A, Module B, and Domain Rules.")
        preset = st.selectbox(
            "Choose Demo Scenario",
            [
                "Genuine Shipment (AMLOPIN 5)",
                "Overselling Fraud (15,000 / 10,000)",
                "Fake / Unregistered Drug",
                "Impossible Date Gap",
                "Sudden Quantity Spike",
            ],
        )
        presets_map = {
            "Genuine Shipment (AMLOPIN 5)": {
                "brand": "AMLOPIN 5", "manufacturer": "APEX PHARMA LTD", "regNo": "M123456",
                "country": "INDIA", "validation": "FULL", "sender": "APEX PHARMA LTD",
                "receiver": org_name, "quantity": 500, "date": "2025-01-13",
                "produced_quantity": 2000, "production_date": "2024-11-01", "days_since_production": 72,
            },
            "Overselling Fraud (15,000 / 10,000)": {
                "brand": "ROSUVIL 5", "manufacturer": "CONCEPT PHARMACEUTICALS LTD", "regNo": "M007131",
                "country": "INDIA", "validation": "FULL", "sender": "MIDDLEMAN LOGISTICS (PVT) LTD",
                "receiver": org_name, "quantity": 15000, "date": "2026-01-15",
                "produced_quantity": 10000, "production_date": "2025-12-01", "days_since_production": 45,
            },
            "Fake / Unregistered Drug": {
                "brand": "FAKE-CURE 500", "manufacturer": "UNKNOWN PHARMA LABS", "regNo": "X999999",
                "country": "UNKNOWN", "validation": "NONE", "sender": "SHADY TRADERS LTD",
                "receiver": org_name, "quantity": 2500, "date": "2026-01-15",
                "produced_quantity": 5000, "production_date": "2025-12-01", "days_since_production": 45,
            },
            "Impossible Date Gap": {
                "brand": "ROSUVIL 5", "manufacturer": "CONCEPT PHARMACEUTICALS LTD", "regNo": "M007131",
                "country": "INDIA", "validation": "FULL", "sender": "SOFCARE INTERNATIONAL (PVT) LTD",
                "receiver": org_name, "quantity": 3000, "date": "2025-01-01",
                "produced_quantity": 10000, "production_date": "2025-02-01", "days_since_production": 0,
            },
            "Sudden Quantity Spike": {
                "brand": "ROSUVIL 5", "manufacturer": "CONCEPT PHARMACEUTICALS LTD", "regNo": "M007131",
                "country": "INDIA", "validation": "FULL", "sender": "SOFCARE INTERNATIONAL (PVT) LTD",
                "receiver": org_name, "quantity": 48000, "date": "2025-01-20",
                "produced_quantity": 50000, "production_date": "2024-12-01", "days_since_production": 50,
            },
        }
        if st.button("⚡ Execute Demo Scenario", use_container_width=True):
            demo_payload = presets_map[preset]
            demo_res = process_transaction(demo_payload, use_mock_data=True, write_to_blockchain=False)
            render_verification_result(demo_res, demo_payload)
