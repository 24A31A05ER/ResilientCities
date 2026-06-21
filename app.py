import streamlit as st
import time
import json
import base64
import os
from datetime import datetime
from fpdf import FPDF
import plotly.graph_objects as go

# ==========================================
# 1. PAGE CONFIG & CUSTOM CSS
# ==========================================
st.set_page_config(
    page_title="ResilientCities AI Permit System",
    page_icon="🏢",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.markdown("""
<style>
    /* Hide default Streamlit header padding */
    .block-container { padding-top: 1rem; }

    /* Hero banner */
    .hero-banner {
        background: linear-gradient(135deg, #0f2027, #203a43, #2c5364);
        color: white;
        padding: 2rem 2.5rem;
        border-radius: 16px;
        margin-bottom: 2rem;
        box-shadow: 0 8px 32px rgba(0,0,0,0.3);
    }
    .hero-banner h1 { font-size: 2.2rem; font-weight: 800; margin: 0; }
    .hero-banner p { font-size: 1rem; opacity: 0.85; margin: 0.3rem 0 0; }

    /* Step indicator */
    .step-pill {
        display: inline-block;
        background: #1a73e8;
        color: white;
        border-radius: 50px;
        padding: 4px 14px;
        font-size: 0.8rem;
        font-weight: 600;
        margin-bottom: 0.5rem;
    }

    /* Metric cards */
    .metric-card {
        background: #f8f9fa;
        border-left: 4px solid #1a73e8;
        border-radius: 8px;
        padding: 1rem 1.2rem;
        margin-bottom: 1rem;
    }
    .metric-card.danger { border-left-color: #e53935; background: #fff5f5; }
    .metric-card.success { border-left-color: #43a047; background: #f0fff4; }
    .metric-card h4 { margin: 0 0 0.2rem; font-size: 0.85rem; color: #666; }
    .metric-card p { margin: 0; font-size: 1.6rem; font-weight: 700; }

    /* Chat bubbles */
    .chat-user {
        background: #e3f2fd;
        border-radius: 12px 12px 2px 12px;
        padding: 0.6rem 1rem;
        margin: 0.3rem 0 0.3rem 3rem;
        font-size: 0.9rem;
    }
    .chat-ai {
        background: #f3e5f5;
        border-radius: 12px 12px 12px 2px;
        padding: 0.6rem 1rem;
        margin: 0.3rem 3rem 0.3rem 0;
        font-size: 0.9rem;
    }

    /* Audit log entry */
    .audit-entry {
        border: 1px solid #e0e0e0;
        border-radius: 8px;
        padding: 0.7rem 1rem;
        margin-bottom: 0.5rem;
        font-size: 0.85rem;
    }
    .audit-entry.approved { border-left: 4px solid #43a047; }
    .audit-entry.rejected { border-left: 4px solid #e53935; }

    /* Badge */
    .badge {
        display: inline-block;
        border-radius: 50px;
        padding: 2px 12px;
        font-size: 0.75rem;
        font-weight: 700;
    }
    .badge-approved { background: #e8f5e9; color: #2e7d32; }
    .badge-rejected { background: #ffebee; color: #c62828; }
</style>
""", unsafe_allow_html=True)

# ==========================================
# 2. CREDENTIALS & CONFIG
# ==========================================
WATSONX_API_KEY = "YOUR_IBM_WATSONX_API_KEY"
PROJECT_ID = "YOUR_WATSONX_PROJECT_ID"

credentials = {"url": "https://us-south.ml.cloud.ibm.com", "apikey": WATSONX_API_KEY}

LANGUAGE_MAP = {
    "English": "Respond in English.",
    "Spanish": "Responde completamente en Español.",
    "Japanese": "日本語で回答してください。",
    "Arabic": "الرجاء الرد باللغة العربية."
}

STRICT_APPROVER_PROMPT = """
You are a strict Automated Building Permit Approver specializing in seismic engineering and UN SDG 11.5 compliance.

Building Details:
{building_details}

Relevant Engineering Knowledge Base Context:
{retrieved_knowledge}

Rules:
- REJECT if: Unreinforced Masonry AND no Base Isolators
- REJECT if: >10 stories AND no Dampers
- REJECT if: Soft-story OR No Bracing

Respond with:
STATUS: [APPROVED or REJECTED]
SAFETY COMPLIANCE SCORE: [0-100%]
REASON FOR DECISION:
- [bullet points]
REQUIRED RETROFITS (IF REJECTED):
- [bullet points or "None"]
SDG 11.5 ALIGNMENT NOTE: [1-2 sentences on resilience impact]

{language_instruction}
"""

# ==========================================
# 3. SESSION STATE INIT
# ==========================================
if "audit_log" not in st.session_state:
    st.session_state.audit_log = []
if "chat_history" not in st.session_state:
    st.session_state.chat_history = []
if "last_result" not in st.session_state:
    st.session_state.last_result = None
if "wizard_step" not in st.session_state:
    st.session_state.wizard_step = 1
if "comparison_list" not in st.session_state:
    st.session_state.comparison_list = []

# ==========================================
# 4. HELPER FUNCTIONS
# ==========================================
@st.cache_data
def load_knowledge_base(path="rag_knowledge.txt"):
    """Load and split the seismic engineering knowledge base into sections."""
    if not os.path.exists(path):
        return []
    with open(path, "r", encoding="utf-8") as f:
        text = f.read()
    raw_sections = text.split("--- SECTION")
    sections = ["SECTION" + sec.strip() for sec in raw_sections[1:]]
    return sections


def retrieve_relevant_knowledge(building_summary, material, location, top_k=2):
    """Lightweight RAG: keyword-overlap retrieval over knowledge base sections."""
    sections = load_knowledge_base()
    if not sections:
        return "No additional knowledge base context available."

    query_terms = set((building_summary + " " + material + " " + location).lower().split())

    scored = []
    for sec in sections:
        sec_terms = set(sec.lower().split())
        overlap = len(query_terms & sec_terms)
        scored.append((overlap, sec))

    scored.sort(key=lambda x: x[0], reverse=True)
    top_sections = [sec for score, sec in scored[:top_k] if score > 0]

    if not top_sections:
        top_sections = [scored[0][1]]  # fallback if nothing overlapped

    return "\n\n".join(top_sections)


def run_compliance_check(material, stories, foundation, bracing, dampers):
    """Core rule engine — returns (approved, score, reasons, retrofits)"""
    is_approved = True
    reasons = []
    retrofits = []
    score = 100

    if material == "Unreinforced Masonry/Brick" and "Base Isolators" not in foundation:
        is_approved = False
        reasons.append("**Condition 1 FAIL:** Unreinforced masonry lacks ductility without active base isolation.")
        retrofits.append("Wrap masonry walls with FRP composites and install rubber/lead base isolators.")
        score -= 40

    if stories > 10 and dampers == "None / No Dampers":
        is_approved = False
        reasons.append(f"**Condition 2 FAIL:** {stories}-story high-rise generates dangerous inertia without damping.")
        retrofits.append("Install Tuned Mass Damper (TMD) on upper floors or roof level.")
        score -= 30

    if bracing in ["No Bracing (Moment Frame Only)", "Soft-Story Configuration (Open Ground Floor)"]:
        is_approved = False
        reasons.append(f"**Condition 3 FAIL:** '{bracing}' creates lateral soft-spots — pancake collapse risk.")
        retrofits.append("Add diagonal steel X-bracing or cast reinforced concrete shear walls at ground level.")
        score -= 30

    if is_approved:
        reasons.append("All SDG 11.5 seismic safety conditions met. Structure demonstrates adequate resilience.")

    return is_approved, max(score, 0), reasons, retrofits


def make_gauge(score, approved):
    """Animated Plotly gauge chart for compliance score"""
    color = "#43a047" if approved else "#e53935"
    fig = go.Figure(go.Indicator(
        mode="gauge+number+delta",
        value=score,
        domain={"x": [0, 1], "y": [0, 1]},
        title={"text": "Safety Compliance Score", "font": {"size": 18}},
        delta={"reference": 70, "increasing": {"color": "#43a047"}, "decreasing": {"color": "#e53935"}},
        gauge={
            "axis": {"range": [0, 100], "tickwidth": 1},
            "bar": {"color": color},
            "steps": [
                {"range": [0, 40], "color": "#ffcdd2"},
                {"range": [40, 70], "color": "#fff9c4"},
                {"range": [70, 100], "color": "#e8f5e9"},
            ],
            "threshold": {
                "line": {"color": "black", "width": 3},
                "thickness": 0.85,
                "value": 70,
            },
        },
    ))
    fig.update_layout(height=280, margin=dict(t=40, b=20, l=20, r=20))
    return fig


def make_radar(material, stories, foundation, bracing, dampers):
    """Radar chart scoring across 5 dimensions"""
    dims = ["Material\nQuality", "Height\nSafety", "Foundation\nStrength", "Bracing\nAdequacy", "Vibration\nControl"]
    scores = [
        100 if material != "Unreinforced Masonry/Brick" else 30,
        max(0, 100 - (stories - 5) * 5) if stories <= 10 else (70 if dampers != "None / No Dampers" else 30),
        90 if "Base Isolators" in foundation else (70 if "Deep Piles" in foundation else 40),
        100 if "X-Braced" in bracing or "Shear Walls" in bracing else (20 if "Soft-Story" in bracing else 50),
        100 if "Tuned Mass" in dampers else (80 if "Viscous" in dampers else 10),
    ]
    fig = go.Figure(go.Scatterpolar(
        r=scores + [scores[0]],
        theta=dims + [dims[0]],
        fill="toself",
        fillcolor="rgba(26,115,232,0.2)",
        line=dict(color="#1a73e8", width=2),
        name="Building Score",
    ))
    fig.update_layout(
        polar=dict(radialaxis=dict(visible=True, range=[0, 100])),
        showlegend=False,
        height=320,
        margin=dict(t=30, b=30, l=40, r=40),
        title={"text": "Structural Dimension Radar", "font": {"size": 15}},
    )
    return fig


def sanitize_pdf_text(text):
    """Replace common Unicode characters with ASCII equivalents so the
    core Helvetica PDF font (Latin-1 only) doesn't choke on them."""
    replacements = {
        "—": "-", "–": "-", "‒": "-",
        "’": "'", "‘": "'",
        "“": '"', "”": '"',
        "…": "...",
        "•": "-",
        "→": "->",
    }
    for old, new in replacements.items():
        text = text.replace(old, new)
    # Final safety net: drop anything else outside Latin-1
    return text.encode("latin-1", "ignore").decode("latin-1")


def generate_pdf(location, is_approved, score, reasons, retrofits, building_summary):
    """Generate a downloadable PDF compliance certificate"""
    pdf = FPDF()
    pdf.add_page()
    pdf.set_margins(left=15, top=15, right=15)
    pdf.set_auto_page_break(auto=True, margin=15)

    # Title
    pdf.set_font("Helvetica", "B", 18)
    title = "BUILDING PERMIT APPROVED" if is_approved else "BUILDING PERMIT REJECTED"
    if is_approved:
        pdf.set_text_color(34, 139, 34)
    else:
        pdf.set_text_color(220, 20, 60)
    pdf.cell(0, 12, sanitize_pdf_text(title), ln=True, align="C")

    pdf.set_text_color(50, 50, 50)
    pdf.set_font("Helvetica", "", 11)
    pdf.ln(4)
    pdf.cell(0, 8, sanitize_pdf_text(f"Location: {location}"), ln=True)
    pdf.cell(0, 8, sanitize_pdf_text(f"Date: {datetime.now().strftime('%Y-%m-%d %H:%M')}"), ln=True)
    pdf.cell(0, 8, sanitize_pdf_text(f"Safety Compliance Score: {score}%"), ln=True)
    pdf.ln(4)

    # Building summary
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "Building Summary:", ln=True)
    pdf.set_font("Helvetica", "", 10)
    for line in building_summary.strip().split("\n"):
        clean = sanitize_pdf_text(line.strip().strip("-").strip())
        if clean:
            try:
                pdf.multi_cell(0, 6, clean)
            except Exception:
                pdf.cell(0, 6, clean[:80], ln=True)

    # Findings
    pdf.ln(4)
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "Findings:", ln=True)
    pdf.set_font("Helvetica", "", 10)
    for r in reasons:
        clean = sanitize_pdf_text(r.replace("**", "").replace("*", "").strip())
        if clean:
            try:
                pdf.multi_cell(0, 6, f"* {clean}")
            except Exception:
                pdf.cell(0, 6, f"* {clean[:80]}", ln=True)
            pdf.ln(1)

    # Retrofits
    if retrofits:
        pdf.ln(4)
        pdf.set_font("Helvetica", "B", 12)
        pdf.cell(0, 8, "Required Retrofits:", ln=True)
        pdf.set_font("Helvetica", "", 10)
        for r in retrofits:
            clean = sanitize_pdf_text(r.replace("**", "").replace("*", "").strip())
            if clean:
                try:
                    pdf.multi_cell(0, 6, f"* {clean}")
                except Exception:
                    pdf.cell(0, 6, f"* {clean[:80]}", ln=True)
                pdf.ln(1)

    # Footer
    pdf.ln(6)
    pdf.set_font("Helvetica", "I", 8)
    pdf.set_text_color(130, 130, 130)
    pdf.cell(0, 6, "Generated by ResilientCities AI -- UN SDG 11.5 Seismic Compliance System", ln=True, align="C")

    return bytes(pdf.output())


