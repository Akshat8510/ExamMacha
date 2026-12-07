"""ui/chat_panel.py — chat column rendering.

Responsibilities
----------------
- Accept the sidebar state (uploaded files, toggles).
- Trigger document processing and RAG chain construction via the core layer.
- Display the auto-generated document summary as a welcome message.
- Render the scrollable chat history.
- Handle chat input, optionally augmenting with web search results.
- Show the empty-state welcome card when no files are uploaded.

No document loading, embedding, or LLM initialisation logic lives here.
"""

import os

import streamlit as st

from core.ingest import process_documents
from core.rag import get_doc_summary, get_rag_chain
from services.web_search import perform_web_search


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

def render_chat_panel(uploaded_files: list, web_enabled: bool, help_me_mode: bool) -> None:
    """Render the full chat column.

    Parameters
    ----------
    uploaded_files:
        List of Streamlit ``UploadedFile`` objects from the sidebar.
    web_enabled:
        Whether the Tavily web-search toggle is on.
    help_me_mode:
        Whether the PrepHelp structured-answer toggle is on.
    """
    _render_chat_header()

    if uploaded_files:
        _ensure_vectorstore(uploaded_files)
        if "vectorstore" not in st.session_state:
            st.stop()

        rag_chain = get_rag_chain(
            st.session_state.vectorstore,
            os.getenv("GROQ_API_KEY"),
            help_me_mode=help_me_mode,
        )
        # Share the chain with the studio panel via session_state so it is
        # never rebuilt twice in the same rerun.
        st.session_state._active_rag_chain = rag_chain

        _ensure_welcome_message(rag_chain)
        _render_chat_history_and_input(rag_chain, web_enabled)
    else:
        _render_empty_state()


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _render_chat_header() -> None:
    st.markdown(
        '<div style="display:flex; align-items:center; gap:12px; '
        "margin-bottom:20px; padding-bottom:16px; border-bottom:1px solid #21262d;\">"
        '<div style="width:42px; height:42px; '
        "background:linear-gradient(135deg,#3b82f6,#a78bfa); "
        "border-radius:12px; display:flex; align-items:center; "
        'justify-content:center; font-size:22px;">🎓</div>'
        "<div>"
        '<div style="font-family:\'Syne\',sans-serif; font-size:20px; '
        "font-weight:800; color:#f8fafc; letter-spacing:-0.02em;\">PrepGraph Chat</div>"
        '<div style="font-size:12px; color:#8b949e;">Your AI senior is ready to help</div>'
        "</div></div>",
        unsafe_allow_html=True,
    )


def _ensure_vectorstore(uploaded_files: list) -> None:
    """Process documents if the file set has changed since last run."""
    file_names = tuple(f.name for f in uploaded_files)
    if (
        "vectorstore" not in st.session_state
        or st.session_state.get("loaded_files") != file_names
    ):
        with st.spinner("📖 Macha is reading your notes..."):
            try:
                st.session_state.vectorstore = process_documents(uploaded_files)
                st.session_state.loaded_files = file_names
                st.session_state.messages = []
                st.session_state.doc_summary = None
                # Invalidate any cached chains when documents change
                st.session_state.pop("_rag_chain_base", None)
                st.session_state.pop("_rag_chain_help", None)
                st.session_state.pop("_active_rag_chain", None)
            except ValueError as ve:
                st.error(f"📄 **Could not load your file:**\n\n{ve}")
                st.session_state.pop("vectorstore", None)
                st.session_state.pop("loaded_files", None)


def _ensure_welcome_message(rag_chain) -> None:
    """Generate and store the auto-summary welcome message once per session."""
    if st.session_state.get("doc_summary") is None:
        with st.spinner("🔍 Generating document overview..."):
            summary = get_doc_summary(
                st.session_state.vectorstore,
                os.getenv("GROQ_API_KEY"),
            )
            st.session_state.doc_summary = summary
            welcome = {"role": "assistant", "content": summary}
            msgs = st.session_state.get("messages", [])
            if not msgs:
                st.session_state.messages = [welcome]
            elif msgs[0]["role"] != "assistant":
                st.session_state.messages.insert(0, welcome)


