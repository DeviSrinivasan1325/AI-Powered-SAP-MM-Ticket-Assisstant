"""
SAP MM AI Ticket Resolution Assistant — Streamlit UI
Complete implementation with New Ticket, All Tickets, Analytics, and KB Builder pages.
"""

import os
import sys
import json
import time
from pathlib import Path
from datetime import datetime

import streamlit as st
import pandas as pd

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))

# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="SAP MM AI Support",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Custom CSS ────────────────────────────────────────────────────────────────
st.markdown("""
<style>
  @import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;600&family=IBM+Plex+Sans:wght@300;400;500;600&display=swap');
  html, body, [class*="css"] { font-family: 'IBM Plex Sans', sans-serif; }

  section[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #0a1628 0%, #102040 100%);
    border-right: 1px solid #1e3a5f;
  }
  section[data-testid="stSidebar"] * { color: #c8d8f0 !important; }

  .sap-header {
    background: linear-gradient(135deg, #003d6b 0%, #005fa3 50%, #0070c0 100%);
    border-radius: 12px; padding: 28px 36px; margin-bottom: 28px;
    border: 1px solid #1565c0; box-shadow: 0 4px 24px rgba(0,70,140,0.25);
  }
  .sap-header h1 { color: #fff; font-size: 2rem; font-weight: 600; margin: 0; }
  .sap-header p  { color: #a8d4f5; margin: 6px 0 0; font-size: 0.95rem; }

  .agent-card {
    background: #f0f6ff; border: 1px solid #cce0ff;
    border-left: 4px solid #0070c0; border-radius: 8px;
    padding: 16px 20px; margin: 10px 0;
  }
  .agent-card h4 { color: #003d6b; margin: 0 0 6px; font-size: 0.9rem; font-weight: 600; }
  .agent-card p  { color: #2c5282; margin: 0; font-size: 0.88rem; line-height: 1.5; }

  .resolution-box {
    background: #f7fbff; border: 1px solid #90caf9; border-radius: 10px;
    padding: 20px 24px; margin: 12px 0; font-size: 0.92rem;
    line-height: 1.8; color: #1a2f45;
  }
  .escalation-box {
    background: #fff8f0; border: 1px solid #ffcc80;
    border-left: 4px solid #f57c00; border-radius: 8px;
    padding: 20px 24px; margin: 12px 0; font-size: 0.88rem;
    line-height: 1.6; color: #3e2723;
  }
  .closed-box {
    background: #f0fff4; border: 1px solid #81c995;
    border-left: 4px solid #2e7d32; border-radius: 8px;
    padding: 16px 20px; color: #1b5e20; font-size: 0.9rem;
  }
  .conf-bar-outer {
    background: #e0e7ef; border-radius: 4px; height: 10px;
    width: 100%; margin: 4px 0 2px; overflow: hidden;
  }
  .conf-bar-inner { height: 100%; border-radius: 4px; }
  .badge {
    display: inline-block; padding: 3px 10px; border-radius: 12px;
    font-size: 0.78rem; font-weight: 600; margin: 2px;
  }
  .badge-high     { background: #ffebee; color: #c62828; }
  .badge-medium   { background: #fff8e1; color: #f57f17; }
  .badge-low      { background: #e8f5e9; color: #2e7d32; }
  .badge-critical { background: #7b1fa2; color: #fff; }
  .badge-cat      { background: #e3f2fd; color: #0d47a1; }
  .step-row { display: flex; align-items: center; gap: 10px; margin: 6px 0; font-size: 0.88rem; color: #c8d8f0; }
  .step-dot {
    width: 28px; height: 28px; border-radius: 50%;
    display: flex; align-items: center; justify-content: center;
    font-weight: 700; font-size: 0.78rem; flex-shrink: 0;
  }
  .step-done    { background: #0070c0; color: white; }
  .step-pending { background: #2a3f5f; color: #7ba7d4; }
  .step-active  { background: #ff9800; color: white; }
  .stButton > button {
    background: linear-gradient(135deg, #005fa3, #0070c0) !important;
    color: white !important; border: none !important; border-radius: 6px !important;
    font-weight: 600 !important; padding: 8px 24px !important; transition: all 0.2s !important;
  }
  .stButton > button:hover {
    background: linear-gradient(135deg, #003d6b, #005fa3) !important;
    transform: translateY(-1px); box-shadow: 0 4px 12px rgba(0,80,160,0.3) !important;
  }
  div[data-testid="stMetricValue"] { color: #0070c0 !important; font-size: 1.8rem !important; }
  .stat-card {
    background: white; border: 1px solid #dee6f0; border-radius: 10px;
    padding: 18px 22px; text-align: center; box-shadow: 0 2px 8px rgba(0,0,0,0.06);
  }
  .stat-card .stat-val { font-size: 2.2rem; font-weight: 700; color: #0070c0; }
  .stat-card .stat-lbl { font-size: 0.82rem; color: #607d8b; margin-top: 2px; }
</style>
""", unsafe_allow_html=True)


