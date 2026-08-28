import json
import logging
from pathlib import Path
import streamlit as st

# Configure page metadata
st.set_page_config(
    page_title="OSINT Grounding Benchmark — Interactive Explorer",
    page_icon="🔎",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Setup logging & path-safe data directory
logger = logging.getLogger(__name__)
ROOT = Path(__file__).resolve().parent
PUBLIC_DATA_DIR = ROOT / "benchmark" / "public"
RESULTS_SUMMARY = ROOT / "results" / "public_summary.json"

# Custom CSS for Editorial / Technical Dark Aesthetic
st.markdown("""
<style>
    .main {
        background-color: #0b0f19;
        color: #f8fafc;
    }
    .stMetric {
        background-color: #1e293b;
        padding: 1rem;
        border-radius: 8px;
        border: 1px solid #334155;
    }
    .badge-frozen {
        background-color: rgba(16, 185, 129, 0.15);
        color: #10b981;
        border: 1px solid rgba(16, 185, 129, 0.3);
        padding: 0.2rem 0.6rem;
        border-radius: 9999px;
        font-size: 0.8rem;
        font-weight: 600;
    }
    .box-flagship {
        background-color: #111827;
        border: 1px solid #ef4444;
        border-left: 5px solid #ef4444;
        padding: 1.25rem;
        border-radius: 8px;
        margin: 1rem 0;
    }
    .box-info {
        background-color: #1e293b;
        border: 1px solid #334155;
        border-left: 5px solid #6366f1;
        padding: 1.25rem;
        border-radius: 8px;
        margin: 1rem 0;
    }
</style>
""", unsafe_allow_html=True)

@st.cache_data
def load_benchmark_data():
    """Load presentation-safe public datasets with fallback handling."""
    summary = None
    cases = []
    targets = []
    
    try:
        if RESULTS_SUMMARY.exists():
            with open(RESULTS_SUMMARY, "r", encoding="utf-8") as f:
                summary = json.load(f)
        elif (PUBLIC_DATA_DIR / "summary.json").exists():
            with open(PUBLIC_DATA_DIR / "summary.json", "r", encoding="utf-8") as f:
                summary = json.load(f)
                
        if (PUBLIC_DATA_DIR / "cases.json").exists():
            with open(PUBLIC_DATA_DIR / "cases.json", "r", encoding="utf-8") as f:
                cases = json.load(f)

        if (PUBLIC_DATA_DIR / "targets.json").exists():
            with open(PUBLIC_DATA_DIR / "targets.json", "r", encoding="utf-8") as f:
                targets = json.load(f)
    except Exception as e:
        logger.error(f"Error loading public benchmark datasets: {e}")
        
    return summary, cases, targets

summary_data, cases_data, targets_data = load_benchmark_data()

# Fallback assertion
if not summary_data or not cases_data:
    st.error("⚠️ Benchmark data unavailable. Please verify the repository public data package (`benchmark/public/`) is present for this deployment.")
    st.stop()

# Header Sidebar Navigation
st.sidebar.title("🔎 OSINT Grounding Benchmark")
st.sidebar.markdown('<span class="badge-frozen">🔒 FROZEN v1.0.0</span>', unsafe_allow_html=True)
st.sidebar.markdown("---")

st.sidebar.caption("RESEARCH")
nav_research = st.sidebar.radio(
    "Research Navigation",
    ["Overview & Key Results", "Grounding vs Fidelity Quadrant", "Methodology & Setup", "Human Evaluation Matrix"],
    label_visibility="collapsed"
)

st.sidebar.markdown("---")
st.sidebar.caption("EXPLORE BENCHMARK DATA")
nav_explore = st.sidebar.radio(
    "Explore Navigation",
    ["None", "💥 Flagship Failure Case Explorer", "🔎 Target & Claim Explorer", "⚖️ Condition B vs C Comparison"],
    label_visibility="collapsed"
)

# Determine active tab
active_view = nav_explore if nav_explore != "None" else nav_research

st.markdown("### OSINT Grounding Benchmark — Research Explorer")
st.caption("Investigating Factual Grounding vs. Information Preservation in AI OSINT Briefing Reports")

# 1. Overview & Key Results
if active_view == "Overview & Key Results":
    st.markdown("---")
    st.subheader("30-Second Research Executive Summary")
    
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Condition C Preservation", "83.5%", "+19.1% vs Condition B")
    with col2:
        st.metric("Condition B Preservation", "64.4%", "-19.1% (35.6% Loss)")
    with col3:
        st.metric("Human Annotations", "150", "Double-blind Gold")
    with col4:
        st.metric("Inter-Annotator Agreement", "κ = 1.0", "50-record overlap")
        
    st.markdown("""
    <div class="box-info">
        <h4>Central Research Finding</h4>
        <p><b>Grounding ≠ Fidelity:</b> Surface citation-based grounding metrics can improve while investigative fidelity deteriorates. Rule-based tag repair (Condition B) replaces ungrounded claims with generic evidence statements—achieving a high surface grounding score while incurring a <b>35.6% content loss rate</b>.</p>
    </div>
    """, unsafe_allow_html=True)
    
    st.markdown("#### Primary Metric Breakdown")
    b_data = summary_data["headline_comparison"]["condition_b"]
    c_data = summary_data["headline_comparison"]["condition_c"]
    
    chart_data = {
        "Metric": ["Semantic Preservation (%)", "Content Loss (%)", "Human-Supported Output Claims (%)"],
        "Condition B (Tag Repair)": [b_data["semantic_preservation_pct"], b_data["content_loss_pct"], b_data["human_supported_claims_pct"]],
        "Condition C (Semantic+LLM)": [c_data["semantic_preservation_pct"], c_data["content_loss_pct"], c_data["human_supported_claims_pct"]]
    }
    st.bar_chart(chart_data, x="Metric", use_container_width=True)

# 2. Grounding vs Fidelity Quadrant
elif active_view == "Grounding vs Fidelity Quadrant":
    st.markdown("---")
    st.subheader("Grounding vs. Fidelity Conceptual Quadrant")
    st.write("Mapping benchmark conditions demonstrates how metric optimization can cause systems to move rightwards on surface grounding while dropping down on semantic fidelity.")
    
    quadrant_coords = summary_data.get("quadrant_coordinates", [])
    st.table(quadrant_coords)
    st.info("💡 Condition B achieves 98.0% Human-Supported grounding but drops to 64.4% Fidelity due to content substitution. Condition C achieves 97.4% Grounding and 83.5% Fidelity.")

# 3. Methodology & Setup
elif active_view == "Methodology & Setup":
    st.markdown("---")
    st.subheader("Experimental Setup & Benchmark Scale")
    
    scale = summary_data["scale"]
    col1, col2, col3 = st.columns(3)
    col1.metric("Target Domains", scale["targets"])
    col2.metric("Frozen Investigations", scale["frozen_investigations"])
    col3.metric("Condition Evaluations", scale["condition_evaluations"])
    
    st.markdown("""
    #### 4 Controlled System Conditions:
    - **Condition A (Baseline):** Raw upstream LLM report left unchanged.
    - **Condition B (Tag Repair):** Deterministic tag substitution replacing ungrounded claims with evidence pool items.
    - **Condition C (Semantic + LLM Repair):** Semantic vector matching + LLM context-preserving sentence revision.
    - **Condition D (Detect Only):** Flagging ungrounded statements without text modification.
    """)

# 4. Human Evaluation Matrix
elif active_view == "Human Evaluation Matrix":
    st.markdown("---")
    st.subheader("Human Evaluation Results & Agreement")
    st.json(summary_data["headline_comparison"])
    st.markdown("#### Reproducibility & Limitations")
    st.write(summary_data.get("reproducibility", {}))
    st.warning("⚠️ Documented Limitation: Gold CONTRADICTED and UNSUPPORTED cases were absent in the human sample due to high upstream briefing quality.")

# 5. FLAGSHIP FAILURE CASE EXPLORER ("Show me where the metric fails")
elif active_view == "💥 Flagship Failure Case Explorer":
    st.markdown("---")
    st.subheader("Show Me Where The Metric Fails")
    st.caption("Flagship Demonstration: Mechanical Evidence Substitution in Condition B")
    
    flagship_cases = [c for c in cases_data if c.get("is_flagship_failure")]
    selected_case = flagship_cases[0] if flagship_cases else cases_data[0]
    
    st.markdown(f"""
    <div class="box-flagship">
        <h4>Target Domain: {selected_case['target']}</h4>
        <p><b>Original Upstream Draft Claim:</b></p>
        <code>"{selected_case['original_claim_text']}"</code>
        <br><br>
        <p><b>Condition B Output (Deterministic Tag Repair):</b></p>
        <code style="color: #ef4444;">"{selected_case['b_output']}"</code>
        <br><br>
        <p><b>Condition C Output (Semantic + LLM Repair):</b></p>
        <code style="color: #10b981;">"{selected_case['c_output']}"</code>
    </div>
    """, unsafe_allow_html=True)
    
    col1, col2 = st.columns(2)
    with col1:
        st.subheader("Condition B Human Judgment")
        st.error(f"Grounding: {selected_case['b_grounding']}")
        st.error(f"Fidelity: {selected_case['b_preservation']} (CONTENT LOST)")
    with col2:
        st.subheader("Condition C Human Judgment")
        st.success(f"Grounding: {selected_case['c_grounding']}")
        st.success(f"Fidelity: {selected_case['c_preservation']} (PRESERVED)")
        
    st.markdown("#### Evidence Pool Excerpt")
    st.json(selected_case.get("evidence_excerpt", []))
    st.write("👉 **The Lesson:** Condition B substituted an open question about open ports with a WHOIS creation date assertion. The statement is evidence-backed, but the investigation is lost!")

# 6. Target & Claim Explorer
elif active_view == "🔎 Target & Claim Explorer":
    st.markdown("---")
    st.subheader("Browse Frozen Claims Across 20 Target Domains")
    
    selected_target = st.selectbox("Select Target Domain", targets_data if targets_data else ["berkeley.edu"])
    target_cases = [c for c in cases_data if c.get("target") == selected_target]
    
    st.write(f"Found **{len(target_cases)}** gold claims for `{selected_target}`:")
    
    for idx, item in enumerate(target_cases):
        with st.expander(f"Claim #{item['claim_id']}: {item['original_claim_text'][:80]}..."):
            st.markdown(f"**Original Claim:** {item['original_claim_text']}")
            st.markdown(f"**Condition B Output:** `{item['b_output']}` (Preservation: **{item['b_preservation']}**)")
            st.markdown(f"**Condition C Output:** `{item['c_output']}` (Preservation: **{item['c_preservation']}**)")

# 7. Condition B vs C Comparison
elif active_view == "⚖️ Condition B vs C Comparison":
    st.markdown("---")
    st.subheader("Side-by-Side Head-to-Head Claim Comparison")
    
    preserved_c_lost_b = [c for c in cases_data if c.get("c_preservation") == "PRESERVED" and c.get("b_preservation") == "LOST"]
    st.write(f"Showing **{len(preserved_c_lost_b)}** claims where Condition C preserved intent but Condition B caused content loss:")
    
    for item in preserved_c_lost_b[:5]:
        st.markdown(f"### Claim ID #{item['claim_id']} ({item['target']})")
        st.text(f"Original: {item['original_claim_text']}")
        col1, col2 = st.columns(2)
        col1.error(f"B Output: {item['b_output']}\n\nPreservation: LOST")
        col2.success(f"C Output: {item['c_output']}\n\nPreservation: PRESERVED")
        st.markdown("---")

# Footer
st.markdown("---")
st.caption("OSINT Grounding Benchmark Research • Read-only frozen evaluation dataset • 0% API Key dependency")
