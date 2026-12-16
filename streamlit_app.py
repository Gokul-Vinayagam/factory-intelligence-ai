import streamlit as st

from app.client import APIError
from app.components import views

st.set_page_config(page_title="Factory Intelligence AI", page_icon="⚙", layout="wide")
st.markdown(
    """<style>.block-container{max-width:1400px;padding-top:4.5rem}
[data-testid="stSidebar"]{border-right:1px solid #203148}
[data-testid="stMetric"]{background:#111f32;border:1px solid #24364d;border-radius:12px;padding:18px}
[data-testid="stMetricLabel"]{font-size:.7rem;letter-spacing:.05em;color:#9bb0c6}
h1{letter-spacing:-.035em;font-weight:750}.eyebrow{color:#34d3bd;font-size:12px;letter-spacing:.15em;font-weight:700}
</style>""",
    unsafe_allow_html=True,
)
pages = {
    "Executive Overview": views.overview,
    "AI Breakdown Copilot": views.copilot,
    "Incident Explorer": views.explorer,
    "Log New Incident": views.log_incident,
    "Analytics": views.analytics,
    "System Health": views.health,
}
with st.sidebar:
    st.markdown('<div class="eyebrow">F / INTELLIGENCE</div>', unsafe_allow_html=True)
    st.title("Factory Intelligence AI")
    st.caption("MAINTENANCE INTELLIGENCE WORKSPACE")
    st.divider()
    page = st.radio("Workspace", list(pages), label_visibility="collapsed")
    st.divider()
    st.caption("SYNTHETIC DATA DEMO · v0.2.0")
    st.caption("Evidence first. Human judgment always.")
st.markdown(
    '<div class="eyebrow">OPERATIONS INTELLIGENCE / DEMONSTRATION</div>', unsafe_allow_html=True
)
st.caption(
    "All supplied records are SYNTHETIC. User-added records retain their source labels. Qualified personnel must validate maintenance decisions."
)
try:
    pages[page]()
except APIError as exc:
    st.error(str(exc))
    st.info("Start the backend with uvicorn backend.api.main:app --port 8000")
