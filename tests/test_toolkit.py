"""Tests for toolkit.py — flashcard/quiz parsing and mindmap extraction.

No Streamlit session_state or rendering is exercised here; we test only
the pure parsing/extraction logic that determines correctness.
"""

import sys
import types
import unittest

# ---------------------------------------------------------------------------
# Streamlit stub (toolkit imports st and streamlit.components.v1 at module level)
# ---------------------------------------------------------------------------

def _make_module(name):
    mod = types.ModuleType(name)
    sys.modules[name] = mod
    return mod

st = _make_module("streamlit")
st.session_state = {}
st.warning       = lambda *a, **kw: None
st.markdown      = lambda *a, **kw: None
st.button        = lambda *a, **kw: False
st.radio         = lambda *a, **kw: None
st.rerun         = lambda: None

# columns returns context managers
_col_ctx = types.SimpleNamespace(
    __enter__=lambda s: s,
    __exit__=lambda s, *a: None,
)
st.columns = lambda *a, **kw: (_col_ctx, _col_ctx, _col_ctx)

_exp_ctx = types.SimpleNamespace(
    __enter__=lambda s: s,
    __exit__=lambda s, *a: None,
)
st.expander = lambda *a, **kw: _exp_ctx
st.code     = lambda *a, **kw: None

# streamlit.components.v1 must exist as a real attribute on the streamlit module
_comps = _make_module("streamlit.components")
_comps_v1 = _make_module("streamlit.components.v1")
_comps_v1.html = lambda *a, **kw: None
st.components = _comps

import toolkit  # noqa: E402


# ---------------------------------------------------------------------------
# Tests: _parse_quiz
# ---------------------------------------------------------------------------

VALID_QUIZ = """
Q1. What is the powerhouse of the cell?
A) Nucleus
B) Mitochondria
C) Ribosome
D) Golgi body
ANSWER: B
EXPLANATION: Mitochondria produce ATP via cellular respiration.

Q2. What does DNA stand for?
A) Deoxyribonucleic Acid
B) Diribonucleic Acid
C) Deoxyribose Nucleic Arrangement
D) Double Nitrogen Assembly
ANSWER: A
EXPLANATION: DNA is the full name of deoxyribonucleic acid.

Q3. Which organelle performs photosynthesis?
A) Mitochondria
B) Nucleus
C) Chloroplast
D) Lysosome
ANSWER: C
EXPLANATION: Chloroplasts contain chlorophyll for photosynthesis.

Q4. What is the basic unit of life?
A) Atom
B) Molecule
C) Cell
D) Organ
ANSWER: C
EXPLANATION: The cell is the smallest structural and functional unit.

Q5. What type of bond holds DNA strands together?
A) Ionic
B) Covalent
C) Hydrogen
D) Metallic
ANSWER: C
EXPLANATION: Hydrogen bonds connect complementary base pairs.
"""


class TestParseQuiz(unittest.TestCase):

    def _parse(self, text):
        return toolkit._parse_quiz(text)

    def test_parses_five_questions(self):
        qs = self._parse(VALID_QUIZ)
        self.assertEqual(len(qs), 5)

    def test_question_text_captured(self):
        qs = self._parse(VALID_QUIZ)
        self.assertIn("powerhouse", qs[0]["question"])

    def test_options_captured(self):
        qs = self._parse(VALID_QUIZ)
        self.assertIn("A", qs[0]["options"])
        self.assertIn("B", qs[0]["options"])
        self.assertIn("C", qs[0]["options"])
        self.assertIn("D", qs[0]["options"])

    def test_correct_answer_captured(self):
        qs = self._parse(VALID_QUIZ)
        self.assertEqual(qs[0]["answer"], "B")
        self.assertEqual(qs[1]["answer"], "A")

    def test_explanation_captured(self):
        qs = self._parse(VALID_QUIZ)
        self.assertIn("ATP", qs[0]["explanation"])

    def test_markdown_asterisks_stripped(self):
        bold_quiz = VALID_QUIZ.replace("Mitochondria", "**Mitochondria**")
        qs = self._parse(bold_quiz)
        self.assertNotIn("**", qs[0]["options"].get("B", ""))

    def test_html_escaped_in_output(self):
        xss_quiz = VALID_QUIZ.replace(
            "What is the powerhouse of the cell?",
            "<script>alert('xss')</script>",
        )
        qs = self._parse(xss_quiz)
        self.assertNotIn("<script>", qs[0]["question"])
        self.assertIn("&lt;script&gt;", qs[0]["question"])

    def test_empty_string_returns_empty_list(self):
        self.assertEqual(self._parse(""), [])

    def test_garbage_returns_empty_list(self):
        self.assertEqual(self._parse("not a quiz at all"), [])

    def test_answer_not_in_options_skips_question(self):
        """If ANSWER letter isn't one of A-D options, question is dropped."""
        bad = (
            "Q1. Question?\n"
            "A) Option A\n"
            "B) Option B\n"
            "ANSWER: Z\n"
            "EXPLANATION: Bad.\n"
        )
        self.assertEqual(self._parse(bad), [])

    def test_minimum_two_options_required(self):
        only_one = (
            "Q1. Question?\n"
            "A) Only option\n"
            "ANSWER: A\n"
            "EXPLANATION: One option.\n"
        )
        self.assertEqual(self._parse(only_one), [])

    def test_period_option_prefix_accepted(self):
        """Accept 'A. text' as well as 'A) text'."""
        period_quiz = (
            "Q1. Question with period options?\n"
            "A. Option A\n"
            "B. Option B\n"
            "C. Option C\n"
            "D. Option D\n"
            "ANSWER: B\n"
            "EXPLANATION: Because B.\n"
        )
        qs = self._parse(period_quiz)
        self.assertEqual(len(qs), 1)
        self.assertEqual(qs[0]["answer"], "B")

    def test_partial_quiz_parses_valid_questions(self):
        """Malformed Q2 should not prevent Q1 and Q3 from being parsed."""
        partial = (
            "Q1. Valid question one?\n"
            "A) Alpha\nB) Beta\nC) Gamma\nD) Delta\n"
            "ANSWER: A\nEXPLANATION: Alpha is correct.\n\n"
            "Q2. This one is totally broken garbage no options no answer\n\n"
            "Q3. Valid question three?\n"
            "A) One\nB) Two\nC) Three\nD) Four\n"
            "ANSWER: C\nEXPLANATION: Three is correct.\n"
        )
        qs = self._parse(partial)
        self.assertEqual(len(qs), 2)
        self.assertEqual(qs[0]["answer"], "A")
        self.assertEqual(qs[1]["answer"], "C")