def _render_chat_history_and_input(rag_chain, web_enabled: bool) -> None:
    """Render the scrollable chat history and handle new user input."""
    chat_container = st.container(height=520)

    if "messages" not in st.session_state:
        st.session_state.messages = []

    with chat_container:
        for msg in st.session_state.messages:
            with st.chat_message(msg["role"]):
                if msg["role"] == "user":
                    st.markdown(f"**{msg['content']}**")
                else:
                    if msg.get("is_web"):
                        st.markdown(
                            '<div class="web-indicator">'
                            "🌐 Answer includes real-time web data</div>",
                            unsafe_allow_html=True,
                        )
                    st.markdown(msg["content"])

    if query := st.chat_input("Ask Macha anything from your notes..."):
        st.session_state.messages.append({"role": "user", "content": query})

        with chat_container:
            with st.chat_message("user"):
                st.markdown(f"**{query}**")
            with st.chat_message("assistant"):
                is_web_response = False

                if web_enabled:
                    st.markdown(
                        '<div class="web-indicator">'
                        "🌐 Searching the web for extra context...</div>",
                        unsafe_allow_html=True,
                    )
                    with st.spinner("Combining notes + web..."):
                        web_context = perform_web_search(query)
                        final_input = (
                            f"--- WEB SEARCH CONTEXT ---\n{web_context}\n\n"
                            f"--- STUDENT QUESTION ---\n{query}"
                        )
                        is_web_response = True
                else:
                    with st.spinner("Checking your notes..."):
                        final_input = query

                with st.spinner("Macha is thinking..."):
                    response = rag_chain.invoke({"input": final_input})
                    answer = response["answer"]

                st.markdown(answer)
                st.session_state.messages.append(
                    {"role": "assistant", "content": answer, "is_web": is_web_response}
                )


def _render_empty_state() -> None:
    """Welcome screen shown before any files are uploaded."""
    st.markdown(
        '<div class="welcome-card">'
        '<div style="font-size:48px; margin-bottom:16px;">📚</div>'
        '<div style="font-family:\'Syne\',sans-serif; font-size:22px; font-weight:800; '
        'color:#f8fafc; margin-bottom:10px;">Welcome to PrepGraph!</div>'
        '<div style="color:#8b949e; font-size:14px; line-height:1.7; margin-bottom:16px;">'
        "Your personal AI study senior — designed for every student who wants to "
        'actually <strong style="color:#60a5fa;">understand</strong>, not just memorize.'
        "</div>"
        '<div style="color:#8b949e; font-size:13px; line-height:2;">'
        '✅ &nbsp;Upload your <strong style="color:#f1f5f9;">PDF notes or PPT slides</strong> in the sidebar<br>'
        '✅ &nbsp;Get a <strong style="color:#f1f5f9;">smart summary</strong> of your material instantly<br>'
        "✅ &nbsp;Ask anything — chat, quiz, flashcards, mind maps<br>"
        '✅ &nbsp;Turn on <strong style="color:#a78bfa;">MacchaHelp</strong> for exam-ready structured answers'
        "</div></div>",
        unsafe_allow_html=True,
    )

    cols = st.columns(2)
    features = [
        ("🗂️", "Flashcards", "Flip-card revision with exam tips"),
        ("📝", "Live Quiz", "5 MCQs with instant scoring"),
        ("🧠", "Mind Map", "Visual concept diagram"),
        ("🌐", "Web Search", "Supplement notes with live data"),
    ]
    for i, (icon, title, desc) in enumerate(features):
        with cols[i % 2]:
            st.markdown(
                f'<div style="background:var(--bg-elevated); border:1px solid var(--border); '
                f"border-radius:10px; padding:14px 16px; margin-bottom:10px;\">"
                f'<div style="font-size:22px; margin-bottom:6px;">{icon}</div>'
                f'<div style="font-family:\'Syne\',sans-serif; font-weight:700; '
                f'color:#f1f5f9; font-size:14px;">{title}</div>'
                f'<div style="color:#8b949e; font-size:12px; margin-top:3px;">{desc}</div>'
                f"</div>",
                unsafe_allow_html=True,
            )
