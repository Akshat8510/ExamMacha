"""Tests for search.py (shim) and services/web_search.py (implementation).

search.py is now a thin shim over services.web_search.  All patch targets
have been updated to services.web_search where the logic actually lives.
The test contracts (return values, error messages) are unchanged.
"""

import os
import sys
import types
import unittest
from unittest.mock import MagicMock, patch


# ---------------------------------------------------------------------------
# Stubs — register before importing search or services.web_search
# ---------------------------------------------------------------------------

def _make_module(name):
    mod = types.ModuleType(name)
    sys.modules[name] = mod
    return mod

_make_module("langchain_community")
_make_module("langchain_community.tools")
_make_module("langchain_community.tools.tavily_search")
sys.modules["langchain_community.tools.tavily_search"].TavilySearchResults = MagicMock

import search  # noqa: E402  — shim, re-exports from services.web_search


class TestPerformWebSearch(unittest.TestCase):
    """Tests for perform_web_search accessed through the search shim."""

    # ── Missing / blank API key ────────────────────────────────────────────

    def test_missing_key_returns_message(self):
        with patch.dict(os.environ, {}, clear=True):
            os.environ.pop("TAVILY_API_KEY", None)
            result = search.perform_web_search("test query")
        self.assertIn("No Tavily API key", result)

    def test_empty_key_returns_message(self):
        with patch.dict(os.environ, {"TAVILY_API_KEY": ""}):
            result = search.perform_web_search("test query")
        self.assertIn("No Tavily API key", result)

    # ── Empty / blank queries ──────────────────────────────────────────────

    def test_empty_query_returns_message(self):
        with patch.dict(os.environ, {"TAVILY_API_KEY": "tvly-test"}):
            result = search.perform_web_search("")
        self.assertIn("empty query", result)

    def test_whitespace_query_returns_message(self):
        with patch.dict(os.environ, {"TAVILY_API_KEY": "tvly-test"}):
            result = search.perform_web_search("   ")
        self.assertIn("empty query", result)

    # ── Successful search — patch the real module, not the shim ───────────

    def test_formats_results_correctly(self):
        fake_results = [
            {"url": "https://example.com/1", "content": "First result content"},
            {"url": "https://example.com/2", "content": "Second result content"},
        ]
        with patch.dict(os.environ, {"TAVILY_API_KEY": "tvly-test"}):
            with patch("services.web_search.TavilySearchResults") as MockTavily:
                MockTavily.return_value.invoke.return_value = fake_results
                result = search.perform_web_search("machine learning")

        self.assertIn("[Source 1]", result)
        self.assertIn("https://example.com/1", result)
        self.assertIn("First result content", result)
        self.assertIn("[Source 2]", result)

    def test_empty_results_returns_message(self):
        with patch.dict(os.environ, {"TAVILY_API_KEY": "tvly-test"}):
            with patch("services.web_search.TavilySearchResults") as MockTavily:
                MockTavily.return_value.invoke.return_value = []
                result = search.perform_web_search("obscure topic")
        self.assertIn("No web results", result)

    def test_results_with_no_content_skipped(self):
        fake_results = [
            {"url": "https://example.com/1", "content": ""},
            {"url": "https://example.com/2", "content": "   "},
            {"url": "https://example.com/3", "content": "Real content here"},
        ]
        with patch.dict(os.environ, {"TAVILY_API_KEY": "tvly-test"}):
            with patch("services.web_search.TavilySearchResults") as MockTavily:
                MockTavily.return_value.invoke.return_value = fake_results
                result = search.perform_web_search("query")
        self.assertIn("Real content here", result)
        self.assertNotIn("[Source 1]", result)

    # ── Query truncation ───────────────────────────────────────────────────

    def test_long_query_truncated(self):
        long_query = "word " * 200  # 1 000 chars
        captured = {}

        def capture_invoke(q):
            captured["query"] = q
            return []

        with patch.dict(os.environ, {"TAVILY_API_KEY": "tvly-test"}):
            with patch("services.web_search.TavilySearchResults") as MockTavily:
                MockTavily.return_value.invoke.side_effect = capture_invoke
                search.perform_web_search(long_query)

        self.assertLessEqual(len(captured["query"]), search._MAX_QUERY_LEN)

    # ── Error handling ─────────────────────────────────────────────────────

    def test_api_exception_returns_error_string(self):
        with patch.dict(os.environ, {"TAVILY_API_KEY": "tvly-test"}):
            with patch("services.web_search.TavilySearchResults") as MockTavily:
                MockTavily.return_value.invoke.side_effect = RuntimeError("network error")
                result = search.perform_web_search("test")
        self.assertIn("Web search error", result)
        self.assertIn("network error", result)

    def test_never_raises(self):
        with patch.dict(os.environ, {"TAVILY_API_KEY": "tvly-test"}):
            with patch("services.web_search.TavilySearchResults") as MockTavily:
                MockTavily.return_value.invoke.side_effect = Exception("catastrophic")
                try:
                    result = search.perform_web_search("test")
                    self.assertIsInstance(result, str)
                except Exception:
                    self.fail("perform_web_search raised an exception")


if __name__ == "__main__":
    unittest.main()
