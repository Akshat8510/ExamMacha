"""ui/studio_panel.py — studio column rendering (flashcards, quiz, mind map).

Responsibilities
----------------
- Accept the sidebar state and the active RAG chain.
- Render the three studio tool sections with generate buttons.
- Display generated tool output stored in session_state.
- Show an empty-state placeholder when no documents are loaded.

No document loading, embedding, or LLM initialisation logic lives here.
"""

import os

import streamlit as st

from core.rag import get_rag_chain
from features.flashcards import display_flashcards, generate_flashcards
from features.mindmap import generate_mindmap, render_mindmap_fullscreen
from features.quiz import display_quiz, generate_quiz


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

def render_studio_panel(uploaded_files: list, help_me_mode: bool) -> None:
    """Render the full studio column.

    Parameters
    ----------
    uploaded_files:
        List of Streamlit ``UploadedFile`` objects from the sidebar.
    help_me_mode:
        Whether the PrepHelp structured-answer toggle is on.
    """
    st.markdown('<div class="studio-header">🎨 Studio</div>', unsafe_allow_html=True)

    if uploaded_files and "vectorstore" in st.session_state:
        # Reuse the chain built by the chat panel this rerun if available,
        # otherwise build it now (Studio-Focus layout skips the chat panel).
        rag_chain = st.session_state.get("_active_rag_chain") or get_rag_chain(
            st.session_state.vectorstore,
            os.getenv("GROQ_API_KEY"),
            help_me_mode=help_me_mode,
        )

        _render_flashcard_section(rag_chain)
        st.markdown("<br>", unsafe_allow_html=True)
        _render_quiz_section(rag_chain)
        st.markdown("<br>", unsafe_allow_html=True)
        _render_mindmap_section(rag_chain)
    else:
        _render_empty_state()


# ---------------------------------------------------------------------------
# Internal section renderers
# ---------------------------------------------------------------------------

def _render_flashcard_section(rag_chain) -> None:
    st.markdown('<div class="section-label">Flashcards</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="tool-description">🗂️ Generate flip-cards for key terms with exam tips built in.</div>',
        unsafe_allow_html=True,
    )
    if st.button("🗂️ Generate Flashcards"):
        with st.spinner("Creating revision cards..."):
            st.session_state.flash_raw = generate_flashcards(rag_chain)
            st.session_state.flipped = {}

    if "flash_raw" in st.session_state:
        with st.expander("📖 Revision Cards", expanded=True):
            display_flashcards(st.session_state.flash_raw)


def _render_quiz_section(rag_chain) -> None:
    st.markdown('<div class="section-label">Practice Quiz</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="tool-description">📝 5 exam-style MCQs with instant scoring and explanations.</div>',
        unsafe_allow_html=True,
    )
    if st.button("📝 Generate Quiz"):
        with st.spinner("Setting the exam paper..."):
            st.session_state.quiz_raw = generate_quiz(rag_chain)
            st.session_state.quiz_submitted = False
            st.session_state.quiz_answers = {}

    if "quiz_raw" in st.session_state:
        with st.expander("📋 Practice Exam", expanded=True):
            display_quiz(st.session_state.quiz_raw)


def _render_mindmap_section(rag_chain) -> None:
    st.markdown('<div class="section-label">Mind Map</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="tool-description">🧠 Visual concept map of your entire topic at a glance.</div>',
        unsafe_allow_html=True,
    )
    if st.button("🧠 Render Mind Map"):
        with st.spinner("Mapping your concepts..."):
            st.session_state.map_raw = generate_mindmap(rag_chain)

    if "map_raw" in st.session_state:
        with st.expander("🗺️ Concept Map", expanded=True):
            raw = st.session_state.map_raw
            if raw.startswith("graph") or raw.startswith("flowchart"):
                st.info("📊 Rendering as flowchart (mindmap syntax fallback)")
            render_mindmap_fullscreen(raw)
            if st.checkbox("Show Mermaid Code", key="show_mm_code"):
                st.code(raw, language="text")


def _render_empty_state() -> None:
    st.markdown(
        '<div style="background:var(--bg-elevated); border:1px dashed var(--border); '
        "border-radius:12px; padding:30px 20px; text-align:center; margin-top:20px;\">"
        '<div style="font-size:32px; margin-bottom:10px;">🛠️</div>'
        '<div style="font-family:\'Syne\',sans-serif; font-weight:700; '
        'color:#f1f5f9; margin-bottom:6px;">Studio Tools</div>'
        '<div style="color:#8b949e; font-size:13px; line-height:1.6;">'
        "Upload your study material<br>to unlock all studio tools</div></div>",
        unsafe_allow_html=True,
    )
