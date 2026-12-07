"""ui/sidebar.py — sidebar layout and control widgets.

Renders the PrepGraph sidebar and returns the values chosen by the user.
No business logic, no LLM calls.

Returns
-------
SidebarState  (a plain dataclass-like namespace)
    view_mode:      "Dashboard" | "Chat Focus" | "Studio Focus"
    uploaded_files: list of Streamlit UploadedFile objects (may be empty)
    web_enabled:    bool — Tavily web search toggle
    help_me_mode:   bool — PrepHelp structured-answer toggle
"""

import streamlit as st


def render_sidebar():
    """Render the sidebar and return the user's current selections.

    Returns a ``types.SimpleNamespace`` with four attributes so callers
    can unpack settings with dot notation without importing a class.
    """
    import types

    with st.sidebar:
        # ── Logo ──────────────────────────────────────────────────────────
        st.markdown(
            '<div class="sidebar-logo">'
            '<div class="logo-text">PrepGraph</div>'
            '<div class="logo-sub">AI Study Studio</div>'
            "</div>",
            unsafe_allow_html=True,
        )

        # ── Layout mode ───────────────────────────────────────────────────
        st.markdown('<div class="section-label">📐 Layout</div>', unsafe_allow_html=True)
        view_mode = st.radio(
            "View",
            ["Dashboard", "Chat Focus", "Studio Focus"],
            label_visibility="collapsed",
        )

        # ── File upload ───────────────────────────────────────────────────
        st.markdown('<div class="section-label">📚 Study Material</div>', unsafe_allow_html=True)
        uploaded_files = st.file_uploader(
            "Drop PDFs or slides here",
            accept_multiple_files=True,
            type=["pdf", "pptx"],
            label_visibility="collapsed",
        )

        # ── Intelligence toggles ──────────────────────────────────────────
        st.markdown('<div class="section-label">⚙️ Intelligence</div>', unsafe_allow_html=True)
        web_enabled = st.toggle(
            "🌐 Web Search",
            help="Enable real-time web search to supplement your notes",
        )
        help_me_mode = st.toggle(
            "🆘 PrepHelp Mode",
            help="Structured exam format: Definition → Concept → Diagram → Formula → Conclusion",
        )

        if help_me_mode:
            st.markdown(
                '<div style="background:#1a0f35; border:1px solid #4c1d95; '
                'border-radius:8px; padding:10px 12px; margin-top:6px; '
                'font-size:11px; color:#c4b5fd; line-height:1.6;">'
                "<strong>📌 PrepHelp Format</strong><br>"
                "1️⃣ Definition &nbsp; 2️⃣ Concept<br>"
                "3️⃣ Diagram &nbsp; 4️⃣ Formula<br>"
                "5️⃣ Exam Conclusion</div>",
                unsafe_allow_html=True,
            )

        # ── Reset button ──────────────────────────────────────────────────
        st.markdown("<br>", unsafe_allow_html=True)
        if st.button("🗑️ Reset Everything"):
            st.session_state.clear()
            st.rerun()

        # ── Notes-loaded indicator ────────────────────────────────────────
        if "vectorstore" in st.session_state:
            st.markdown(
                '<div style="margin-top:16px;">'
                '<div class="status-pill">'
                '<div class="status-dot"></div>'
                "Notes Loaded</div></div>",
                unsafe_allow_html=True,
            )

    return types.SimpleNamespace(
        view_mode=view_mode,
        uploaded_files=uploaded_files or [],
        web_enabled=web_enabled,
        help_me_mode=help_me_mode,
    )