# ── Helpers ───────────────────────────────────────────────────────────────────
def priority_badge(p: str) -> str:
    cls = {"High": "badge-high", "Medium": "badge-medium",
           "Low": "badge-low", "Critical": "badge-critical"}.get(p or "Medium", "badge-medium")
    return f'<span class="badge {cls}">{p or "Medium"}</span>'


def conf_color(c: float) -> str:
    if c >= 0.75: return "#2e7d32"
    if c >= 0.5:  return "#f57f17"
    return "#c62828"


def conf_bar(c: float) -> str:
    pct = int(c * 100)
    col = conf_color(c)
    return (
        f'<div class="conf-bar-outer">'
        f'<div class="conf-bar-inner" style="width:{pct}%;background:{col}"></div>'
        f'</div><small style="color:{col};font-weight:600">{pct}% AI Confidence</small>'
    )


def fmt_time(iso: str | None) -> str:
    if not iso:
        return "N/A"
    try:
        return iso[:16].replace("T", " ")
    except Exception:
        return str(iso)


# ── Session state ─────────────────────────────────────────────────────────────
defaults = {
    "groq_api_key": "",
    "current_ticket": None,
    "current_state": None,
    "workflow_phase": "idle",
    "api_key_set": False,
    "page": "new_ticket",
}
for k, v in defaults.items():
    if k not in st.session_state:
        st.session_state[k] = v


# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("### 🤖 SAP MM AI Support")
    st.markdown("---")

    api_input = st.text_input(
        "Groq API Key", type="password",
        value=st.session_state.groq_api_key,
        placeholder="gsk_...",
        help="Free key at console.groq.com"
    )
    if api_input != st.session_state.groq_api_key:
        st.session_state.groq_api_key = api_input
        os.environ["GROQ_API_KEY"] = api_input
        st.session_state.api_key_set = bool(api_input)
    elif api_input:
        os.environ["GROQ_API_KEY"] = api_input
        st.session_state.api_key_set = True

    if st.session_state.api_key_set:
        st.success("✓ API key configured")
    else:
        st.warning("⚠ Enter Groq API key to enable AI")

    st.markdown("---")
    st.markdown("**Navigation**")

    nav_buttons = [
        ("new_ticket",   "📝 New Ticket"),
        ("all_tickets",  "📋 All Tickets"),
        ("analytics",    "📊 Analytics"),
        ("build_kb",     "🗄️ Build KB Index"),
    ]
    for page_key, label in nav_buttons:
        if st.button(label, use_container_width=True, key=f"nav_{page_key}"):
            st.session_state.page = page_key
            if page_key == "new_ticket":
                st.session_state.workflow_phase = "idle"
                st.session_state.current_ticket = None
                st.session_state.current_state = None
            st.rerun()

    st.markdown("---")
    st.markdown("**Multi-Agent Pipeline**")
    phase = st.session_state.workflow_phase
    agents_list = [
        ("1", "Classification Agent"),
        ("2", "Knowledge Retrieval"),
        ("3", "Resolution Agent"),
        ("4", "Feedback Agent"),
        ("5", "Escalation Agent"),
        ("6", "Summarization Agent"),
    ]
    for num, name in agents_list:
        n = int(num)
        if phase in ("closed", "escalated"):
            dot_class = "step-done"
        elif phase == "awaiting_feedback" and n <= 3:
            dot_class = "step-done"
        elif phase == "awaiting_feedback" and n == 4:
            dot_class = "step-active"
        else:
            dot_class = "step-pending"
        st.markdown(
            f'<div class="step-row">'
            f'<div class="step-dot {dot_class}">{num}</div>'
            f'<span>{name}</span></div>',
            unsafe_allow_html=True
        )

    st.markdown("---")
    st.markdown(
        '<p style="font-size:0.75rem;color:#5a8ab0">Powered by LangGraph + Groq<br>'
        'LLaMA 3.3 70B · FAISS RAG<br>100 Historical Tickets + 20 KB Articles</p>',
        unsafe_allow_html=True
    )


