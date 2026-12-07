"""features/quiz.py — MCQ quiz generation, parsing, display and scoring.

Responsibilities
----------------
- Prompt the RAG chain to produce a 5-question MCQ quiz.
- Robustly parse the structured LLM output into question dicts.
- Render the quiz with radio buttons, submit/retake flow, and scored review.

No LLM initialisation or RAG chain building occurs here.
"""

import html as html_lib
import re

import streamlit as st


# ---------------------------------------------------------------------------
# Generation
# ---------------------------------------------------------------------------

def generate_quiz(chain) -> str:
    """Ask the RAG chain to produce a 5-question MCQ quiz.

    Parameters
    ----------
    chain:
        A LangChain retrieval chain (from ``core.rag.get_rag_chain``).

    Returns
    -------
    str
        Raw LLM output in the structured quiz format, to be passed to
        ``display_quiz``.
    """
    prompt = (
        "Create a 5-question Multiple Choice Quiz from the uploaded notes.\n"
        "Use this EXACT format for each question — no deviations:\n\n"
        "Q1. [Question text]\n"
        "A) [Option A]\n"
        "B) [Option B]\n"
        "C) [Option C]\n"
        "D) [Option D]\n"
        "ANSWER: [Single letter, e.g. B]\n"
        "EXPLANATION: [One plain sentence explaining why]\n\n"
        "Repeat for Q2, Q3, Q4, Q5.\n"
        "Rules: plain text only, no markdown, no bold, no asterisks. "
        "Output ONLY the quiz."
    )
    res = chain.invoke({"input": prompt})
    return res["answer"]


# ---------------------------------------------------------------------------
# Parsing
# ---------------------------------------------------------------------------

def parse_quiz(raw_text: str) -> list:
    """Parse raw LLM quiz output into a list of question dicts.

    Tolerates common LLM deviations:
    - Markdown bold (asterisks) stripped first.
    - Accepts ``Q1.`` / ``Q1)`` / ``1.`` / ``1)`` question numbering.
    - Accepts ``A)`` and ``A.`` option prefixes.
    - Drops malformed blocks (missing options or answer) instead of crashing.
    - Validates that the ANSWER letter is one of the declared options.

    Returns
    -------
    list[dict]
        Each dict has keys: ``question``, ``options`` (dict A-D),
        ``answer`` (single uppercase letter), ``explanation``.
        All string values are HTML-escaped.
    """
    text = re.sub(r"\*+", "", raw_text)
    questions = []

    blocks = re.split(r"(?:^|\n)\s*Q?(\d+)[.)]\s+", text.strip())

    i = 1
    while i < len(blocks) - 1:
        content = blocks[i + 1].strip() if i + 1 < len(blocks) else ""
        lines = [l.strip() for l in content.split("\n") if l.strip()]
        if not lines:
            i += 2
            continue

        q_text = lines[0]
        options: dict = {}
        answer = ""
        explanation = ""

        for line in lines[1:]:
            opt_match = re.match(r"^([A-D])[.)]\s+(.+)", line)
            if opt_match:
                options[opt_match.group(1)] = opt_match.group(2).strip()
                continue
            if re.match(r"^ANSWER\s*:", line, re.IGNORECASE):
                raw_ans = re.sub(r"^ANSWER\s*:\s*", "", line, flags=re.IGNORECASE).strip()
                answer = raw_ans[0].upper() if raw_ans else ""
                continue
            if re.match(r"^EXPLANATION\s*:", line, re.IGNORECASE):
                explanation = re.sub(
                    r"^EXPLANATION\s*:\s*", "", line, flags=re.IGNORECASE
                ).strip()

        if q_text and len(options) >= 2 and answer in options:
            questions.append({
                "question":    html_lib.escape(q_text),
                "options":     {k: html_lib.escape(v) for k, v in options.items()},
                "answer":      answer,
                "explanation": html_lib.escape(explanation),
            })

        i += 2

    return questions


# ---------------------------------------------------------------------------
# Display
# ---------------------------------------------------------------------------

