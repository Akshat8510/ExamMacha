"""features/flashcards.py — flashcard generation and interactive display.

Responsibilities
----------------
- Prompt the RAG chain to produce flashcard data.
- Parse the ``TERM | DEFINITION | EXAM_TIP`` output format.
- Render flip-cards with Streamlit HTML.

No LLM initialisation or RAG chain building occurs here; the chain is
injected by the caller.
"""

import html as html_lib
import re

import streamlit as st


# ---------------------------------------------------------------------------
# Generation
# ---------------------------------------------------------------------------

def generate_flashcards(chain) -> str:
    """Ask the RAG chain to produce 6 pipe-separated flashcard lines.

    Parameters
    ----------
    chain:
        A LangChain retrieval chain (from ``core.rag.get_rag_chain``).

    Returns
    -------
    str
        Raw LLM output — pipe-separated lines in ``TERM | DEFINITION | TIP``
        format, to be passed directly to ``display_flashcards``.
    """
    prompt = (
        "From the uploaded notes, extract exactly 6 important key terms or concepts. "
        "For each one, write a flashcard in this EXACT format (one per line):\n"
        "TERM | SIMPLE_DEFINITION | EXAM_TIP\n\n"
        "Rules:\n"
        "- TERM: The keyword or concept name only — plain text, no markdown\n"
        "- SIMPLE_DEFINITION: ONE plain-text sentence, no HTML, no special characters\n"
        "- EXAM_TIP: A one-line plain-text memory trick or exam hint\n"
        "Output ONLY the pipe-separated lines. "
        "No headers, no extra text, no markdown, no asterisks."
    )
    res = chain.invoke({"input": prompt})
    return res["answer"]


# ---------------------------------------------------------------------------
# Display
# ---------------------------------------------------------------------------

def display_flashcards(raw_text: str) -> None:
    """Render interactive flip-cards from raw LLM flashcard output.

    Parameters
    ----------
    raw_text:
        The string returned by ``generate_flashcards``.
    """
    clean = re.sub(r"\*+", "", raw_text)
    lines = [l.strip() for l in clean.strip().split("\n") if "|" in l]

    if not lines:
        st.warning("Could not parse flashcards. Try regenerating.")
        with st.expander("Raw output (debug)"):
            st.code(raw_text)
        return

    if "flipped" not in st.session_state:
        st.session_state.flipped = {}

    for i, line in enumerate(lines):
        parts = [p.strip() for p in line.split("|")]
        if len(parts) < 2:
            continue

        # Escape LLM output before embedding in HTML
        term       = html_lib.escape(parts[0])
        definition = html_lib.escape(parts[1])
        tip        = html_lib.escape(parts[2]) if len(parts) > 2 else ""

        is_flipped  = st.session_state.flipped.get(i, False)
        flip_label  = "👁️ Hide Answer" if is_flipped else "👁️ Reveal Answer"
        card_bg     = "#0d3320" if is_flipped else "#0f2744"
        border_col  = "#22c55e" if is_flipped else "#3b82f6"
        badge_text  = "DEFINITION" if is_flipped else "TERM"
        badge_color = "#22c55e" if is_flipped else "#3b82f6"

        card_html = (
            f'<div style="background:{card_bg}; border:1.5px solid {border_col}; '
            f'border-radius:12px; padding:18px 20px; margin-bottom:6px;">'
            f'<span style="background:{badge_color}; color:#fff; font-size:10px; '
            f'font-weight:700; padding:3px 10px; border-radius:20px; '
            f'letter-spacing:1px; text-transform:uppercase;">{badge_text}</span>'
            f'<div style="margin-top:12px; font-size:17px; font-weight:700; '
            f'color:#f1f5f9; line-height:1.4;">{term}</div>'
        )

        if is_flipped:
            card_html += (
                f'<div style="margin-top:10px; font-size:14px; color:#cbd5e1; '
                f'line-height:1.6;">{definition}</div>'
            )
            if tip:
                card_html += (
                    f'<div style="margin-top:12px; background:#102010; '
                    f'border-left:3px solid #22c55e; padding:9px 13px; '
                    f'border-radius:6px; font-size:12px; color:#86efac; line-height:1.5;">'
                    f'⚡ <strong>Exam Tip:</strong> {tip}</div>'
                )

        card_html += "</div>"

        st.markdown(card_html, unsafe_allow_html=True)
        if st.button(flip_label, key=f"flip_{i}"):
            st.session_state.flipped[i] = not is_flipped
            st.rerun()
        st.markdown("<div style='margin-bottom:4px;'></div>", unsafe_allow_html=True)