# ════════════════════════════════════════════════════════════════════════════
# PAGE: BUILD KB INDEX
# ════════════════════════════════════════════════════════════════════════════
if st.session_state.page == "build_kb":
    st.markdown(
        '<div class="sap-header"><h1>🗄️ Knowledge Base Index</h1>'
        '<p>Build or rebuild the FAISS vector index from the SAP MM dataset</p></div>',
        unsafe_allow_html=True
    )

    col1, col2, col3 = st.columns(3)
    kb_path = ROOT / "data" / "knowledge_base.csv"
    tk_path = ROOT / "data" / "historical_tickets.csv"
    faiss_path = ROOT / "data" / "faiss_store.pkl"

    with col1:
        if kb_path.exists():
            kb_df = pd.read_csv(kb_path)
            st.metric("📄 KB Articles", len(kb_df))
        else:
            st.error("knowledge_base.csv not found")

    with col2:
        if tk_path.exists():
            tk_df = pd.read_csv(tk_path)
            st.metric("🎫 Historical Tickets", len(tk_df))
        else:
            st.error("historical_tickets.csv not found")

    with col3:
        if faiss_path.exists():
            size_mb = faiss_path.stat().st_size / (1024 * 1024)
            st.metric("📦 Index Size", f"{size_mb:.1f} MB")
        else:
            st.metric("📦 Index Status", "Not built")

    st.markdown("---")

    if faiss_path.exists():
        st.success("✅ FAISS index exists and is ready to use.")
    else:
        st.warning("⚠️ No index found. Build the index before submitting tickets for best results.")

    if st.button("🚀 Build / Rebuild FAISS Index", use_container_width=True):
        with st.spinner("Building vector index — embedding 120 documents, this takes ~60 seconds on first run…"):
            try:
                from utils.vector_store import build_vector_store
                vs = build_vector_store()
                if vs:
                    st.success("✅ Vector index built successfully! You can now submit tickets.")
                    st.balloons()
                else:
                    st.error("Failed to build index — check that data CSV files exist.")
            except Exception as e:
                st.error(f"Error building index: {e}")

    st.markdown("---")
    st.markdown("**What gets indexed:**")
    col_a, col_b = st.columns(2)
    with col_a:
        st.markdown("""
**📄 Knowledge Base Articles (20)**
- Purchase Order creation & release
- Vendor Master management
- Invoice Verification (MIRO/MIRO)
- Inventory Management (GR/GI)
- Material Master configuration
- PR processing & authorization
- MRP & Planning
- Service Procurement
- Subcontracting & Consignment
""")
    with col_b:
        st.markdown("""
**🎫 Historical Tickets (100)**
- Real-world issue descriptions
- Step-by-step resolutions
- SAP transaction codes
- Resolved by: consultant / support team
- Categories: PO, PR, GR, Vendor, Inventory,
  Material Master, Invoice, MRP, Subcontracting
""")
    st.stop()


