"""
Streamlit frontend for the AI Compliance Shield.

Run with: streamlit run app.py
The API_BASE_URL env var controls which FastAPI backend to connect to.
Defaults to http://localhost:8000 (local dev).
In Docker it's overridden to http://api:8000 (internal network).
"""

from __future__ import annotations

import os
import uuid

import httpx
import pandas as pd
import streamlit as st

# --------------------------------------------------------------------------- #
# Config                                                                       #
# --------------------------------------------------------------------------- #

API_BASE = os.environ.get("API_BASE_URL", "http://localhost:8000")
API_KEY = os.environ.get("SHIELD_API_KEY", "dev-key")
HEADERS = {"X-API-Key": API_KEY}
PROVIDERS = ["anthropic", "openai"]
DEPARTMENTS = [
    "Finance",
    "HR",
    "Legal",
    "Engineering",
    "Operations",
    "Healthcare",
    "Other",
]

RISK_COLOURS = {
    "LOW": "🟢",
    "MEDIUM": "🟡",
    "HIGH": "🔴",
    "CRITICAL": "🔺",
}

# --------------------------------------------------------------------------- #
# Page setup                                                                   #
# --------------------------------------------------------------------------- #

st.set_page_config(
    page_title="AI Compliance Shield",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.title("🛡️ AI Compliance Shield")
st.caption("Enterprise-grade PII protection for AI workflows | GDPR · DPDP · HIPAA")

# --------------------------------------------------------------------------- #
# Session state initialisation                                                 #
# --------------------------------------------------------------------------- #

if "session_id" not in st.session_state:
    st.session_state.session_id = str(uuid.uuid4())
if "redacted_preview" not in st.session_state:
    st.session_state.redacted_preview = ""
if "entities_found" not in st.session_state:
    st.session_state.entities_found = []
if "last_response" not in st.session_state:
    st.session_state.last_response = None
if "risk_score" not in st.session_state:
    st.session_state.risk_score = 0.0
if "risk_level" not in st.session_state:
    st.session_state.risk_level = "LOW"
if "preview_done" not in st.session_state:
    st.session_state.preview_done = False


# --------------------------------------------------------------------------- #
# API helpers                                                                  #
# --------------------------------------------------------------------------- #


def _api_post(path: str, body: dict) -> dict | None:
    try:
        r = httpx.post(f"{API_BASE}{path}", json=body, headers=HEADERS, timeout=60)
        r.raise_for_status()
        return r.json()
    except httpx.HTTPStatusError as e:
        st.error(f"API error {e.response.status_code}: {e.response.text}")
        return None
    except httpx.ConnectError:
        st.error(
            f"Cannot connect to API at {API_BASE}. "
            "Make sure the backend is running: `uvicorn compliance_shield.main:app --reload`"
        )
        return None


def _api_get(path: str, params: dict | None = None) -> dict | list | None:
    try:
        r = httpx.get(f"{API_BASE}{path}", params=params, headers=HEADERS, timeout=30)
        r.raise_for_status()
        return r.json()
    except Exception:
        return None


def _check_backend() -> bool:
    try:
        r = httpx.get(f"{API_BASE}/health", timeout=5)
        return r.status_code == 200
    except Exception:
        return False


# --------------------------------------------------------------------------- #
# Sidebar — stats + controls                                                   #
# --------------------------------------------------------------------------- #

with st.sidebar:
    st.header("Dashboard")

    if not _check_backend():
        st.error("Backend offline")
        st.info(
            f"Start backend:\n```\nuvicorn compliance_shield.main:app --reload\n```"
        )
    else:
        st.success("Backend online")

    st.divider()

    stats = _api_get("/api/v1/stats") or {}
    total = stats.get("total_requests", 0)
    with_pii = stats.get("requests_with_pii", 0)
    pii_rate = stats.get("pii_detection_rate", 0.0)
    avg_risk = stats.get("avg_risk_score", 0.0)
    last_24h = stats.get("requests_last_24h", 0)
    risk_breakdown = stats.get("risk_breakdown", {})

    col_a, col_b = st.columns(2)
    col_a.metric("Total Requests", total)
    col_b.metric("Last 24h", last_24h)

    col_c, col_d = st.columns(2)
    col_c.metric("PII Detection Rate", f"{pii_rate:.0%}")
    col_d.metric("Avg Risk Score", f"{avg_risk:.2f}")

    st.divider()
    st.subheader("Risk Breakdown")
    for level in ["CRITICAL", "HIGH", "MEDIUM", "LOW"]:
        count = risk_breakdown.get(level, 0)
        icon = RISK_COLOURS[level]
        st.write(f"{icon} **{level}**: {count}")

    if stats.get("top_entity_types"):
        st.divider()
        st.subheader("Top PII Types")
        for item in stats["top_entity_types"][:6]:
            st.write(f"• {item['type']}: **{item['count']}**")

    st.divider()
    if st.button("Export Audit Log CSV"):
        csv_r = httpx.get(f"{API_BASE}/api/v1/export/csv", headers=HEADERS, timeout=30)
        if csv_r.status_code == 200:
            st.download_button(
                "Download CSV",
                data=csv_r.content,
                file_name="compliance_audit_log.csv",
                mime="text/csv",
            )

    st.divider()
    st.caption(f"Session: `{st.session_state.session_id[:8]}...`")
    if st.button("New Session"):
        st.session_state.session_id = str(uuid.uuid4())
        st.session_state.redacted_preview = ""
        st.session_state.entities_found = []
        st.session_state.last_response = None
        st.session_state.preview_done = False
        st.rerun()


# --------------------------------------------------------------------------- #
# Tabs                                                                         #
# --------------------------------------------------------------------------- #

tab1, tab2 = st.tabs(["🛡️ Shield Demo", "⚖️ Legal Hub"])

# ============================================================ #
# TAB 2 — Anu's Legal Hub (defined first so it can be          #
# rendered independently of the demo tab)                      #
# ============================================================ #

with tab2:
    st.subheader("⚖️ Anu's Legal Hub")
    st.caption(
        "Everything Anu needs to close enterprise deals: compliance coverage, "
        "live metrics, legal documents, and client-ready reports."
    )

    # ── Section A: Compliance Coverage Matrix ──────────────────────────────
    st.markdown("### Regulatory Coverage Matrix")
    st.caption(
        "What we cover out of the box — the legal moat that competitors can't cross."
    )

    coverage_rows = [
        {
            "Framework": "GDPR",
            "Jurisdiction": "EU / EEA",
            "Articles": "Art. 17, 20, 28, 30",
            "Status": "✅ Built",
            "Notes": "Erasure, portability, processor contract, records of processing",
        },
        {
            "Framework": "DPDP Act 2023",
            "Jurisdiction": "India",
            "Articles": "§ 4, 8, 9",
            "Status": "✅ Built",
            "Notes": "Aadhaar & PAN detection; purpose limitation; data minimisation",
        },
        {
            "Framework": "EU AI Act 2026",
            "Jurisdiction": "EU",
            "Articles": "Art. 9, 10, 17",
            "Status": "✅ Documented",
            "Notes": "Risk-mitigation tool classification (not high-risk AI)",
        },
        {
            "Framework": "HIPAA / BAA",
            "Jurisdiction": "USA",
            "Articles": "45 CFR §§ 164.308–314",
            "Status": "✅ Template ready",
            "Notes": "BAA drafted; 16/18 Safe Harbor identifiers detected",
        },
        {
            "Framework": "SOC 2 Type II",
            "Jurisdiction": "USA (global)",
            "Articles": "CC6, CC7, CC9",
            "Status": "🔄 Partial",
            "Notes": "Audit log controls exist; formal audit needed for certification",
        },
    ]
    st.dataframe(pd.DataFrame(coverage_rows), use_container_width=True, hide_index=True)

    # ── Section B: Live Compliance Metrics ─────────────────────────────────
    st.markdown("### Live Compliance Metrics")
    st.caption("Pulled from the real audit log — show this to any regulator.")

    hub_stats = _api_get("/api/v1/stats") or {}
    m1, m2, m3, m4, m5 = st.columns(5)
    m1.metric("Total Interceptions", hub_stats.get("total_requests", 0))
    m2.metric("With PII", hub_stats.get("requests_with_pii", 0))
    rb = hub_stats.get("risk_breakdown", {})
    m3.metric("🔺 CRITICAL", rb.get("CRITICAL", 0))
    m4.metric("🔴 HIGH", rb.get("HIGH", 0))
    m5.metric("Raw PII Stored", "0", help="Always zero — architectural guarantee")

    # ── Section C: Document Downloads ──────────────────────────────────────
    st.markdown("### Legal Documents")
    st.caption(
        "Four documents Anu needs. Download → customise the [PLACEHOLDERS] → send to client."
    )

    docs = [
        (
            "legal_value_proposition.md",
            "📄 Legal Value Proposition",
            "1-pager for LinkedIn outreach & first CISO meeting",
        ),
        (
            "data_processing_agreement.md",
            "📋 Data Processing Agreement (DPA)",
            "GDPR Art. 28 contract — required before any EU client signs on",
        ),
        (
            "zero_retention_policy.md",
            "🔒 Zero Persistent Retention Policy",
            "Technical proof that no raw PII is ever stored — send to DPO teams",
        ),
        (
            "business_associate_agreement.md",
            "🏥 Business Associate Agreement (BAA)",
            "HIPAA BAA for US hospitals and healthcare clients",
        ),
    ]

    for filename, title, desc in docs:
        doc_col1, doc_col2 = st.columns([3, 1])
        with doc_col1:
            st.markdown(f"**{title}**")
            st.caption(desc)
        with doc_col2:
            doc_content = _api_get(f"/api/v1/legal-doc/{filename}")
            if doc_content and isinstance(doc_content, dict):
                content_bytes = doc_content.get("content", "").encode()
            else:
                # Fallback: read directly from disk (works when backend is local)
                import os

                legal_path = os.path.join(os.path.dirname(__file__), "legal", filename)
                try:
                    with open(legal_path, "r") as f:
                        content_bytes = f.read().encode()
                except FileNotFoundError:
                    content_bytes = b"Document not found."

            st.download_button(
                "⬇ Download",
                data=content_bytes,
                file_name=filename,
                mime="text/markdown",
                key=f"dl_{filename}",
                use_container_width=True,
            )

    # ── Section D: Compliance Report Generator ──────────────────────────────
    st.markdown("### Client Compliance Report Generator")
    st.caption(
        "Generates a full GDPR Article 30 report using live audit data. "
        "Client's DPO can submit this directly to a regulator."
    )

    rpt_col1, rpt_col2, rpt_col3 = st.columns([3, 1, 1])
    with rpt_col1:
        client_name_input = st.text_input(
            "Client Name", value="Acme Corp", placeholder="Enter client company name"
        )
    with rpt_col2:
        report_days = st.selectbox("Period", [7, 30, 90], index=1)
    with rpt_col3:
        st.write("")
        st.write("")
        generate_btn = st.button("📊 Generate Report", use_container_width=True)

    if generate_btn:
        with st.spinner("Generating compliance report..."):
            report_data = _api_get(
                "/api/v1/compliance-report",
                params={"client_name": client_name_input, "days": report_days},
            )
        if report_data and isinstance(report_data, dict):
            report_md = report_data.get("report_markdown", "")
            st.success(
                f"Report generated for **{client_name_input}** — {report_days}-day period."
            )
            with st.expander("Preview Report", expanded=True):
                st.markdown(report_md)
            st.download_button(
                "⬇ Download Report (.md)",
                data=report_md.encode(),
                file_name=f"compliance_report_{client_name_input.lower().replace(' ', '_')}.md",
                mime="text/markdown",
                use_container_width=False,
            )
        else:
            st.error("Could not generate report. Make sure the backend is running.")

    # ── What to say in the room ──────────────────────────────────────────────
    with st.expander("💬 What Anu Says in the Room (CISO Script)"):
        st.markdown("""
**When they ask "What if OpenAI stores our data?"**
> *"We don't send your data to OpenAI. We send only meaningless tokens: [PERSON_1],
> [CREDIT_CARD_1]. The mapping that links those tokens to real values never leaves
> your server. OpenAI has no idea who [PERSON_1] is."*

**When they ask "Can you run this on our servers?"**
> *"Yes. One command: `docker-compose up`. No data ever touches our cloud."*

**When they ask "Show me the audit log for a regulator."**
> *[Download CSV. Show it.] "Every request is logged. Who made it, when, what PII
> types were detected, risk score. But zero raw PII values — because we never stored them."*

**When they ask "What about data you haven't trained it to recognise?"**
> *"Good question. We can add custom recognisers for your internal data formats —
> employee IDs, proprietary account schemas — in the enterprise tier."*

**When they ask "What's your legal basis for processing?"**
> *"Legitimate interest under GDPR Article 6(1)(f). We process only to prevent
> a greater harm — the leakage of your clients' data to uncontrolled AI systems.
> Our DPA is pre-drafted and ready to sign today."*
        """)


# ============================================================ #
# TAB 1 — Shield Demo                                          #
# ============================================================ #

with tab1:

    ctrl_col1, ctrl_col2, ctrl_col3 = st.columns([2, 2, 3])
    with ctrl_col1:
        provider = st.selectbox("LLM Provider", PROVIDERS, index=0)
    with ctrl_col2:
        department = st.selectbox("Department", DEPARTMENTS)
    with ctrl_col3:
        user_id = st.text_input(
            "User ID", value="employee_001", placeholder="your-employee-id"
        )

    left_col, right_col = st.columns([1, 1])

    # ---------- LEFT: input + response ----------
    with left_col:
        st.subheader("Prompt")
        prompt = st.text_area(
            "Enter your prompt",
            height=180,
            placeholder=(
                "Example:\n"
                "Summarize the fraud case for John Doe, card #4532-7891-2034-6621, "
                "email john@example.com. Draft a fraud alert letter."
            ),
            label_visibility="collapsed",
        )

        char_count = len(prompt)
        max_chars = 10000
        color = (
            "red" if char_count > max_chars else "green" if char_count > 0 else "grey"
        )
        st.caption(f":{color}[{char_count:,} / {max_chars:,} characters]")

        btn_col1, btn_col2, btn_col3 = st.columns([2, 2, 1])
        with btn_col1:
            preview_btn = st.button("🔍 Preview Redaction", use_container_width=True)
        with btn_col2:
            send_btn = st.button(
                "🚀 Send to AI",
                use_container_width=True,
                disabled=not st.session_state.preview_done,
            )
        with btn_col3:
            if st.button("↺", help="Reset this prompt"):
                st.session_state.redacted_preview = ""
                st.session_state.entities_found = []
                st.session_state.last_response = None
                st.session_state.preview_done = False
                st.rerun()

        if preview_btn and prompt.strip():
            body = {
                "prompt": prompt,
                "user_id": user_id,
                "department": department,
                "provider": provider,
                "session_id": st.session_state.session_id,
            }
            with st.spinner("Scanning for PII..."):
                result = _api_post("/api/v1/preview-redaction", body)
            if result:
                st.session_state.redacted_preview = result["redacted_prompt"]
                st.session_state.entities_found = result["entities_found"]
                st.session_state.risk_level = "LOW"
                st.session_state.preview_done = True
                st.rerun()

        if send_btn and prompt.strip():
            body = {
                "prompt": prompt,
                "user_id": user_id,
                "department": department,
                "provider": provider,
                "session_id": st.session_state.session_id,
            }
            with st.spinner(f"Sending to {provider.title()} AI..."):
                result = _api_post("/api/v1/process", body)
            if result:
                st.session_state.last_response = result
                st.session_state.entities_found = result["entities_found"]
                st.session_state.risk_score = result["risk_score"]
                st.session_state.risk_level = result["risk_level"]
                st.rerun()

        if st.session_state.last_response:
            resp = st.session_state.last_response
            st.divider()
            st.subheader("AI Response")
            st.markdown(resp["rehydrated_response"])

            miss_count = len(resp.get("rehydration_misses", []))
            total_entities = len(resp.get("entities_found", []))
            if miss_count == 0 and total_entities > 0:
                st.success(
                    f"✓ Rehydration: {total_entities}/{total_entities} tokens restored successfully"
                )
            elif miss_count > 0:
                st.warning(
                    f"⚠️ Rehydration: {total_entities - miss_count}/{total_entities} tokens restored. "
                    f"{miss_count} placeholder(s) were not preserved by the LLM."
                )

            with st.expander("Show raw LLM response (with placeholders)"):
                st.code(resp["raw_llm_response"], language=None)

    # ---------- RIGHT: shield analysis ----------
    with right_col:
        st.subheader("Shield Analysis")

        if st.session_state.redacted_preview:
            st.markdown("**Redacted Prompt (safe to send to AI):**")
            st.code(st.session_state.redacted_preview, language=None)
        else:
            st.info("Click **Preview Redaction** to see what the Shield will protect.")

        if st.session_state.entities_found:
            st.markdown("**Entities Detected:**")
            rows = []
            for e in st.session_state.entities_found:
                rows.append(
                    {
                        "Type": e["entity_type"],
                        "Placeholder": e["placeholder"],
                        "Confidence": f"{e['score']:.0%}",
                    }
                )
            df = pd.DataFrame(rows)
            st.dataframe(df, use_container_width=True, hide_index=True)

        if st.session_state.last_response:
            resp = st.session_state.last_response
            risk_level = resp["risk_level"]
            risk_score = resp["risk_score"]
            icon = RISK_COLOURS.get(risk_level, "⚪")

            st.divider()
            risk_col1, risk_col2 = st.columns(2)
            risk_col1.metric("Risk Level", f"{icon} {risk_level}")
            risk_col2.metric("Risk Score", f"{risk_score:.2f}")

            detail_col1, detail_col2 = st.columns(2)
            detail_col1.metric("Provider", resp["provider_used"].title())
            detail_col2.metric("Latency", f"{resp['latency_ms']:,}ms")

            st.caption(f"Audit Log ID: #{resp['audit_log_id']}")

    # ---------- Audit log at the bottom ----------
    st.divider()
    st.subheader("Recent Audit Log")
    st.caption(
        "Zero raw PII values are stored. This log is safe to show to regulators."
    )

    logs_data = _api_get("/api/v1/audit-logs", params={"limit": 10}) or []

    if logs_data:
        display_rows = []
        for log in logs_data:
            types = log.get("pii_entity_types", [])
            types_str = ", ".join(types) if isinstance(types, list) and types else "—"
            risk = log.get("risk_level", "LOW")
            icon = RISK_COLOURS.get(risk, "⚪")
            display_rows.append(
                {
                    "ID": log["id"],
                    "User": log["user_id"],
                    "Dept": log["department"],
                    "Risk": f"{icon} {risk}",
                    "PII Types": types_str,
                    "Entities": log.get("pii_entity_count", 0),
                    "Latency": f"{log.get('latency_ms', 0):,}ms",
                    "Provider": log.get("llm_provider", ""),
                    "Time (UTC)": log.get("timestamp_utc", "")[:19],
                }
            )
        st.dataframe(
            pd.DataFrame(display_rows), use_container_width=True, hide_index=True
        )
    else:
        st.info("No audit records yet. Send a prompt to get started.")