# ---------------------------------------------------------------------------
# Tests: _extract_mermaid
# ---------------------------------------------------------------------------

class TestExtractMermaid(unittest.TestCase):

    def test_plain_mindmap_passthrough(self):
        code = "mindmap\n  root((AI))\n    ML\n    DL\n"
        result = toolkit._extract_mermaid(code)
        self.assertTrue(result.startswith("mindmap"))

    def test_strips_mermaid_code_fence(self):
        fenced = "```mermaid\nmindmap\n  root((Topic))\n    Branch\n```"
        result = toolkit._extract_mermaid(fenced)
        self.assertNotIn("```", result)
        self.assertTrue(result.startswith("mindmap"))

    def test_strips_generic_code_fence(self):
        fenced = "```\nmindmap\n  root((Topic))\n    Branch\n```"
        result = toolkit._extract_mermaid(fenced)
        self.assertNotIn("```", result)

    def test_strips_prose_before_diagram(self):
        with_prose = (
            "Here is your mindmap:\n\n"
            "mindmap\n"
            "  root((Physics))\n"
            "    Mechanics\n"
        )
        result = toolkit._extract_mermaid(with_prose)
        self.assertTrue(result.startswith("mindmap"))
        self.assertNotIn("Here is", result)

    def test_flowchart_accepted(self):
        code = "flowchart TD\n  A --> B\n"
        result = toolkit._extract_mermaid(code)
        self.assertTrue(result.startswith("flowchart"))

    def test_empty_string_returns_empty(self):
        self.assertEqual(toolkit._extract_mermaid(""), "")


# ---------------------------------------------------------------------------
# Tests: _sanitize_mermaid
# ---------------------------------------------------------------------------

class TestSanitizeMermaid(unittest.TestCase):

    def test_preserves_mindmap_line(self):
        code = "mindmap\n  root((Topic))\n    Branch\n"
        result = toolkit._sanitize_mermaid(code)
        self.assertIn("mindmap", result)

    def test_preserves_root_line(self):
        code = "mindmap\n  root((My Topic))\n    Sub\n"
        result = toolkit._sanitize_mermaid(code)
        self.assertIn("root((My Topic))", result)

    def test_strips_braces_from_node_labels(self):
        code = "mindmap\n  root((T))\n    Node{with braces}\n"
        result = toolkit._sanitize_mermaid(code)
        self.assertNotIn("{", result.split("\n")[2])
        self.assertNotIn("}", result.split("\n")[2])

    def test_strips_quotes_from_node_labels(self):
        code = 'mindmap\n  root((T))\n    Node "quoted"\n'
        result = toolkit._sanitize_mermaid(code)
        self.assertNotIn('"', result.split("\n")[2])

    def test_preserves_indentation(self):
        code = "mindmap\n  root((T))\n    Branch\n      Leaf\n"
        result = toolkit._sanitize_mermaid(code)
        lines = result.split("\n")
        # Branch should be indented 4 spaces, Leaf 6 spaces
        self.assertTrue(lines[2].startswith("    "))
        self.assertTrue(lines[3].startswith("      "))


# ---------------------------------------------------------------------------
# Tests: generate_flashcards (mocked chain)
# ---------------------------------------------------------------------------

class TestGenerateFlashcards(unittest.TestCase):

    def _make_chain(self, answer: str):
        chain = types.SimpleNamespace()
        chain.invoke = lambda x: {"answer": answer}
        return chain

    def test_returns_chain_answer(self):
        chain = self._make_chain("Term | Definition | Tip")
        result = toolkit.generate_flashcards(chain)
        self.assertEqual(result, "Term | Definition | Tip")

    def test_empty_answer_returned_as_is(self):
        chain = self._make_chain("")
        result = toolkit.generate_flashcards(chain)
        self.assertEqual(result, "")


# ---------------------------------------------------------------------------
# Tests: generate_quiz (mocked chain)
# ---------------------------------------------------------------------------

class TestGenerateQuiz(unittest.TestCase):

    def _make_chain(self, answer: str):
        chain = types.SimpleNamespace()
        chain.invoke = lambda x: {"answer": answer}
        return chain

    def test_returns_chain_answer(self):
        chain = self._make_chain(VALID_QUIZ)
        result = toolkit.generate_quiz(chain)
        self.assertEqual(result, VALID_QUIZ)


if __name__ == "__main__":
    unittest.main()