# ════════════════════════════════════════════════════════════════════════════
# PAGE: ANALYTICS
# ════════════════════════════════════════════════════════════════════════════
if st.session_state.page == "analytics":
    st.markdown(
        '<div class="sap-header"><h1>📊 Analytics Dashboard</h1>'
        '<p>Insights from the AI ticket resolution system</p></div>',
        unsafe_allow_html=True
    )

    from utils.database import get_all_tickets
    tickets = get_all_tickets()

    if not tickets:
        st.info("No tickets yet. Submit your first ticket to see analytics!")
        st.stop()

    # ── KPI row ──────────────────────────────────────────────────────────────
    total   = len(tickets)
    closed  = sum(1 for t in tickets if t["status"] == "Closed")
    open_t  = sum(1 for t in tickets if t["status"] == "Open")
    esc     = sum(1 for t in tickets if t["escalated"])
    res_rate = (closed / total * 100) if total else 0
    avg_conf = sum(t["ai_confidence"] or 0 for t in tickets) / total if total else 0

    c1, c2, c3, c4, c5, c6 = st.columns(6)
    kpis = [
        (c1, total,           "Total Tickets"),
        (c2, open_t,          "Open"),
        (c3, closed,          "Closed"),
        (c4, esc,             "Escalated"),
        (c5, f"{res_rate:.0f}%", "Resolution Rate"),
        (c6, f"{avg_conf:.0%}", "Avg AI Confidence"),
    ]
    for col, val, lbl in kpis:
        col.markdown(
            f'<div class="stat-card"><div class="stat-val">{val}</div>'
            f'<div class="stat-lbl">{lbl}</div></div>',
            unsafe_allow_html=True
        )

    st.markdown("---")

    # ── Charts row 1 ─────────────────────────────────────────────────────────
    row1_l, row1_r = st.columns(2)

    with row1_l:
        st.markdown("#### 🏷️ Tickets by Category")
        cats = {}
        for t in tickets:
            c = t.get("category") or "Unclassified"
            cats[c] = cats.get(c, 0) + 1
        if cats:
            cat_df = pd.DataFrame(list(cats.items()), columns=["Category", "Count"]).sort_values("Count", ascending=False)
            st.bar_chart(cat_df.set_index("Category"))

    with row1_r:
        st.markdown("#### 🚦 Tickets by Priority")
        prios = {}
        for t in tickets:
            p = t.get("priority") or "Medium"
            prios[p] = prios.get(p, 0) + 1
        if prios:
            order = ["Critical", "High", "Medium", "Low"]
            prio_df = pd.DataFrame(
                [(p, prios.get(p, 0)) for p in order if prios.get(p, 0) > 0],
                columns=["Priority", "Count"]
            )
            st.bar_chart(prio_df.set_index("Priority"))

    # ── Charts row 2 ─────────────────────────────────────────────────────────
    row2_l, row2_r = st.columns(2)

    with row2_l:
        st.markdown("#### ✅ Resolution Status")
        status_data = {
            "AI Resolved": closed - esc if closed > esc else closed,
            "Escalated": esc,
            "Open": open_t,
        }
        status_df = pd.DataFrame(list(status_data.items()), columns=["Status", "Count"])
        st.bar_chart(status_df.set_index("Status"))

    with row2_r:
        st.markdown("#### 🎯 AI Confidence Distribution")
        conf_buckets = {"High (75-100%)": 0, "Medium (50-74%)": 0, "Low (0-49%)": 0}
        for t in tickets:
            c = t.get("ai_confidence") or 0
            if c >= 0.75:
                conf_buckets["High (75-100%)"] += 1
            elif c >= 0.5:
                conf_buckets["Medium (50-74%)"] += 1
            else:
                conf_buckets["Low (0-49%)"] += 1
        conf_df = pd.DataFrame(list(conf_buckets.items()), columns=["Confidence Level", "Tickets"])
        st.bar_chart(conf_df.set_index("Confidence Level"))

    # ── Recent activity table ─────────────────────────────────────────────────
    st.markdown("---")
    st.markdown("#### 📋 Recent Ticket Activity")
    rows = []
    for t in tickets[:15]:
        rows.append({
            "Ticket #": t["ticket_number"],
            "User": t.get("user_name", "N/A"),
            "Category": t.get("category") or "—",
            "Priority": t.get("priority") or "—",
            "Status": t.get("status") or "Open",
            "Escalated": "🚨 Yes" if t.get("escalated") else "No",
            "Confidence": f"{t['ai_confidence']:.0%}" if t.get("ai_confidence") else "—",
            "Created": fmt_time(t.get("created_at")),
        })
    if rows:
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

    # ── Export ────────────────────────────────────────────────────────────────
    st.markdown("---")
    st.markdown("#### 📥 Export Data")
    all_rows = []
    for t in tickets:
        all_rows.append({
            "Ticket Number": t["ticket_number"],
            "User": t.get("user_name", ""),
            "Issue": t.get("issue_text", ""),
            "Category": t.get("category", ""),
            "Subcategory": t.get("subcategory", ""),
            "Priority": t.get("priority", ""),
            "Status": t.get("status", ""),
            "Escalated": "Yes" if t.get("escalated") else "No",
            "AI Confidence": f"{t['ai_confidence']:.0%}" if t.get("ai_confidence") else "",
            "Similar Tickets Found": t.get("similar_tickets_found", 0),
            "User Feedback": t.get("user_feedback", ""),
            "Created At": t.get("created_at", ""),
            "Closed At": t.get("closed_at", ""),
        })
    if all_rows:
        csv_data = pd.DataFrame(all_rows).to_csv(index=False)
        st.download_button(
            label="⬇️ Download All Tickets as CSV",
            data=csv_data,
            file_name=f"sap_mm_tickets_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
            mime="text/csv",
        )

    st.stop()