# ==========================================
# 5. SIDEBAR
# ==========================================
with st.sidebar:
    st.image("https://em-content.zobj.net/source/twitter/376/building-construction_1f3d7-fe0f.png", width=60)
    st.title("ResilientCities")
    st.caption("UN SDG 11.5 Seismic Compliance AI")

    st.divider()
    demo_mode = st.toggle("Demo Mode (no IBM key needed)", value=True)

    output_lang = st.selectbox("Output Language", list(LANGUAGE_MAP.keys()))

    st.divider()
    st.markdown("### 📋 Audit Log")
    if st.session_state.audit_log:
        for entry in reversed(st.session_state.audit_log[-5:]):
            badge = "🟢" if entry["status"] == "APPROVED" else "🔴"
            st.markdown(f"{badge} **{entry['location']}** — {entry['score']}% `{entry['time']}`")
        if st.button("Clear Log"):
            st.session_state.audit_log = []
            st.rerun()
    else:
        st.caption("No audits yet in this session.")

    st.divider()
    st.markdown("### 📊 Compare Mode")
    st.caption(f"{len(st.session_state.comparison_list)} building(s) queued")
    if st.button("View Comparison Table") and st.session_state.comparison_list:
        st.session_state.show_comparison = True


# ==========================================
# 6. HERO BANNER
# ==========================================
st.markdown("""
<div class="hero-banner">
  <h1>🏢 ResilientCities AI</h1>
  <p>Automated Seismic Permit Approval · UN SDG 11.5 Structural Resilience · Real-time AI Compliance Audit</p>
</div>
""", unsafe_allow_html=True)

