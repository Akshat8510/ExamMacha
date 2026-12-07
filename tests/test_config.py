"""Tests for config.py — constants, validate_environment behaviour, page config.

config.py imports streamlit and python-dotenv at module level.
Both are stubbed so tests run without a live Streamlit server.
"""

import os
import sys
import types
import unittest

# ---------------------------------------------------------------------------
# Stubs — must be installed before `import config`
# ---------------------------------------------------------------------------

def _stub(name, **attrs):
    mod = types.ModuleType(name)
    for k, v in attrs.items():
        setattr(mod, k, v)
    sys.modules[name] = mod
    return mod

# Track calls for assertions
_errors = []
_stops  = []
_page_configs = []

st = _stub("streamlit",
    error=lambda *a, **kw: _errors.append(a),
    stop=lambda: _stops.append(True),
    set_page_config=lambda **kw: _page_configs.append(kw),
    session_state={},
)

_stub("dotenv", load_dotenv=lambda: None)

import config  # noqa: E402


class TestConfigConstants(unittest.TestCase):

    def test_page_title_is_string(self):
        self.assertIsInstance(config.PAGE_TITLE, str)
        self.assertTrue(len(config.PAGE_TITLE) > 0)

    def test_page_icon_is_string(self):
        self.assertIsInstance(config.PAGE_ICON, str)
        self.assertTrue(len(config.PAGE_ICON) > 0)

    def test_page_title_value(self):
        self.assertEqual(config.PAGE_TITLE, "PrepGraph Studio")

    def test_page_icon_value(self):
        self.assertEqual(config.PAGE_ICON, "🎓")


class TestConfigurePage(unittest.TestCase):

    def setUp(self):
        _page_configs.clear()

    def test_set_page_config_called(self):
        config.configure_page()
        self.assertEqual(len(_page_configs), 1)

    def test_page_title_passed(self):
        config.configure_page()
        self.assertEqual(_page_configs[0]["page_title"], config.PAGE_TITLE)

    def test_page_icon_passed(self):
        config.configure_page()
        self.assertEqual(_page_configs[0]["page_icon"], config.PAGE_ICON)

    def test_layout_is_wide(self):
        config.configure_page()
        self.assertEqual(_page_configs[0]["layout"], "wide")

    def test_sidebar_expanded(self):
        config.configure_page()
        self.assertEqual(_page_configs[0]["initial_sidebar_state"], "expanded")


class TestValidateEnvironment(unittest.TestCase):

    def setUp(self):
        _errors.clear()
        _stops.clear()

    def test_missing_key_calls_st_error(self):
        with unittest.mock.patch.dict(os.environ, {}, clear=True):
            os.environ.pop("GROQ_API_KEY", None)
            config.validate_environment()
        self.assertTrue(len(_errors) > 0)

    def test_missing_key_calls_st_stop(self):
        with unittest.mock.patch.dict(os.environ, {}, clear=True):
            os.environ.pop("GROQ_API_KEY", None)
            config.validate_environment()
        self.assertTrue(len(_stops) > 0)

    def test_empty_key_calls_st_stop(self):
        with unittest.mock.patch.dict(os.environ, {"GROQ_API_KEY": ""}):
            config.validate_environment()
        self.assertTrue(len(_stops) > 0)

    def test_whitespace_key_calls_st_stop(self):
        with unittest.mock.patch.dict(os.environ, {"GROQ_API_KEY": "   "}):
            config.validate_environment()
        self.assertTrue(len(_stops) > 0)

    def test_valid_key_does_not_call_st_stop(self):
        with unittest.mock.patch.dict(os.environ, {"GROQ_API_KEY": "sk-valid"}):
            config.validate_environment()
        self.assertEqual(len(_stops), 0)

    def test_valid_key_does_not_call_st_error(self):
        with unittest.mock.patch.dict(os.environ, {"GROQ_API_KEY": "sk-valid"}):
            config.validate_environment()
        self.assertEqual(len(_errors), 0)

    def test_error_message_contains_key_name(self):
        with unittest.mock.patch.dict(os.environ, {}, clear=True):
            os.environ.pop("GROQ_API_KEY", None)
            config.validate_environment()
        combined = " ".join(str(e) for e in _errors)
        self.assertIn("GROQ_API_KEY", combined)

    def test_error_message_contains_groq_console_link(self):
        with unittest.mock.patch.dict(os.environ, {}, clear=True):
            os.environ.pop("GROQ_API_KEY", None)
            config.validate_environment()
        combined = " ".join(str(e) for e in _errors)
        self.assertIn("console.groq.com", combined)


import unittest.mock  # noqa: ensure mock is imported for the class above

if __name__ == "__main__":
    unittest.main()