# ════════════════════════════════════════════════════════════════════════════
# PAGE: ALL TICKETS
# ════════════════════════════════════════════════════════════════════════════
if st.session_state.page == "all_tickets":
    st.markdown(
        '<div class="sap-header"><h1>📋 All Support Tickets</h1>'
        '<p>View and manage all submitted support tickets</p></div>',
        unsafe_allow_html=True
    )

    from utils.database import get_all_tickets
    tickets = get_all_tickets()

    if not tickets:
        st.info("No tickets yet. Submit your first ticket!")
        st.stop()

    total  = len(tickets)
    open_t = sum(1 for t in tickets if t["status"] == "Open")
    closed = sum(1 for t in tickets if t["status"] == "Closed")
    esc    = sum(1 for t in tickets if t["escalated"])

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total", total)
    c2.metric("Open", open_t)
    c3.metric("Closed", closed)
    c4.metric("Escalated", esc)
    st.markdown("---")

    col_f1, col_f2, col_f3 = st.columns([1, 1, 2])
    with col_f1:
        status_filter = st.selectbox("Status", ["All", "Open", "Closed"])
    with col_f2:
        esc_filter = st.selectbox("Escalation", ["All", "Escalated Only", "Not Escalated"])
    with col_f3:
        search_q = st.text_input("🔍 Search tickets", placeholder="keyword in issue text…")

    for ticket in tickets:
        # Apply filters
        if status_filter != "All" and ticket["status"] != status_filter:
            continue
        if esc_filter == "Escalated Only" and not ticket["escalated"]:
            continue
        if esc_filter == "Not Escalated" and ticket["escalated"]:
            continue
        if search_q and search_q.lower() not in (ticket["issue_text"] or "").lower():
            continue

        esc_tag = " 🚨" if ticket["escalated"] else ""
        status_icon = "✅" if ticket["status"] == "Closed" else "🔵"

        with st.expander(
            f"{status_icon} **{ticket['ticket_number']}** — "
            f"{ticket.get('category') or 'Unclassified'} / {ticket.get('subcategory') or ''}"
            f" | {ticket['status']}{esc_tag}  |  {fmt_time(ticket.get('created_at'))}"
        ):
            cols = st.columns([3, 1, 1])
            issue_preview = ticket["issue_text"]
            if len(issue_preview) > 250:
                issue_preview = issue_preview[:250] + "…"
            cols[0].markdown(f"**Issue:** {issue_preview}")
            cols[1].markdown(
                f"**User:** {ticket.get('user_name','N/A')}<br>"
                f"**Priority:** {ticket.get('priority','N/A')}<br>"
                f"**Confidence:** {ticket['ai_confidence']:.0%}" if ticket.get('ai_confidence') else
                f"**User:** {ticket.get('user_name','N/A')}<br>**Priority:** {ticket.get('priority','N/A')}",
                unsafe_allow_html=True
            )
            cols[2].markdown(
                f"**Created:** {fmt_time(ticket.get('created_at'))}<br>"
                f"**Closed:** {fmt_time(ticket.get('closed_at'))}<br>"
                f"**Similar Tickets:** {ticket.get('similar_tickets_found', 0)}",
                unsafe_allow_html=True
            )

            if ticket.get("ai_response"):
                with st.expander("💡 AI Resolution"):
                    st.markdown(ticket["ai_response"])

            if ticket.get("escalation_summary"):
                with st.expander("🚨 Escalation Report"):
                    st.markdown(ticket["escalation_summary"])

            if ticket.get("ticket_summary"):
                with st.expander("📄 Ticket Summary"):
                    st.markdown(ticket["ticket_summary"])

            history = ticket.get("conversation_history", [])
            if history:
                with st.expander(f"💬 Conversation History ({len(history)} messages)"):
                    for msg in history:
                        role_icon = {"user": "👤", "ai": "🤖", "user_feedback": "✍️"}.get(msg["role"], "💬")
                        st.markdown(
                            f"**{role_icon} {msg['role'].replace('_', ' ').title()}** "
                            f"<small style='color:#aaa'>({fmt_time(msg.get('timestamp'))})</small><br>"
                            f"{msg['message']}",
                            unsafe_allow_html=True
                        )
                        st.markdown("---")

    st.stop()