# ==========================================
# 7. MULTI-STEP WIZARD FORM
# ==========================================
step = st.session_state.wizard_step
progress_val = step / 3
st.progress(progress_val, text=f"Step {step} of 3")

# ----------- STEP 1: LOCATION & MATERIAL -----------
if step == 1:
    st.markdown('<div class="step-pill">Step 1 — Location & Material</div>', unsafe_allow_html=True)
    c1, c2 = st.columns(2)
    with c1:
        location = st.text_input("Seismic Zone / City", value="San Francisco, USA")
        material = st.selectbox("Primary Structural Material", [
            "Reinforced Concrete", "Steel Frame",
            "Unreinforced Masonry/Brick", "Wood/Timber"
        ])
    with c2:
        stories = st.number_input("Total Floors", min_value=1, max_value=120, value=5)
        st.info("💡 Buildings over 10 floors require damper systems.")

    st.session_state.s1 = {"location": location, "material": material, "stories": stories}
    if st.button("Next →"):
        st.session_state.wizard_step = 2
        st.rerun()

# ----------- STEP 2: STRUCTURAL SYSTEMS -----------
elif step == 2:
    st.markdown('<div class="step-pill">Step 2 — Structural Systems</div>', unsafe_allow_html=True)
    c1, c2 = st.columns(2)
    with c1:
        foundation = st.selectbox("Foundation & Isolation", [
            "Base Isolators (Rubber/Lead Bearings)",
            "Deep Piles / Caissons",
            "Shallow Foundation / Slab-on-Grade"
        ])
        bracing = st.selectbox("Bracing System", [
            "X-Braced Steel Frames", "Shear Walls Installed",
            "No Bracing (Moment Frame Only)",
            "Soft-Story Configuration (Open Ground Floor)"
        ])
    with c2:
        dampers = st.selectbox("Vibration Control", [
            "Tuned Mass Dampers (Passive/Active)",
            "Viscous Dampers / Shock Absorbers",
            "None / No Dampers"
        ])
        uploaded_image = st.file_uploader("Upload Blueprint (optional)", type=["jpg", "jpeg", "png"])

    st.session_state.s2 = {
        "foundation": foundation, "bracing": bracing,
        "dampers": dampers, "image": uploaded_image
    }
    col_back, col_next = st.columns(2)
    with col_back:
        if st.button("← Back"):
            st.session_state.wizard_step = 1
            st.rerun()
    with col_next:
        if st.button("Next →"):
            st.session_state.wizard_step = 3
            st.rerun()