def display_quiz(raw_text: str) -> None:
    """Render an interactive MCQ quiz from raw LLM quiz output.

    Manages its own session_state keys (``quiz_answers``, ``quiz_submitted``).

    Parameters
    ----------
    raw_text:
        The string returned by ``generate_quiz``.
    """
    if "quiz_answers" not in st.session_state:
        st.session_state.quiz_answers = {}
    if "quiz_submitted" not in st.session_state:
        st.session_state.quiz_submitted = False

    questions = parse_quiz(raw_text)

    if not questions:
        st.warning("Could not parse quiz questions. Try regenerating.")
        with st.expander("Raw output (debug)"):
            st.code(raw_text)
        return

    total = len(questions)

    # Header
    st.markdown(
        f'<div style="background:linear-gradient(135deg,#0d1b35,#130d2e); '
        f'border:1px solid #1e3a5f; border-radius:14px; padding:16px 20px; '
        f'margin-bottom:16px;">'
        f'<div style="font-size:17px; font-weight:800; color:#f8fafc; '
        f'margin-bottom:3px;">📝 Practice Quiz</div>'
        f'<div style="color:#8b949e; font-size:12px;">{total} questions · '
        f'Select one answer per question · Submit when done</div></div>',
        unsafe_allow_html=True,
    )

    for idx, q in enumerate(questions):
        st.markdown(
            f'<div style="background:#0d1117; border:1px solid #1e3a5f; '
            f'border-left:3px solid #3b82f6; border-radius:10px; '
            f'padding:13px 16px; margin-bottom:4px;">'
            f'<div style="color:#60a5fa; font-size:10px; font-weight:700; '
            f'letter-spacing:1.5px; margin-bottom:5px;">QUESTION {idx + 1} / {total}</div>'
            f'<div style="color:#f1f5f9; font-size:14px; font-weight:600; '
            f'line-height:1.5;">{q["question"]}</div></div>',
            unsafe_allow_html=True,
        )

        opts = [f"{k})  {v}" for k, v in q["options"].items()]
        st.radio(
            label=f"q{idx}",
            options=opts,
            key=f"quiz_q_{idx}",
            label_visibility="collapsed",
            disabled=st.session_state.quiz_submitted,
        )

        chosen = st.session_state.get(f"quiz_q_{idx}", "")
        if chosen:
            st.session_state.quiz_answers[idx] = chosen[0].upper()

        st.markdown("<div style='margin-bottom:8px;'></div>", unsafe_allow_html=True)

    answered = sum(1 for v in st.session_state.quiz_answers.values() if v)
    c1, _ = st.columns([1, 2])
    with c1:
        if not st.session_state.quiz_submitted:
            if st.button(
                f"✅ Submit  ({answered}/{total} answered)",
                use_container_width=True,
            ):
                st.session_state.quiz_submitted = True
                st.rerun()
        else:
            if st.button("🔄 Retake Quiz", use_container_width=True):
                st.session_state.quiz_submitted = False
                st.session_state.quiz_answers = {}
                st.rerun()

    if st.session_state.quiz_submitted:
        _render_results(questions)


def _render_results(questions: list) -> None:
    """Render the score card and per-question answer review."""
    total = len(questions)
    score = sum(
        1
        for idx, q in enumerate(questions)
        if st.session_state.quiz_answers.get(idx, "").upper() == q["answer"].upper()
    )
    pct = int(score / total * 100)

    if pct >= 70:
        grade_color, grade_msg, grade_icon = "#22c55e", "Excellent! Exam-ready! 🎉", "🏆"
    elif pct >= 40:
        grade_color, grade_msg, grade_icon = "#f59e0b", "Good effort! Review wrong answers 📖", "📚"
    else:
        grade_color, grade_msg, grade_icon = "#ef4444", "Keep going — you'll nail it! 💪", "💪"

    st.markdown(
        f'<div style="background:#111827; border:2px solid {grade_color}; '
        f'border-radius:14px; padding:18px; text-align:center; margin:14px 0;">'
        f'<div style="font-size:36px; margin-bottom:4px;">{grade_icon}</div>'
        f'<div style="font-size:32px; font-weight:900; color:{grade_color}; '
        f'line-height:1;">{score}/{total}</div>'
        f'<div style="color:{grade_color}; font-weight:700; font-size:15px; '
        f'margin-top:3px;">{pct}%</div>'
        f'<div style="color:#94a3b8; margin-top:6px; font-size:12px;">'
        f'{grade_msg}</div></div>',
        unsafe_allow_html=True,
    )

    st.markdown("**📋 Answer Review**")
    for idx, q in enumerate(questions):
        user_ans      = st.session_state.quiz_answers.get(idx, "")
        correct       = q["answer"].upper()
        is_ok         = user_ans.upper() == correct
        icon          = "✅" if is_ok else "❌"
        card_color    = "#22c55e" if is_ok else "#ef4444"
        card_bg       = "#071a0f" if is_ok else "#1a0707"
        ans_color     = "#22c55e" if is_ok else "#f87171"
        user_opt_text = q["options"].get(user_ans.upper(), "Not answered")
        corr_opt_text = q["options"].get(correct, correct)
        display_ans   = user_ans if user_ans else "–"

        correct_line = (
            f'<div style="color:#94a3b8;font-size:12px;margin-bottom:2px;">'
            f'Correct: <strong style="color:#22c55e;">{correct}) {corr_opt_text}'
            f"</strong></div>"
            if not is_ok
            else ""
        )
        expl_line = (
            f'<div style="background:#0f1a0f;border-left:2px solid #22c55e55;'
            f'padding:5px 9px;border-radius:5px;color:#86efac;font-size:11px;'
            f'margin-top:5px;">💡 {q["explanation"]}</div>'
            if q["explanation"]
            else ""
        )
        st.markdown(
            f'<div style="background:{card_bg};border:1px solid {card_color}44;'
            f'border-radius:10px;padding:12px 15px;margin-bottom:7px;">'
            f'<div style="color:{card_color};font-weight:700;font-size:13px;'
            f'margin-bottom:5px;">{icon} Q{idx + 1}. {q["question"]}</div>'
            f'<div style="color:#cbd5e1;font-size:12px;margin-bottom:2px;">'
            f'Your answer: <strong style="color:{ans_color};"> {display_ans}) '
            f'{user_opt_text}</strong></div>{correct_line}{expl_line}</div>',
            unsafe_allow_html=True,
        )
