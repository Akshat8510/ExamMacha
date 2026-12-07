"""Tests for features/ modules — quiz parsing, mindmap extraction/sanitization.

These test the pure functions that contain the most critical logic.
Streamlit rendering functions are not tested here (they require a live server).
"""

import sys
import types
import unittest

# ---------------------------------------------------------------------------
# Minimal Streamlit stub — features modules import st at the top level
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
    radio=lambda *a, **kw: None,
    rerun=lambda: None,
    code=lambda *a, **kw: None,
    columns=lambda *a, **kw: (_ctx, _ctx),
    expander=lambda *a, **kw: _ctx,
)
_comps    = _stub("streamlit.components")
_comps_v1 = _stub("streamlit.components.v1", html=lambda *a, **kw: None)
st.components = _comps

from features.quiz import parse_quiz          # noqa: E402
from features.mindmap import extract_mermaid, sanitize_mermaid  # noqa: E402


# ---------------------------------------------------------------------------
# Quiz parsing
# ---------------------------------------------------------------------------

VALID_QUIZ = """\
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

    def test_parses_five_questions(self):
        self.assertEqual(len(parse_quiz(VALID_QUIZ)), 5)

    def test_question_text(self):
        qs = parse_quiz(VALID_QUIZ)
        self.assertIn("powerhouse", qs[0]["question"])

    def test_options_all_captured(self):
        qs = parse_quiz(VALID_QUIZ)
        self.assertEqual(set(qs[0]["options"].keys()), {"A", "B", "C", "D"})

    def test_correct_answer(self):
        qs = parse_quiz(VALID_QUIZ)
        self.assertEqual(qs[0]["answer"], "B")
        self.assertEqual(qs[1]["answer"], "A")

    def test_explanation(self):
        qs = parse_quiz(VALID_QUIZ)
        self.assertIn("ATP", qs[0]["explanation"])

    def test_xss_escaped(self):
        xss = VALID_QUIZ.replace(
            "What is the powerhouse of the cell?",
            "<script>alert('xss')</script>",
        )
        qs = parse_quiz(xss)
        self.assertNotIn("<script>", qs[0]["question"])
        self.assertIn("&lt;script&gt;", qs[0]["question"])

    def test_markdown_stripped(self):
        bold = VALID_QUIZ.replace("Mitochondria", "**Mitochondria**")
        qs = parse_quiz(bold)
        self.assertNotIn("**", qs[0]["options"].get("B", ""))

    def test_empty_returns_empty(self):
        self.assertEqual(parse_quiz(""), [])

    def test_garbage_returns_empty(self):
        self.assertEqual(parse_quiz("not a quiz"), [])

    def test_invalid_answer_letter_dropped(self):
        bad = "Q1. Q?\nA) A\nB) B\nANSWER: Z\nEXPLANATION: x\n"
        self.assertEqual(parse_quiz(bad), [])

    def test_period_prefix_accepted(self):
        q = "Q1. Question?\nA. Opt A\nB. Opt B\nC. Opt C\nD. Opt D\nANSWER: B\nEXPLANATION: B.\n"
        qs = parse_quiz(q)
        self.assertEqual(len(qs), 1)
        self.assertEqual(qs[0]["answer"], "B")

    def test_partial_quiz_recovers_valid(self):
        partial = (
            "Q1. Good?\nA) A\nB) B\nC) C\nD) D\nANSWER: A\nEXPLANATION: A.\n\n"
            "Q2. Broken no options\n\n"
            "Q3. Good?\nA) A\nB) B\nC) C\nD) D\nANSWER: C\nEXPLANATION: C.\n"
        )
        qs = parse_quiz(partial)
        self.assertEqual(len(qs), 2)
        self.assertEqual(qs[1]["answer"], "C")


# ---------------------------------------------------------------------------
# Mermaid helpers
# ---------------------------------------------------------------------------

class TestExtractMermaid(unittest.TestCase):

    def test_plain_passthrough(self):
        code = "mindmap\n  root((AI))\n    ML\n"
        self.assertTrue(extract_mermaid(code).startswith("mindmap"))

    def test_strips_mermaid_fence(self):
        fenced = "```mermaid\nmindmap\n  root((T))\n    B\n```"
        result = extract_mermaid(fenced)
        self.assertNotIn("```", result)
        self.assertTrue(result.startswith("mindmap"))

    def test_strips_generic_fence(self):
        fenced = "```\nmindmap\n  root((T))\n    B\n```"
        self.assertNotIn("```", extract_mermaid(fenced))

    def test_strips_prose(self):
        with_prose = "Here it is:\n\nmindmap\n  root((P))\n    M\n"
        result = extract_mermaid(with_prose)
        self.assertTrue(result.startswith("mindmap"))
        self.assertNotIn("Here", result)

    def test_flowchart_accepted(self):
        code = "flowchart TD\n  A --> B\n"
        self.assertTrue(extract_mermaid(code).startswith("flowchart"))

    def test_empty_returns_empty(self):
        self.assertEqual(extract_mermaid(""), "")


class TestSanitizeMermaid(unittest.TestCase):

    def test_preserves_mindmap_line(self):
        code = "mindmap\n  root((T))\n    B\n"
        self.assertIn("mindmap", sanitize_mermaid(code))

    def test_preserves_root_line(self):
        code = "mindmap\n  root((My Topic))\n    Sub\n"
        self.assertIn("root((My Topic))", sanitize_mermaid(code))

    def test_strips_braces_from_node(self):
        code = "mindmap\n  root((T))\n    Node{brace}\n"
        lines = sanitize_mermaid(code).split("\n")
        self.assertNotIn("{", lines[2])
        self.assertNotIn("}", lines[2])

    def test_strips_quotes_from_node(self):
        code = 'mindmap\n  root((T))\n    Node "quoted"\n'
        lines = sanitize_mermaid(code).split("\n")
        self.assertNotIn('"', lines[2])

    def test_preserves_indentation(self):
        code = "mindmap\n  root((T))\n    Branch\n      Leaf\n"
        lines = sanitize_mermaid(code).split("\n")
        self.assertTrue(lines[2].startswith("    "))
        self.assertTrue(lines[3].startswith("      "))


if __name__ == "__main__":
    unittest.main()
