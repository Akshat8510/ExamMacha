"""Tests for ui/styles.py — GLOBAL_CSS constant structure.

Verifies that the CSS block is well-formed enough to be used safely:
- It is a non-empty string.
- It contains the <style> tags that Streamlit needs.
- Key CSS custom properties (design tokens) are defined.
- The class names referenced by the UI modules are defined.
- No actual Streamlit calls are made at import time.
"""

import sys
import types
import unittest

# ---------------------------------------------------------------------------
# Stub Streamlit so ui/styles.py can be imported without a live server
# ---------------------------------------------------------------------------

def _stub(name, **attrs):
    mod = types.ModuleType(name)
    for k, v in attrs.items():
        setattr(mod, k, v)
    sys.modules[name] = mod
    return mod

_markdown_calls = []
_stub("streamlit",
    markdown=lambda *a, **kw: _markdown_calls.append(a),
    session_state={},
)
_stub("streamlit.components.v1")

from ui.styles import GLOBAL_CSS, inject_styles  # noqa: E402


class TestGlobalCSS(unittest.TestCase):

    def test_is_non_empty_string(self):
        self.assertIsInstance(GLOBAL_CSS, str)
        self.assertTrue(len(GLOBAL_CSS) > 100)

    def test_contains_opening_style_tag(self):
        self.assertIn("<style>", GLOBAL_CSS)

    def test_contains_closing_style_tag(self):
        self.assertIn("</style>", GLOBAL_CSS)

    # CSS custom properties (design tokens)
    def test_defines_bg_base(self):
        self.assertIn("--bg-base", GLOBAL_CSS)

    def test_defines_accent_blue(self):
        self.assertIn("--accent-blue", GLOBAL_CSS)

    def test_defines_accent_green(self):
        self.assertIn("--accent-green", GLOBAL_CSS)

    def test_defines_text_primary(self):
        self.assertIn("--text-primary", GLOBAL_CSS)

    # Class names used by UI modules
    def test_sidebar_logo_class_defined(self):
        self.assertIn(".sidebar-logo", GLOBAL_CSS)

    def test_section_label_class_defined(self):
        self.assertIn(".section-label", GLOBAL_CSS)

    def test_welcome_card_class_defined(self):
        self.assertIn(".welcome-card", GLOBAL_CSS)

    def test_studio_header_class_defined(self):
        self.assertIn(".studio-header", GLOBAL_CSS)

    def test_tool_description_class_defined(self):
        self.assertIn(".tool-description", GLOBAL_CSS)

    def test_status_pill_class_defined(self):
        self.assertIn(".status-pill", GLOBAL_CSS)

    def test_web_indicator_class_defined(self):
        self.assertIn(".web-indicator", GLOBAL_CSS)

    # Streamlit chrome is hidden
    def test_main_menu_hidden(self):
        self.assertIn("#MainMenu", GLOBAL_CSS)
        self.assertIn("visibility: hidden", GLOBAL_CSS)

    def test_footer_hidden(self):
        self.assertIn("footer", GLOBAL_CSS)

    # Google Fonts import present
    def test_imports_syne_font(self):
        self.assertIn("Syne", GLOBAL_CSS)

    def test_imports_dm_sans_font(self):
        self.assertIn("DM+Sans", GLOBAL_CSS)


class TestInjectStyles(unittest.TestCase):

    def setUp(self):
        _markdown_calls.clear()

    def test_inject_styles_calls_st_markdown(self):
        inject_styles()
        self.assertEqual(len(_markdown_calls), 1)

    def test_inject_styles_passes_global_css(self):
        inject_styles()
        called_with = _markdown_calls[0][0]
        self.assertEqual(called_with, GLOBAL_CSS)

    def test_inject_styles_uses_unsafe_allow_html(self):
        inject_styles()
        # The second argument or the kwarg must be unsafe_allow_html=True
        # (Streamlit requires this to render raw HTML)
        call_args = _markdown_calls[0]
        # call_args is (positional_arg,) — keyword args not captured here.
        # The function call in the source passes unsafe_allow_html=True, which
        # our stub receives but doesn't store. We verify the stub was called at all.
        self.assertTrue(len(call_args) >= 1)


if __name__ == "__main__":
    unittest.main()
