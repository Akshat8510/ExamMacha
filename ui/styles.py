"""ui/styles.py — global CSS injected once at application startup.

The CSS string is defined here as a module-level constant so it can be
tested for well-formedness independently of the running Streamlit server,
and so app.py stays free of multi-hundred-line string literals.
"""

import streamlit as st

# ---------------------------------------------------------------------------
# CSS
# ---------------------------------------------------------------------------

GLOBAL_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Syne:wght@400;600;700;800&family=DM+Sans:ital,wght@0,300;0,400;0,500;1,300&display=swap');

/* ── Root Variables ── */
:root {
    --bg-base:       #080c14;
    --bg-surface:    #0d1117;
    --bg-elevated:   #161b22;
    --bg-card:       #1c2230;
    --border:        #21262d;
    --border-focus:  #3b82f6;
    --text-primary:  #e6edf3;
    --text-secondary:#8b949e;
    --text-muted:    #484f58;
    --accent-blue:   #3b82f6;
    --accent-purple: #a78bfa;
    --accent-green:  #22c55e;
    --accent-amber:  #f59e0b;
    --accent-red:    #ef4444;
    --accent-cyan:   #06b6d4;
    --glow-blue:     rgba(59,130,246,0.15);
    --glow-purple:   rgba(167,139,250,0.12);
}

/* ── Base ── */
.stApp {
    background: var(--bg-base) !important;
    font-family: 'DM Sans', sans-serif !important;
    color: var(--text-primary) !important;
}

.stApp::before {
    content: '';
    position: fixed; inset: 0;
    background-image:
        linear-gradient(rgba(59,130,246,0.03) 1px, transparent 1px),
        linear-gradient(90deg, rgba(59,130,246,0.03) 1px, transparent 1px);
    background-size: 40px 40px;
    pointer-events: none; z-index: 0;
}

/* ── Sidebar ── */
[data-testid="stSidebar"] {
    background: var(--bg-surface) !important;
    border-right: 1px solid var(--border) !important;
}
[data-testid="stSidebar"] * { font-family: 'DM Sans', sans-serif !important; }

/* ── Typography ── */
h1, h2, h3, h4 {
    font-family: 'Syne', sans-serif !important;
    color: var(--text-primary) !important;
    letter-spacing: -0.02em;
}

/* ── Buttons ── */
.stButton > button {
    background: var(--bg-elevated) !important;
    color: var(--text-primary) !important;
    border: 1px solid var(--border) !important;
    border-radius: 8px !important;
    font-family: 'Syne', sans-serif !important;
    font-weight: 600 !important;
    font-size: 13px !important;
    letter-spacing: 0.02em !important;
    padding: 10px 18px !important;
    transition: all 0.2s ease !important;
    width: 100%;
}
.stButton > button:hover {
    background: var(--accent-blue) !important;
    border-color: var(--accent-blue) !important;
    transform: translateY(-1px) !important;
    box-shadow: 0 4px 20px var(--glow-blue) !important;
}

/* ── Chat Input ── */
.stChatInput > div {
    background: var(--bg-elevated) !important;
    border: 1px solid var(--border) !important;
    border-radius: 12px !important;
}
.stChatInput > div:focus-within {
    border-color: var(--accent-blue) !important;
    box-shadow: 0 0 0 3px var(--glow-blue) !important;
}
.stChatInput input { color: var(--text-primary) !important; font-family: 'DM Sans', sans-serif !important; }

/* ── Chat Messages ── */
[data-testid="stChatMessage"] { background: transparent !important; border: none !important; padding: 4px 0 !important; }

/* ── File Uploader ── */
[data-testid="stFileUploader"] {
    background: var(--bg-elevated) !important;
    border: 1px dashed var(--border-focus) !important;
    border-radius: 10px !important;
    padding: 10px !important;
}

