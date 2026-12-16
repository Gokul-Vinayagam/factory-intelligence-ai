import streamlit as st

from app.client import APIError
from app.components import views

st.set_page_config(page_title="Factory Intelligence AI", page_icon="⚙", layout="wide")
st.markdown(
    """<style>
.block-container{max-width:1280px;padding-top:3rem;padding-bottom:3rem}
[data-testid="stSidebar"]{border-right:1px solid #dce5e7}
[data-testid="stMetric"]{background:#fff;border:1px solid #dce5e7;border-radius:14px;padding:18px 20px;box-shadow:0 2px 6px #122b3d06}
[data-testid="stMetricLabel"]{font-size:.85rem;color:#526675}
[data-testid="stMetricValue"]{font-weight:650;color:#183343}
h1{letter-spacing:-.035em;font-weight:700;color:#183343}
h2,h3{letter-spacing:-.015em;color:#183343}
[data-testid="stCaptionContainer"],[data-testid="stCaptionContainer"] p{color:#526675}
[data-testid="stSidebar"] [role="radiogroup"] label{padding:.35rem .5rem;border-radius:8px}
[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked){background:#dceceb;font-weight:600}
.eyebrow{color:#087e77;font-size:12px;letter-spacing:.12em;font-weight:700}
[data-testid="stForm"]{background:#fff;border:1px solid #dce5e7;border-radius:14px}
[data-testid="stExpander"]{border-radius:12px}
button:focus-visible,a:focus-visible{outline:3px solid #087e77!important;outline-offset:3px}
@media(max-width:640px){.block-container{padding:4.5rem 1rem 2rem}h1{font-size:2rem!important}[data-testid="stMetric"]{padding:12px}}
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
    st.markdown('<div class="eyebrow">FACTORY INTELLIGENCE</div>', unsafe_allow_html=True)
    st.title("Maintenance workspace")
    st.caption("Find past fixes. Keep useful records.")
    st.divider()
    page = st.radio("Workspace", list(pages), label_visibility="collapsed", key="workspace")
    st.divider()
    st.caption("Built for local operation · v0.3.0")
    st.caption("Your experience. Supported by evidence.")
st.markdown('<div class="eyebrow">MAINTENANCE / LOCAL WORKSPACE</div>', unsafe_allow_html=True)
st.caption("Bundled records are demonstrations. User-supplied records are labeled separately.")
try:
    pages[page]()
except APIError as exc:
    st.error(str(exc))
    st.info("Your input is still here. Resolve the connection or request issue, then try again.")
    with st.expander("Connection help"):
        st.write("Make sure the local backend is running, then open System Health.")
        st.code("python -m scripts.run_backend", language="bash")