# ════════════════════════════════════════════════════════════════════════════
# PAGE: NEW TICKET
# ════════════════════════════════════════════════════════════════════════════
st.markdown(
    '<div class="sap-header">'
    '<h1>🤖 SAP MM AI Ticket Resolution Assistant</h1>'
    '<p>Powered by LangGraph Multi-Agent Workflow · LLaMA 3.3 70B · FAISS RAG · '
    '100 Historical Tickets + 20 KB Articles</p>'
    '</div>',
    unsafe_allow_html=True
)

# ── IDLE: Submission form ─────────────────────────────────────────────────────
if st.session_state.workflow_phase == "idle":
    left, right = st.columns([2, 1])

    with left:
        st.markdown("### 📝 Submit a New Support Ticket")

        user_name = st.text_input("Your Name", placeholder="e.g. Rajesh Kumar", value="User")

        example_tickets = [
            "-- Select an example or type your own --",
            "Unable to create PO due to release strategy error - release code not assigned",
            "Invoice blocked in MIRO - price variance exceeds tolerance limit",
            "Vendor 100234 is blocked for purchasing - cannot create PO",
            "MRP not generating purchase requisitions for material M-100",
            "GR posting failing - batch number not provided for batch-managed material",
            "PR cannot be released - budget exceeded for cost center 10001",
            "MIRO posting failing - posting period not open for current month",
            "PO output / printout not being generated after saving",
            "Material master not found during PO creation - plant 1000",
            "Subcontracting components not being issued during GR posting",
            "Three-way match failing in invoice verification - quantity mismatch",
            "Consignment stock not visible in plant stock overview",
        ]
        selected = st.selectbox("Quick examples", example_tickets)
        default_text = "" if selected.startswith("--") else selected

        issue_text = st.text_area(
            "Describe your SAP MM issue in detail",
            value=default_text,
            height=160,
            placeholder=(
                "e.g. I cannot create a Purchase Order in ME21N. "
                "The system shows release strategy error: 'No release strategy found'. "
                "Plant 1000, Purchasing Org 1000, Doc type NB."
            )
        )

        if not st.session_state.api_key_set:
            st.warning("⚠️ Please enter your Groq API key in the sidebar to enable AI resolution.")

        faiss_path = ROOT / "data" / "faiss_store.pkl"
        if not faiss_path.exists():
            st.info("💡 Tip: Go to **Build KB Index** in the sidebar before submitting your first ticket for best AI results.")

        col_submit, _ = st.columns([1, 3])
        with col_submit:
            submit = st.button("🚀 Submit Ticket", use_container_width=True,
                               disabled=not st.session_state.api_key_set)

    with right:
        st.markdown("### 🔄 How It Works")
        steps_info = [
            ("📥", "Submit Issue", "Describe your SAP MM problem in detail"),
            ("🏷️", "Classification", "AI categorises your ticket and sets priority"),
            ("🔍", "RAG Search", "Searches 100 historical tickets + 20 KB articles"),
            ("💡", "Resolution", "AI generates step-by-step fix with TX codes"),
            ("✅", "Your Feedback", "Confirm if the issue is resolved"),
            ("🚨", "Escalation", "Routes to SAP consultant if AI couldn't resolve"),
        ]
        for icon, title, desc in steps_info:
            st.markdown(
                f'<div class="agent-card"><h4>{icon} {title}</h4><p>{desc}</p></div>',
                unsafe_allow_html=True
            )

    if submit and issue_text.strip():
        from utils.database import create_ticket, update_ticket, append_conversation
        from agents.workflow import run_initial_workflow

        with st.spinner("🤖 AI agents are processing your ticket… (Classification → RAG Search → Resolution)"):
            ticket = create_ticket(issue_text.strip(), user_name)
            append_conversation(ticket["id"], "user", issue_text.strip())

            result_state = run_initial_workflow(
                ticket_id=ticket["id"],
                ticket_number=ticket["ticket_number"],
                issue_text=issue_text.strip(),
                user_name=user_name,
            )

            ticket = update_ticket(
                ticket["id"],
                category=result_state["category"],
                subcategory=result_state["subcategory"],
                priority=result_state["priority"],
                ai_response=result_state["ai_response"],
                ai_confidence=result_state["ai_confidence"],
                similar_tickets_found=result_state["similar_ticket_count"],
            )
            append_conversation(ticket["id"], "ai", result_state["ai_response"])

            st.session_state.current_ticket = ticket
            st.session_state.current_state = result_state
            st.session_state.workflow_phase = "awaiting_feedback"

        st.rerun()