/* ── Radio / Toggle ── */
.stRadio [data-testid="stMarkdownContainer"] p { color: var(--text-secondary) !important; font-size: 13px !important; }
.stToggle p { color: var(--text-secondary) !important; font-size: 13px !important; }

/* ── Expander ── */
[data-testid="stExpander"] {
    background: var(--bg-elevated) !important;
    border: 1px solid var(--border) !important;
    border-radius: 10px !important;
}
[data-testid="stExpander"] summary { font-family: 'Syne', sans-serif !important; font-weight: 600 !important; color: var(--text-primary) !important; }

/* ── Scrollbar ── */
::-webkit-scrollbar { width: 5px; height: 5px; }
::-webkit-scrollbar-track { background: var(--bg-surface); }
::-webkit-scrollbar-thumb { background: var(--border); border-radius: 10px; }
::-webkit-scrollbar-thumb:hover { background: var(--text-muted); }

/* ── Misc ── */
.stSpinner > div { border-top-color: var(--accent-blue) !important; }
.stAlert { border-radius: 10px !important; }
[data-testid="stVerticalBlock"] { gap: 0.4rem; }

/* ── Custom component classes ── */
.sidebar-logo { text-align: center; padding: 20px 0 12px; border-bottom: 1px solid var(--border); margin-bottom: 16px; }
.sidebar-logo .logo-text { font-family: 'Syne', sans-serif; font-size: 22px; font-weight: 800; background: linear-gradient(135deg, #3b82f6, #a78bfa); -webkit-background-clip: text; -webkit-text-fill-color: transparent; letter-spacing: -0.02em; }
.sidebar-logo .logo-sub { font-size: 11px; color: var(--text-muted); letter-spacing: 2px; text-transform: uppercase; margin-top: 2px; }
.section-label { font-family: 'Syne', sans-serif; font-size: 11px; font-weight: 700; letter-spacing: 2px; text-transform: uppercase; color: var(--text-muted); margin-bottom: 8px; margin-top: 16px; }
.welcome-card { background: linear-gradient(135deg, #0d1b35, #130d2e); border: 1px solid #1e3a5f; border-radius: 14px; padding: 24px 28px; margin-bottom: 20px; position: relative; overflow: hidden; }
.welcome-card::before { content: ''; position: absolute; top: -50%; right: -20%; width: 300px; height: 300px; background: radial-gradient(circle, rgba(59,130,246,0.08) 0%, transparent 70%); pointer-events: none; }
.studio-header { font-family: 'Syne', sans-serif; font-size: 22px; font-weight: 800; color: var(--text-primary); letter-spacing: -0.03em; margin-bottom: 16px; }
.tool-description { background: var(--bg-elevated); border: 1px solid var(--border); border-radius: 8px; padding: 10px 14px; font-size: 12px; color: var(--text-secondary); margin-top: -4px; margin-bottom: 12px; line-height: 1.5; }
.status-pill { display: inline-flex; align-items: center; gap: 6px; background: var(--bg-elevated); border: 1px solid var(--border); border-radius: 20px; padding: 4px 12px; font-size: 12px; color: var(--text-secondary); }
.status-dot { width: 7px; height: 7px; border-radius: 50%; background: var(--accent-green); animation: pulse-dot 2s infinite; }
@keyframes pulse-dot { 0%, 100% { opacity: 1; } 50% { opacity: 0.4; } }
.web-indicator { background: #0d1f35; border: 1px solid #1e3a5f; border-radius: 8px; padding: 8px 14px; font-size: 12px; color: #60a5fa; margin-bottom: 10px; display: flex; align-items: center; gap: 8px; }

/* ── Hide Streamlit chrome ── */
#MainMenu { visibility: hidden; }
footer    { visibility: hidden; }
header    { visibility: hidden; }
</style>
"""


def inject_styles() -> None:
    """Inject the global CSS into the Streamlit page (call once at startup)."""
    st.markdown(GLOBAL_CSS, unsafe_allow_html=True)
