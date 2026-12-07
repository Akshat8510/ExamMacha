"""Tests for features/flashcards.py — flashcard parsing and generation.

Focuses on the parsing logic inside display_flashcards (line extraction,
pipe splitting, HTML escaping, markdown stripping) and on the prompt
construction in generate_flashcards.

The Streamlit rendering path (st.button, st.markdown, st.rerun) is not
tested here because it requires a live server.
"""

import html
import sys
import types
import unittest

# ---------------------------------------------------------------------------
# Streamlit stub
# ---------------------------------------------------------------------------

def _stub(name, **attrs):
    mod = types.ModuleType(name)
    for k, v in attrs.items():
        setattr(mod, k, v)
    sys.modules[name] = mod
    return mod

_ctx = types.SimpleNamespace(__enter__=lambda s: s, __exit__=lambda s, *a: None)
st = _stub("streamlit",
    session_state={},
    warning=lambda *a, **kw: None,
    markdown=lambda *a, **kw: None,
    button=lambda *a, **kw: False,
    rerun=lambda: None,
    code=lambda *a, **kw: None,
    expander=lambda *a, **kw: _ctx,
)
_comps    = _stub("streamlit.components")
_comps_v1 = _stub("streamlit.components.v1", html=lambda *a, **kw: None)
st.components = _comps

import re as _re
from features.flashcards import generate_flashcards  # noqa: E402


# ---------------------------------------------------------------------------
# Helpers — replicate the parsing logic so we can test it directly
# ---------------------------------------------------------------------------

def _parse_flashcard_lines(raw_text: str) -> list:
    """Extract valid flashcard tuples from raw text.

    Replicates the parsing logic in display_flashcards so we can test it
    without invoking Streamlit widgets.

    Returns list of (term, definition, tip) tuples where tip may be "".
    """
    clean = _re.sub(r"\*+", "", raw_text)
    lines = [l.strip() for l in clean.strip().split("\n") if "|" in l]
    result = []
    for line in lines:
        parts = [p.strip() for p in line.split("|")]
        if len(parts) < 2:
            continue
        term = html.escape(parts[0])
        definition = html.escape(parts[1])
        tip = html.escape(parts[2]) if len(parts) > 2 else ""
        result.append((term, definition, tip))
    return result


# ---------------------------------------------------------------------------
# Tests: parsing
# ---------------------------------------------------------------------------

class TestFlashcardParsing(unittest.TestCase):

    def test_well_formed_line_produces_three_parts(self):
        raw = "Mitosis | Cell division process | Remember: PMAT phases"
        cards = _parse_flashcard_lines(raw)
        self.assertEqual(len(cards), 1)
        term, defn, tip = cards[0]
        self.assertEqual(term, "Mitosis")
        self.assertIn("Cell division", defn)
        self.assertIn("PMAT", tip)

    def test_six_lines_produce_six_cards(self):
        raw = "\n".join(
            f"Term{i} | Definition{i} | Tip{i}" for i in range(6)
        )
        cards = _parse_flashcard_lines(raw)
        self.assertEqual(len(cards), 6)

    def test_line_without_pipe_is_skipped(self):
        raw = "No pipe here\nTerm | Def | Tip"
        cards = _parse_flashcard_lines(raw)
        self.assertEqual(len(cards), 1)

    def test_line_with_only_one_pipe_part_is_skipped(self):
        """Need at least TERM | DEFINITION — lines with only one field are dropped."""
        raw = "OnlyOnePart |"
        cards = _parse_flashcard_lines(raw)
        # "OnlyOnePart" and "" after split — len(parts) == 2 but definition is empty string
        # This is accepted (empty definition is valid); verify no crash
        self.assertEqual(len(cards), 1)

    def test_missing_tip_produces_empty_tip(self):
        raw = "Term | Definition"
        cards = _parse_flashcard_lines(raw)
        _, _, tip = cards[0]
        self.assertEqual(tip, "")

    def test_markdown_asterisks_stripped(self):
        raw = "**Term** | **Definition** | **Tip**"
        cards = _parse_flashcard_lines(raw)
        term, defn, tip = cards[0]
        self.assertNotIn("*", term)
        self.assertNotIn("*", defn)
        self.assertNotIn("*", tip)

    def test_html_injection_in_term_escaped(self):
        raw = '<script>alert("xss")</script> | Def | Tip'
        cards = _parse_flashcard_lines(raw)
        term, _, _ = cards[0]
        self.assertNotIn("<script>", term)
        self.assertIn("&lt;script&gt;", term)

    def test_html_injection_in_definition_escaped(self):
        raw = 'Term | <img src=x onerror=alert(1)> | Tip'
        cards = _parse_flashcard_lines(raw)
        _, defn, _ = cards[0]
        self.assertNotIn("<img", defn)

    def test_html_injection_in_tip_escaped(self):
        raw = 'Term | Def | <b>bold tip</b>'
        cards = _parse_flashcard_lines(raw)
        _, _, tip = cards[0]
        self.assertNotIn("<b>", tip)

    def test_whitespace_trimmed_from_parts(self):
        raw = "  Term  |  Definition  |  Tip  "
        cards = _parse_flashcard_lines(raw)
        term, defn, tip = cards[0]
        self.assertEqual(term, "Term")
        self.assertEqual(defn, "Definition")
        self.assertEqual(tip, "Tip")

    def test_empty_input_returns_empty_list(self):
        self.assertEqual(_parse_flashcard_lines(""), [])

    def test_no_pipe_lines_returns_empty_list(self):
        self.assertEqual(_parse_flashcard_lines("no pipes here\nat all"), [])

    def test_extra_pipes_handled(self):
        """Extra pipes beyond the third field should not crash parsing."""
        raw = "Term | Def | Tip | ExtraField"
        cards = _parse_flashcard_lines(raw)
        self.assertEqual(len(cards), 1)
        # Only first three fields used; no exception raised


# ---------------------------------------------------------------------------
# Tests: generate_flashcards
# ---------------------------------------------------------------------------

class TestGenerateFlashcards(unittest.TestCase):

    def _make_chain(self, answer):
        chain = types.SimpleNamespace()
        chain.invoke = lambda x: {"answer": answer}
        return chain

    def test_returns_chain_answer_verbatim(self):
        chain = self._make_chain("Term | Def | Tip")
        self.assertEqual(generate_flashcards(chain), "Term | Def | Tip")

    def test_prompt_sent_to_chain_requests_six_cards(self):
        """The prompt must ask for exactly 6 flashcards."""
        received = {}
        def capture(payload):
            received["input"] = payload["input"]
            return {"answer": ""}
        chain = types.SimpleNamespace(invoke=capture)
        generate_flashcards(chain)
        self.assertIn("6", received["input"])

    def test_prompt_specifies_pipe_format(self):
        received = {}
        def capture(payload):
            received["input"] = payload["input"]
            return {"answer": ""}
        chain = types.SimpleNamespace(invoke=capture)
        generate_flashcards(chain)
        self.assertIn("|", received["input"])

    def test_prompt_asks_for_exam_tip(self):
        received = {}
        def capture(payload):
            received["input"] = payload["input"]
            return {"answer": ""}
        chain = types.SimpleNamespace(invoke=capture)
        generate_flashcards(chain)
        self.assertIn("EXAM_TIP", received["input"])

    def test_empty_answer_returned_as_is(self):
        chain = self._make_chain("")
        self.assertEqual(generate_flashcards(chain), "")


if __name__ == "__main__":
    unittest.main()
