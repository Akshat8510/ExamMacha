"""app.py — PrepGraph Studio application entry point.

Sole responsibilities
---------------------
1. Configure the Streamlit page (must be first).
2. Inject global CSS.
3. Validate the runtime environment (API keys).
4. Render the sidebar and read user selections.
5. Determine column widths from the selected layout mode.
6. Delegate rendering to ui.chat_panel and ui.studio_panel.

No business logic, no LLM calls, no document processing lives here.
"""

import streamlit as st

from config import configure_page, validate_environment
from ui.styles import inject_styles
from ui.sidebar import render_sidebar
from ui.chat_panel import render_chat_panel
from ui.studio_panel import render_studio_panel

# ── 1. Page configuration (must be first Streamlit call) ──────────────────
configure_page()

# ── 2. Global CSS ─────────────────────────────────────────────────────────
inject_styles()

# ── 3. Environment validation ─────────────────────────────────────────────
validate_environment()

# ── 4. Sidebar ────────────────────────────────────────────────────────────
state = render_sidebar()

# ── 5. Layout column widths ───────────────────────────────────────────────
if state.view_mode == "Dashboard":
    chat_w, studio_w = 2.2, 1.0
elif state.view_mode == "Chat Focus":
    chat_w, studio_w = 1, 0.001
else:                               # Studio Focus
    chat_w, studio_w = 0.001, 1

chat_col, studio_col = st.columns([chat_w, studio_w], gap="large")

# ── 6. Column rendering ───────────────────────────────────────────────────
with chat_col:
    if state.view_mode != "Studio Focus":
        render_chat_panel(
            uploaded_files=state.uploaded_files,
            web_enabled=state.web_enabled,
            help_me_mode=state.help_me_mode,
        )

with studio_col:
    if state.view_mode != "Chat Focus":
        render_studio_panel(
            uploaded_files=state.uploaded_files,
            help_me_mode=state.help_me_mode,
        )