# ── AWAITING FEEDBACK ─────────────────────────────────────────────────────────
elif st.session_state.workflow_phase == "awaiting_feedback":
    ticket = st.session_state.current_ticket
    state  = st.session_state.current_state

    st.markdown(
        f"**Ticket:** `{ticket['ticket_number']}` &nbsp;|&nbsp; "
        f"**User:** {ticket['user_name']} &nbsp;|&nbsp; "
        f"**Created:** {fmt_time(ticket['created_at'])}",
        unsafe_allow_html=True
    )

    left, right = st.columns([3, 1])

    with right:
        st.markdown("### 🏷️ Classification")
        st.markdown(
            f'<div class="agent-card"><h4>Category</h4>'
            f'<p>{state["category"]}</p></div>',
            unsafe_allow_html=True
        )
        st.markdown(
            f'<div class="agent-card"><h4>Subcategory</h4>'
            f'<p>{state["subcategory"]}</p></div>',
            unsafe_allow_html=True
        )
        st.markdown(
            f'<div class="agent-card"><h4>Priority</h4>'
            f'<p>{priority_badge(state["priority"])}</p></div>',
            unsafe_allow_html=True
        )
        if state.get("classification_reasoning"):
            st.markdown(
                f'<div class="agent-card"><h4>AI Reasoning</h4>'
                f'<p><em>{state["classification_reasoning"]}</em></p></div>',
                unsafe_allow_html=True
            )

        st.markdown("### 📊 AI Confidence")
        st.markdown(conf_bar(state["ai_confidence"]), unsafe_allow_html=True)

        st.markdown("### 🔍 Knowledge Retrieval")
        st.metric("Similar Tickets Found", state["similar_ticket_count"])
        st.metric("Total Sources Checked", len(state["retrieved_docs"]))

    with left:
        st.markdown("### 💬 Your Issue")
        st.markdown(
            f'<div class="agent-card"><p>{ticket["issue_text"]}</p></div>',
            unsafe_allow_html=True
        )

        st.markdown("### 💡 AI Resolution")
        # Render markdown in the resolution
        st.markdown(
            f'<div class="resolution-box">'
            + state["ai_response"].replace("\n", "<br>") +
            '</div>',
            unsafe_allow_html=True
        )

        if state["retrieved_docs"]:
            with st.expander(f"🗂️ View {len(state['retrieved_docs'])} Retrieved Sources"):
                for i, doc in enumerate(state["retrieved_docs"], 1):
                    src = "📄 KB Article" if doc["source"] == "knowledge_base" else "🎫 Historical Ticket"
                    label = doc.get("title") or doc.get("ticket_id", "")
                    sim = doc.get("similarity", 0)
                    st.markdown(
                        f'<div class="agent-card">'
                        f'<h4>{i}. {src} — {label} '
                        f'<small style="color:#888;font-weight:400">(similarity: {sim:.2f})</small></h4>'
                        f'<p>{doc["text"][:350]}…</p>'
                        f'</div>',
                        unsafe_allow_html=True
                    )

        st.markdown("---")
        st.markdown("### ✅ Did this resolve your issue?")
        st.markdown(
            "Please provide feedback so the AI can learn and route your ticket appropriately. "
            "If resolved, the ticket will be closed automatically. "
            "If not, it will be escalated to an SAP MM consultant with a full report."
        )

        feedback_text = st.text_area(
            "Your feedback (optional — add any details)",
            placeholder="e.g. Yes, worked perfectly! / No, still seeing the same error at step 3",
            height=80,
            key="feedback_input"
        )

        col_yes, col_no, _ = st.columns([1, 1, 2])
        with col_yes:
            yes_btn = st.button("✅ Yes, Resolved!", use_container_width=True)
        with col_no:
            no_btn = st.button("❌ No, Need Help", use_container_width=True)

    if yes_btn or no_btn:
        from utils.database import update_ticket, append_conversation
        from agents.workflow import run_post_feedback_workflow

        if yes_btn:
            feedback = feedback_text.strip() if feedback_text.strip() else "yes"
        else:
            feedback = feedback_text.strip() if feedback_text.strip() else "no"

        append_conversation(ticket["id"], "user_feedback", feedback)

        with st.spinner("🤖 Processing feedback — running Feedback → Escalation/Close → Summary agents…"):
            final_state = run_post_feedback_workflow(state, feedback)

            new_status = "Closed" if final_state["next_step"] == "close" else "Open"
            ticket = update_ticket(
                ticket["id"],
                user_feedback=feedback,
                escalated=int(final_state["escalated"]),
                escalation_summary=final_state.get("escalation_summary", ""),
                ticket_summary=final_state.get("ticket_summary", ""),
                status=new_status,
                closed_at=datetime.now().isoformat() if new_status == "Closed" else None,
            )

        st.session_state.current_state = final_state
        st.session_state.current_ticket = ticket
        st.session_state.workflow_phase = "closed" if new_status == "Closed" else "escalated"
        st.rerun()