# ----------- STEP 3: REVIEW & SUBMIT -----------
elif step == 3:
    st.markdown('<div class="step-pill">Step 3 — Review & Submit</div>', unsafe_allow_html=True)

    s1 = st.session_state.get("s1", {})
    s2 = st.session_state.get("s2", {})

    st.markdown("#### 📋 Summary of Submitted Details")
    rc1, rc2 = st.columns(2)
    with rc1:
        st.markdown(f"- **Location:** {s1.get('location','—')}")
        st.markdown(f"- **Material:** {s1.get('material','—')}")
        st.markdown(f"- **Floors:** {s1.get('stories','—')}")
    with rc2:
        st.markdown(f"- **Foundation:** {s2.get('foundation','—')}")
        st.markdown(f"- **Bracing:** {s2.get('bracing','—')}")
        st.markdown(f"- **Dampers:** {s2.get('dampers','—')}")

    col_back, col_submit = st.columns(2)
    with col_back:
        if st.button("← Back"):
            st.session_state.wizard_step = 2
            st.rerun()

    with col_submit:
        run_audit = st.button("🚀 Run Compliance Audit", type="primary")

    if run_audit:
        location = s1.get("location", "Unknown")
        material = s1.get("material", "Reinforced Concrete")
        stories = s1.get("stories", 5)
        foundation = s2.get("foundation", "Shallow Foundation / Slab-on-Grade")
        bracing = s2.get("bracing", "X-Braced Steel Frames")
        dampers = s2.get("dampers", "None / No Dampers")

        building_summary = f"""
- Location: {location}
- Material: {material}
- Stories: {stories}
- Foundation: {foundation}
- Bracing: {bracing}
- Dampers: {dampers}
"""

        # ==========================================
        # 8. DEMO vs LIVE MODE
        # ==========================================
        if demo_mode:
            with st.spinner("AI running structural compliance checklist..."):
                time.sleep(1.8)
                is_approved, score, reasons, retrofits = run_compliance_check(
                    material, stories, foundation, bracing, dampers
                )
                retrofit_text = "\n".join([f"- {r}" for r in retrofits]) if retrofits else "None required."
                reason_text = "\n".join([f"- {r}" for r in reasons])
                full_response = f"""
STATUS: {"APPROVED" if is_approved else "REJECTED"}
SAFETY COMPLIANCE SCORE: {score}%

**Reason for Decision:**
{reason_text}

**Required Retrofits:**
{retrofit_text}

**SDG 11.5 Note:** {"Structure aligns with disaster-resilient urban development targets." if is_approved else "Immediate retrofits required to meet SDG 11.5 urban resilience benchmarks."}
"""

        else:
            if WATSONX_API_KEY == "YOUR_IBM_WATSONX_API_KEY":
                st.error("Update IBM credentials or enable Demo Mode.")
                st.stop()
            try:
                from ibm_watsonx_ai import APIClient
                from ibm_watsonx_ai.foundation_models import ModelInference

                client = APIClient(credentials)
                client.set.default_project(PROJECT_ID)
                model = ModelInference(
                    model_id="ibm/granite-3-0-8b-instruct",
                    params={"decoding_method": "greedy", "max_new_tokens": 700, "temperature": 0.1},
                    credentials=credentials,
                    project_id=PROJECT_ID
                )
                # Deterministic safety decision — stays authoritative & auditable
                is_approved, score, reasons, retrofits = run_compliance_check(
                    material, stories, foundation, bracing, dampers
                )

                # RAG step: retrieve relevant seismic engineering knowledge
                retrieved_knowledge = retrieve_relevant_knowledge(building_summary, material, location)

                with st.spinner("Querying IBM Granite AI model..."):
                    filled_prompt = STRICT_APPROVER_PROMPT.format(
                        building_details=building_summary,
                        retrieved_knowledge=retrieved_knowledge,
                        language_instruction=LANGUAGE_MAP[output_lang]
                    )
                    # Granite generates the grounded, human-readable explanation.
                    # The approve/reject decision itself comes from the rule engine
                    # above, so the safety outcome stays consistent and auditable.
                    full_response = model.generate_text(prompt=filled_prompt)

            except Exception as e:
                st.error(f"IBM API Error: {e}")
                st.stop()

        # ==========================================
        # 9. RESULTS DISPLAY
        # ==========================================
        st.divider()
        if is_approved:
            st.success("## 🎉 BUILDING PERMIT APPROVED")
        else:
            st.error("## ❌ BUILDING PERMIT REJECTED")

        # Gauge + Radar side by side
        gc1, gc2 = st.columns(2)
        with gc1:
            st.plotly_chart(make_gauge(score, is_approved), use_container_width=True)
        with gc2:
            st.plotly_chart(make_radar(material, stories, foundation, bracing, dampers), use_container_width=True)

        st.markdown(full_response)

        # ==========================================
        # 10. PDF EXPORT
        # ==========================================
        st.divider()
        pdf_bytes = generate_pdf(location, is_approved, score, reasons, retrofits, building_summary)
        st.download_button(
            label="📄 Download PDF Certificate",
            data=pdf_bytes,
            file_name=f"permit_{location.replace(' ','_')}_{datetime.now().strftime('%Y%m%d_%H%M')}.pdf",
            mime="application/pdf"
        )

        # Save to audit log
        st.session_state.audit_log.append({
            "location": location,
            "status": "APPROVED" if is_approved else "REJECTED",
            "score": score,
            "time": datetime.now().strftime("%H:%M"),
            "material": material,
            "stories": stories,
            "reasons": reasons,
            "retrofits": retrofits,
        })

        # Save to comparison list
        st.session_state.comparison_list.append({
            "Location": location,
            "Material": material,
            "Floors": stories,
            "Status": "✅ APPROVED" if is_approved else "❌ REJECTED",
            "Score": f"{score}%",
        })

        # Store for chat
        st.session_state.last_result = {
            "location": location, "score": score,
            "approved": is_approved, "reasons": reasons,
            "retrofits": retrofits, "building_summary": building_summary
        }
        st.session_state.chat_history = []

        # ==========================================
        # 11. FOLLOW-UP CHAT Q&A
        # ==========================================
        st.divider()
        st.subheader("💬 Ask a Follow-Up Question")
        st.caption("Ask the AI anything about this permit result, retrofits, or seismic engineering.")

        for msg in st.session_state.chat_history:
            role_class = "chat-user" if msg["role"] == "user" else "chat-ai"
            icon = "🧑" if msg["role"] == "user" else "🤖"
            st.markdown(f'<div class="{role_class}">{icon} {msg["content"]}</div>', unsafe_allow_html=True)

        follow_up = st.text_input("Your question:", placeholder="Why was my building rejected? What is FRP wrapping?")
        if st.button("Send") and follow_up:
            st.session_state.chat_history.append({"role": "user", "content": follow_up})

            context = f"""
You are a seismic engineering expert AI. A building in {st.session_state.last_result['location']} received a {st.session_state.last_result['score']}% compliance score and was {"APPROVED" if st.session_state.last_result['approved'] else "REJECTED"}.

Building details: {st.session_state.last_result['building_summary']}
Findings: {'; '.join(st.session_state.last_result['reasons'])}

The user asks: {follow_up}

Respond concisely (3-5 sentences) and helpfully. {LANGUAGE_MAP[output_lang]}
"""
            if demo_mode:
                time.sleep(0.8)
                chat_reply = f"Based on the analysis of your building in {st.session_state.last_result['location']}, here's what you need to know: {follow_up.strip('?')} relates directly to the findings — {st.session_state.last_result['reasons'][0] if st.session_state.last_result['reasons'] else 'the building met all conditions'}. Please consult a licensed structural engineer to implement any required changes."
            else:
                try:
                    chat_resp = model.generate_text(prompt=context)
                    chat_reply = chat_resp
                except Exception as e:
                    chat_reply = f"Error: {e}"

            st.session_state.chat_history.append({"role": "ai", "content": chat_reply})
            st.rerun()

        # ==========================================
        # 12. COMPARISON TABLE
        # ==========================================
        if len(st.session_state.comparison_list) > 1:
            st.divider()
            st.subheader("📊 Building Comparison Table")
            st.dataframe(
                st.session_state.comparison_list,
                use_container_width=True,
                hide_index=True
            )