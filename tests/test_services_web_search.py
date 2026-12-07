"""Tests for services/web_search.py — perform_web_search.

Tests are written against the NEW module (services/web_search.py), not
the legacy search.py shim.  Verifies identical behaviour to the old tests
but with the correct import path.
"""

import os
import sys
import types
import unittest
from unittest.mock import MagicMock, patch

# Stub langchain_community
def _stub(name, **attrs):
    mod = types.ModuleType(name)
    for k, v in attrs.items():
        setattr(mod, k, v)
    sys.modules[name] = mod
    return mod

_stub("langchain_community")
_stub("langchain_community.tools")
_stub("langchain_community.tools.tavily_search", TavilySearchResults=MagicMock)

from services.web_search import _MAX_QUERY_LEN, perform_web_search  # noqa: E402


class TestPerformWebSearch(unittest.TestCase):

    # ── Missing / blank API key ────────────────────────────────────────────

    def test_missing_key_returns_message(self):
        with patch.dict(os.environ, {}, clear=True):
            os.environ.pop("TAVILY_API_KEY", None)
            result = perform_web_search("machine learning")
        self.assertIn("No Tavily API key", result)
        self.assertIsInstance(result, str)

    def test_empty_key_returns_message(self):
        with patch.dict(os.environ, {"TAVILY_API_KEY": ""}):
            result = perform_web_search("machine learning")
        self.assertIn("No Tavily API key", result)

    def test_whitespace_key_returns_message(self):
        with patch.dict(os.environ, {"TAVILY_API_KEY": "   "}):
            result = perform_web_search("machine learning")
        self.assertIn("No Tavily API key", result)

    # ── Empty / blank queries ──────────────────────────────────────────────

    def test_empty_query_returns_message(self):
        with patch.dict(os.environ, {"TAVILY_API_KEY": "tvly-key"}):
            result = perform_web_search("")
        self.assertIn("empty query", result)

    def test_whitespace_query_returns_message(self):
        with patch.dict(os.environ, {"TAVILY_API_KEY": "tvly-key"}):
            result = perform_web_search("   ")
        self.assertIn("empty query", result)

    # ── Successful search ──────────────────────────────────────────────────

    def test_formats_results_with_source_labels(self):
        fake = [
            {"url": "https://example.com/1", "content": "First result"},
            {"url": "https://example.com/2", "content": "Second result"},
        ]
        with patch.dict(os.environ, {"TAVILY_API_KEY": "tvly-key"}):
            with patch("services.web_search.TavilySearchResults") as MockT:
                MockT.return_value.invoke.return_value = fake
                result = perform_web_search("neural networks")

        self.assertIn("[Source 1]", result)
        self.assertIn("https://example.com/1", result)
        self.assertIn("First result", result)
        self.assertIn("[Source 2]", result)
        self.assertIn("Second result", result)

    def test_source_numbers_are_sequential(self):
        fake = [
            {"url": "https://a.com", "content": "A"},
            {"url": "https://b.com", "content": "B"},
            {"url": "https://c.com", "content": "C"},
        ]
        with patch.dict(os.environ, {"TAVILY_API_KEY": "tvly-key"}):
            with patch("services.web_search.TavilySearchResults") as MockT:
                MockT.return_value.invoke.return_value = fake
                result = perform_web_search("query")

        self.assertIn("[Source 1]", result)
        self.assertIn("[Source 2]", result)
        self.assertIn("[Source 3]", result)

    def test_empty_results_list_returns_message(self):
        with patch.dict(os.environ, {"TAVILY_API_KEY": "tvly-key"}):
            with patch("services.web_search.TavilySearchResults") as MockT:
                MockT.return_value.invoke.return_value = []
                result = perform_web_search("obscure query")
        self.assertIn("No web results", result)

    def test_blank_content_results_are_omitted(self):
        """Results with empty or whitespace content must not appear in output."""
        fake = [
            {"url": "https://skip.com", "content": ""},
            {"url": "https://skip2.com", "content": "   "},
            {"url": "https://keep.com", "content": "Useful content"},
        ]
        with patch.dict(os.environ, {"TAVILY_API_KEY": "tvly-key"}):
            with patch("services.web_search.TavilySearchResults") as MockT:
                MockT.return_value.invoke.return_value = fake
                result = perform_web_search("query")

        self.assertIn("Useful content", result)
        self.assertNotIn("https://skip.com", result)
        self.assertNotIn("https://skip2.com", result)

    def test_all_blank_content_returns_no_usable_message(self):
        fake = [
            {"url": "https://skip.com", "content": ""},
            {"url": "https://skip2.com", "content": "   "},
        ]
        with patch.dict(os.environ, {"TAVILY_API_KEY": "tvly-key"}):
            with patch("services.web_search.TavilySearchResults") as MockT:
                MockT.return_value.invoke.return_value = fake
                result = perform_web_search("query")

        self.assertIn("No usable content", result)

    # ── Query truncation ───────────────────────────────────────────────────

    def test_query_truncated_to_max_length(self):
        long_query = "word " * 200  # 1 000 chars
        captured = {}

        def capture(q):
            captured["q"] = q
            return []

        with patch.dict(os.environ, {"TAVILY_API_KEY": "tvly-key"}):
            with patch("services.web_search.TavilySearchResults") as MockT:
                MockT.return_value.invoke.side_effect = capture
                perform_web_search(long_query)

        self.assertLessEqual(len(captured["q"]), _MAX_QUERY_LEN)

    def test_short_query_not_truncated(self):
        short = "gradient descent"
        captured = {}

        def capture(q):
            captured["q"] = q
            return []

        with patch.dict(os.environ, {"TAVILY_API_KEY": "tvly-key"}):
            with patch("services.web_search.TavilySearchResults") as MockT:
                MockT.return_value.invoke.side_effect = capture
                perform_web_search(short)

        self.assertEqual(captured["q"], short)

    def test_leading_whitespace_stripped_before_truncation(self):
        padded = "  actual query  "
        captured = {}

        def capture(q):
            captured["q"] = q
            return []

        with patch.dict(os.environ, {"TAVILY_API_KEY": "tvly-key"}):
            with patch("services.web_search.TavilySearchResults") as MockT:
                MockT.return_value.invoke.side_effect = capture
                perform_web_search(padded)

        self.assertEqual(captured["q"], "actual query")

    # ── Error handling ─────────────────────────────────────────────────────

    def test_api_error_returns_string_not_exception(self):
        with patch.dict(os.environ, {"TAVILY_API_KEY": "tvly-key"}):
            with patch("services.web_search.TavilySearchResults") as MockT:
                MockT.return_value.invoke.side_effect = RuntimeError("network")
                result = perform_web_search("test")

        self.assertIsInstance(result, str)
        self.assertIn("Web search error", result)
        self.assertIn("network", result)

    def test_never_raises_on_any_exception(self):
        """perform_web_search must always return a str, never propagate."""
        with patch.dict(os.environ, {"TAVILY_API_KEY": "tvly-key"}):
            with patch("services.web_search.TavilySearchResults") as MockT:
                MockT.return_value.invoke.side_effect = Exception("catastrophic")
                try:
                    result = perform_web_search("test")
                    self.assertIsInstance(result, str)
                except Exception as e:
                    self.fail(f"perform_web_search raised: {e}")

    def test_max_results_set_to_4(self):
        """Tavily must be called with max_results=4."""
        with patch.dict(os.environ, {"TAVILY_API_KEY": "tvly-key"}):
            with patch("services.web_search.TavilySearchResults") as MockT:
                MockT.return_value.invoke.return_value = []
                perform_web_search("query")

        _, kwargs = MockT.call_args
        self.assertEqual(kwargs.get("max_results"), 4)


if __name__ == "__main__":
    unittest.main()
