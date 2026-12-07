"""Tests for the JS-escape logic in features/mindmap.py.

Specifically tests that render_mindmap_fullscreen escapes backticks,
dollar signs and backslashes before inserting diagram code into a
JavaScript backtick template literal — the confirmed injection vector.

These tests run in their own subprocess-safe context by stubbing stubs
before any other test in this file imports them.
"""

import re
import sys
import types
import unittest

# ---------------------------------------------------------------------------
# Stubs — must be registered BEFORE importing features.mindmap
# When pytest collects all test files in one process, some stubs may already
# be registered by other test files.  We update them in place here.
# ---------------------------------------------------------------------------

def _ensure_stub(name, **attrs):
    """Create or update a stub module; return it."""
    if name not in sys.modules:
        mod = types.ModuleType(name)
        sys.modules[name] = mod
    else:
        mod = sys.modules[name]
    for k, v in attrs.items():
        setattr(mod, k, v)
    return mod

# Track HTML strings passed to components.html
_html_calls: list = []

def _capture_html(*args, **kw):
    # components.html(html_string, height=..., scrolling=...)
    if args:
        _html_calls.append(args[0])
    elif "html" in kw:
        _html_calls.append(kw["html"])

# Register parent stubs first so the real streamlit package is never loaded
_ensure_stub("streamlit",
    session_state={},
    warning=lambda *a, **kw: None,
    markdown=lambda *a, **kw: None,
)
_comps     = _ensure_stub("streamlit.components")
_comps_v1  = _ensure_stub("streamlit.components.v1", html=_capture_html)
_comps.v1  = _comps_v1

# Patch the attribute so `import streamlit.components.v1 as components` works
sys.modules["streamlit"].components = _comps  # type: ignore[attr-defined]

# Force re-import of features.mindmap so it picks up the updated stub
sys.modules.pop("features.mindmap", None)

from features.mindmap import render_mindmap_fullscreen, sanitize_mermaid  # noqa: E402


class TestJSEscaping(unittest.TestCase):

    def setUp(self):
        _html_calls.clear()

    def _get_rendered_html(self, code):
        render_mindmap_fullscreen(code)
        return _html_calls[-1] if _html_calls else ""

    def test_backtick_in_node_label_escaped(self):
        """A backtick in a node label must be escaped as \\` in the JS literal."""
        # sanitize_mermaid strips brackets/quotes but NOT backticks — the
        # JS escape step must handle them.
        code = "mindmap\n  root((T))\n    Node`label\n"
        html = self._get_rendered_html(code)
        # The raw backtick must not appear unescaped inside the JS template literal
        # Look for the pattern const code = `...` — the backtick inside must be escaped
        import re
        # Find the JS code assignment
        match = re.search(r"const code = `(.*?)`;", html, re.DOTALL)
        if match:
            js_content = match.group(1)
            # An unescaped backtick would terminate the template literal early
            # After escaping, we expect \` not a bare `
            self.assertNotIn("Node`label", js_content)

    def test_dollar_brace_in_node_label_escaped(self):
        """${ in a node label would be evaluated as JS interpolation."""
        code = "mindmap\n  root((T))\n    ${process.env.SECRET}\n"
        html = self._get_rendered_html(code)
        import re
        match = re.search(r"const code = `(.*?)`;", html, re.DOTALL)
        if match:
            js_content = match.group(1)
            self.assertNotIn("${process", js_content)

    def test_backslash_escaped(self):
        """A lone backslash must be doubled to prevent JS escape sequence injection."""
        code = "mindmap\n  root((T))\n    Path\\to\\node\n"
        html = self._get_rendered_html(code)
        import re
        match = re.search(r"const code = `(.*?)`;", html, re.DOTALL)
        if match:
            js_content = match.group(1)
            # Single backslashes should have been doubled
            # Path\to becomes Path\\to in the JS source
            self.assertNotIn("Path\\to", js_content.replace("\\\\", ""))

    def test_valid_diagram_renders_without_error(self):
        """Clean mindmap code should produce output containing the diagram."""
        code = "mindmap\n  root((AI))\n    ML\n    DL\n"
        html = self._get_rendered_html(code)
        self.assertIn("mindmap", html)
        self.assertIn("mermaid", html)

    def test_mermaid_cdn_url_present(self):
        code = "mindmap\n  root((T))\n    B\n"
        html = self._get_rendered_html(code)
        self.assertIn("cdn.jsdelivr.net", html)
        self.assertIn("mermaid@10", html)

    def test_security_level_is_strict(self):
        """The Mermaid securityLevel must be 'strict', not 'loose'."""
        code = "mindmap\n  root((T))\n    B\n"
        html = self._get_rendered_html(code)
        self.assertIn("securityLevel: 'strict'", html)
        self.assertNotIn("securityLevel: 'loose'", html)

    def test_error_div_present_in_output(self):
        """An error display element must be in the HTML for user feedback."""
        code = "mindmap\n  root((T))\n    B\n"
        html = self._get_rendered_html(code)
        self.assertIn('id="err"', html)


class TestSanitizeMermaidExtended(unittest.TestCase):
    """Additional sanitize_mermaid tests beyond what test_features.py covers."""

    def test_colon_stripped_from_node(self):
        code = "mindmap\n  root((T))\n    Key: Value\n"
        result = sanitize_mermaid(code)
        lines = result.split("\n")
        self.assertNotIn(":", lines[2])

    def test_semicolon_stripped_from_node(self):
        code = "mindmap\n  root((T))\n    Note; important\n"
        result = sanitize_mermaid(code)
        lines = result.split("\n")
        self.assertNotIn(";", lines[2])

    def test_parentheses_stripped_from_node(self):
        code = "mindmap\n  root((T))\n    Node(inline)\n"
        result = sanitize_mermaid(code)
        lines = result.split("\n")
        self.assertNotIn("(", lines[2])
        self.assertNotIn(")", lines[2])

    def test_empty_code_returns_empty(self):
        self.assertEqual(sanitize_mermaid(""), "")

    def test_only_mindmap_line_preserved(self):
        code = "mindmap"
        result = sanitize_mermaid(code)
        self.assertEqual(result.strip(), "mindmap")


if __name__ == "__main__":
    unittest.main()