# ── CLOSED ────────────────────────────────────────────────────────────────────
elif st.session_state.workflow_phase == "closed":
    ticket = st.session_state.current_ticket
    state  = st.session_state.current_state

    st.success(f"🎉 Ticket **{ticket['ticket_number']}** has been resolved and closed!")

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Category", ticket.get("category", "N/A"))
    col2.metric("Subcategory", ticket.get("subcategory", "N/A"))
    col3.metric("AI Confidence", f"{ticket['ai_confidence']:.0%}" if ticket.get('ai_confidence') else "N/A")
    col4.metric("Similar Tickets Used", ticket.get("similar_tickets_found", 0))

    st.markdown("---")

    if state.get("ticket_summary"):
        st.markdown("### 📄 Ticket Summary")
        st.markdown(
            f'<div class="closed-box">'
            f'<strong>✅ Resolution Confirmed</strong><br><br>'
            f'{state["ticket_summary"]}'
            f'</div>',
            unsafe_allow_html=True
        )

    with st.expander("💡 View AI Resolution Provided"):
        st.markdown(state.get("ai_response", ""))

    st.markdown("---")
    col_a, col_b = st.columns(2)
    with col_a:
        if st.button("📝 Submit Another Ticket", use_container_width=True):
            st.session_state.workflow_phase = "idle"
            st.session_state.current_ticket = None
            st.session_state.current_state = None
            st.rerun()
    with col_b:
        if st.button("📊 View Analytics", use_container_width=True):
            st.session_state.page = "analytics"
            st.session_state.workflow_phase = "idle"
            st.rerun()


# ── ESCALATED ─────────────────────────────────────────────────────────────────
elif st.session_state.workflow_phase == "escalated":
    ticket = st.session_state.current_ticket
    state  = st.session_state.current_state

    st.warning(f"🚨 Ticket **{ticket['ticket_number']}** has been escalated to an SAP MM consultant.")

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Ticket #", ticket["ticket_number"])
    col2.metric("AI Confidence", f"{ticket['ai_confidence']:.0%}" if ticket.get('ai_confidence') else "N/A")
    col3.metric("Similar Tickets Checked", ticket.get("similar_tickets_found", 0))
    col4.metric("Priority", ticket.get("priority", "N/A"))

    st.markdown("---")

    left, right = st.columns([3, 1])

    with left:
        st.markdown("### 📋 Escalation Report for SAP MM Consultant")
        st.markdown(
            f'<div class="escalation-box">'
            + (state.get("escalation_summary", "")).replace("\n", "<br>") +
            '</div>',
            unsafe_allow_html=True
        )

        if state.get("ticket_summary"):
            st.markdown("### 📄 Ticket Summary")
            st.markdown(state["ticket_summary"])

    with right:
        st.markdown("### ⏭️ What Happens Next")
        st.markdown(
            '<div class="agent-card">'
            '<h4>Consultant Handoff</h4>'
            '<p>'
            '📧 Escalation report sent to consultant<br>'
            '⏱ Expected response: 2–4 hours<br>'
            '📱 You will be notified via email<br>'
            '🔍 Consultant has full conversation history<br>'
            '📊 AI confidence: ' + f"{ticket['ai_confidence']:.0%}" + '<br>'
            '🎫 Similar cases referenced: ' + str(ticket.get('similar_tickets_found', 0)) +
            '</p></div>',
            unsafe_allow_html=True
        )

        with st.expander("💡 View AI Resolution Attempted"):
            st.markdown(state.get("ai_response", ""))

    st.markdown("---")
    col_a, col_b = st.columns(2)
    with col_a:
        if st.button("📝 Submit Another Ticket", use_container_width=True):
            st.session_state.workflow_phase = "idle"
            st.session_state.current_ticket = None
            st.session_state.current_state = None
            st.rerun()
    with col_b:
        if st.button("📋 View All Tickets", use_container_width=True):
            st.session_state.page = "all_tickets"
            st.session_state.workflow_phase = "idle"
            st.rerun()
