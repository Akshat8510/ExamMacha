"""Tests for core/rag.py — get_doc_summary and get_rag_chain.

Verifies:
- API key validation is enforced before any LLM call.
- get_doc_summary returns LLM content and falls back gracefully on error.
- get_rag_chain is cached in session_state; a second call returns the
  same object without constructing a new LLM client.
- Toggling help_me_mode produces a distinct chain (different cache key).
- PrepHelp system prompt is included only when help_me_mode=True.
- Retrieval uses the configured k values.
"""

import os
import sys
import types
import unittest
from unittest.mock import MagicMock, patch

# ---------------------------------------------------------------------------
# Stubs
# ---------------------------------------------------------------------------

def _stub(name, **attrs):
    mod = types.ModuleType(name)
    for k, v in attrs.items():
        setattr(mod, k, v)
    sys.modules[name] = mod
    return mod

_session_state = {}

st = _stub("streamlit",
    cache_resource=lambda **kw: (lambda f: f),
    warning=lambda *a, **kw: None,
    info=lambda *a, **kw: None,
    error=lambda *a, **kw: None,
    session_state=_session_state,
)
_stub("streamlit.components.v1")

for _n in [
    "langchain_groq", "langchain_community",
    "langchain_community.vectorstores", "langchain_core",
    "langchain_core.prompts", "langchain",
    "langchain.chains", "langchain.chains.combine_documents",
]:
    _stub(_n)

sys.modules["langchain_groq"].ChatGroq = MagicMock
sys.modules["langchain_community.vectorstores"].FAISS = MagicMock
sys.modules["langchain_core.prompts"].ChatPromptTemplate = MagicMock
sys.modules["langchain.chains"].create_retrieval_chain = MagicMock()
sys.modules["langchain.chains.combine_documents"].create_stuff_documents_chain = MagicMock()

import core.rag as rag  # noqa: E402


def _fresh_state():
    """Clear module-level session_state between tests."""
    _session_state.clear()
    sys.modules["streamlit"].session_state = _session_state


# ---------------------------------------------------------------------------
# Tests: get_doc_summary
# ---------------------------------------------------------------------------

class TestGetDocSummary(unittest.TestCase):

    def setUp(self):
        _fresh_state()

    def test_missing_key_raises_before_llm_call(self):
        """validate_api_key must raise before any LLM client is constructed."""
        vs = MagicMock()
        with patch("core.rag.ChatGroq") as MockGroq:
            with self.assertRaises(ValueError):
                rag.get_doc_summary(vs, "")
            MockGroq.assert_not_called()

    def test_none_key_raises(self):
        vs = MagicMock()
        with self.assertRaises(ValueError):
            rag.get_doc_summary(vs, None)

    def test_returns_llm_response_content(self):
        vs = MagicMock()
        vs.as_retriever.return_value.invoke.return_value = [
            MagicMock(page_content="Thermodynamics notes")
        ]
        response = MagicMock()
        response.content = "Hey! Your notes are about Thermodynamics."

        with patch("core.rag.ChatGroq") as MockGroq:
            MockGroq.return_value.invoke.return_value = response
            result = rag.get_doc_summary(vs, "sk-valid")

        self.assertEqual(result, "Hey! Your notes are about Thermodynamics.")

    def test_uses_summary_retrieval_k(self):
        """Retriever must use _SUMMARY_RETRIEVAL_K chunks, not _RETRIEVAL_K."""
        vs = MagicMock()
        vs.as_retriever.return_value.invoke.return_value = []
        with patch("core.rag.ChatGroq") as MockGroq:
            MockGroq.return_value.invoke.return_value = MagicMock(content="ok")
            rag.get_doc_summary(vs, "sk-key")

        vs.as_retriever.assert_called_once_with(
            search_kwargs={"k": rag._SUMMARY_RETRIEVAL_K}
        )

    def test_llm_error_returns_fallback_string(self):
        vs = MagicMock()
        vs.as_retriever.return_value.invoke.return_value = []
        with patch("core.rag.ChatGroq") as MockGroq:
            MockGroq.return_value.invoke.side_effect = RuntimeError("timeout")
            result = rag.get_doc_summary(vs, "sk-key")

        self.assertIsInstance(result, str)
        self.assertIn("auto-summary failed", result)

    def test_fallback_string_never_raises(self):
        """get_doc_summary must never propagate the LLM exception."""
        vs = MagicMock()
        vs.as_retriever.return_value.invoke.return_value = []
        with patch("core.rag.ChatGroq") as MockGroq:
            MockGroq.return_value.invoke.side_effect = Exception("catastrophic")
            try:
                result = rag.get_doc_summary(vs, "sk-key")
                self.assertIsInstance(result, str)
            except Exception as e:
                self.fail(f"get_doc_summary propagated exception: {e}")

    def test_context_built_from_retrieved_docs(self):
        """The retrieved doc page_content values must appear in the LLM prompt."""
        vs = MagicMock()
        vs.as_retriever.return_value.invoke.return_value = [
            MagicMock(page_content="Newton's laws of motion"),
            MagicMock(page_content="Conservation of energy"),
        ]
        captured_prompts = []
        with patch("core.rag.ChatGroq") as MockGroq:
            MockGroq.return_value.invoke.side_effect = (
                lambda p: (captured_prompts.append(p) or MagicMock(content="ok"))
            )
            rag.get_doc_summary(vs, "sk-key")

        self.assertTrue(any("Newton" in str(p) for p in captured_prompts))
        self.assertTrue(any("Conservation" in str(p) for p in captured_prompts))


# ---------------------------------------------------------------------------
# Tests: get_rag_chain
# ---------------------------------------------------------------------------

class TestGetRagChain(unittest.TestCase):

    def setUp(self):
        _fresh_state()

    def _build_chain(self, vs, key="sk-key", help_mode=False):
        with patch("core.rag.ChatGroq") as MockGroq, \
             patch("core.rag.ChatPromptTemplate") as MockPrompt, \
             patch("core.rag.create_stuff_documents_chain") as mock_stuff, \
             patch("core.rag.create_retrieval_chain") as mock_rc:
            MockPrompt.from_messages.return_value = MagicMock()
            mock_rc.return_value = MagicMock(name="chain")
            chain = rag.get_rag_chain(vs, key, help_me_mode=help_mode)
            return chain, MockGroq, MockPrompt, mock_rc

    def test_missing_key_raises_before_llm_call(self):
        vs = MagicMock()
        with patch("core.rag.ChatGroq") as MockGroq:
            with self.assertRaises(ValueError):
                rag.get_rag_chain(vs, "")
            MockGroq.assert_not_called()

    def test_chain_stored_in_session_state(self):
        vs = MagicMock()
        chain, *_ = self._build_chain(vs)
        self.assertIn(rag._CHAIN_KEY_BASE, _session_state)
        self.assertIs(_session_state[rag._CHAIN_KEY_BASE], chain)

    def test_second_call_returns_cached_chain(self):
        """LLM client must only be constructed once per session."""
        vs = MagicMock()
        chain1, MockGroq, *_ = self._build_chain(vs, help_mode=False)
        # Second call — should hit cache, not build a new chain
        chain2 = rag.get_rag_chain(vs, "sk-key", help_me_mode=False)
        self.assertIs(chain1, chain2)

    def test_help_mode_uses_different_cache_key(self):
        vs = MagicMock()
        chain_base, *_ = self._build_chain(vs, help_mode=False)
        chain_help, *_ = self._build_chain(vs, help_mode=True)
        self.assertIsNot(chain_base, chain_help)
        self.assertIn(rag._CHAIN_KEY_BASE, _session_state)
        self.assertIn(rag._CHAIN_KEY_HELP, _session_state)

    def test_retriever_uses_retrieval_k(self):
        """Retriever must use _RETRIEVAL_K, not _SUMMARY_RETRIEVAL_K."""
        vs = MagicMock()
        self._build_chain(vs)
        vs.as_retriever.assert_called_once_with(
            search_kwargs={"k": rag._RETRIEVAL_K}
        )

    def test_base_persona_in_system_prompt(self):
        """The base persona string must appear in the system prompt."""
        vs = MagicMock()
        captured_messages = []
        with patch("core.rag.ChatGroq"), \
             patch("core.rag.create_stuff_documents_chain"), \
             patch("core.rag.create_retrieval_chain") as mock_rc, \
             patch("core.rag.ChatPromptTemplate") as MockPrompt:
            MockPrompt.from_messages.side_effect = (
                lambda msgs: captured_messages.extend(msgs) or MagicMock()
            )
            mock_rc.return_value = MagicMock()
            rag.get_rag_chain(vs, "sk-key", help_me_mode=False)

        system_msg = next((m for m in captured_messages if m[0] == "system"), None)
        self.assertIsNotNone(system_msg)
        self.assertIn("Macha", system_msg[1])

    def test_prephelp_addon_included_only_when_flag_set(self):
        """PrepHelp instructions must be in the prompt iff help_me_mode=True."""
        vs = MagicMock()
        captured_base = []
        captured_help = []

        def capture(msgs):
            return msgs  # return msgs so side_effect works

        with patch("core.rag.ChatGroq"), \
             patch("core.rag.create_stuff_documents_chain"), \
             patch("core.rag.create_retrieval_chain") as mock_rc, \
             patch("core.rag.ChatPromptTemplate") as MockPrompt:
            mock_rc.return_value = MagicMock()

            MockPrompt.from_messages.side_effect = lambda m: (
                captured_base.extend(m) or MagicMock()
            )
            rag.get_rag_chain(vs, "sk-key", help_me_mode=False)

            _fresh_state()
            MockPrompt.from_messages.side_effect = lambda m: (
                captured_help.extend(m) or MagicMock()
            )
            rag.get_rag_chain(vs, "sk-key", help_me_mode=True)

        base_system = next(m[1] for m in captured_base if m[0] == "system")
        help_system = next(m[1] for m in captured_help if m[0] == "system")

        self.assertNotIn("MACCHA HELP MODE", base_system)
        self.assertIn("MACCHA HELP MODE", help_system)

    def test_llm_model_name_is_constant(self):
        """The LLM model used must match the module-level _LLM_MODEL constant."""
        vs = MagicMock()
        with patch("core.rag.ChatGroq") as MockGroq, \
             patch("core.rag.ChatPromptTemplate") as MockPrompt, \
             patch("core.rag.create_stuff_documents_chain"), \
             patch("core.rag.create_retrieval_chain") as mock_rc:
            MockPrompt.from_messages.return_value = MagicMock()
            mock_rc.return_value = MagicMock()
            rag.get_rag_chain(vs, "sk-key")

        _, kwargs = MockGroq.call_args
        actual_model = kwargs.get("model") or MockGroq.call_args[1].get("model")
        self.assertEqual(actual_model, rag._LLM_MODEL)

    def test_default_model_is_gpt_oss_120b(self):
        """When GROQ_MODEL is not set, the default must be openai/gpt-oss-120b."""
        import importlib
        import core.rag as rag_mod

        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("GROQ_MODEL", None)
            # Force module-level re-evaluation of _LLM_MODEL
            importlib.reload(rag_mod)

        self.assertEqual(rag_mod._DEFAULT_LLM_MODEL, "openai/gpt-oss-120b")
        # After reload without GROQ_MODEL set, _LLM_MODEL must equal the default
        self.assertEqual(rag_mod._LLM_MODEL, "openai/gpt-oss-120b")

        # Reload again to restore original state for subsequent tests
        importlib.reload(rag_mod)

    def test_groq_model_env_var_overrides_default(self):
        """Setting GROQ_MODEL in the environment must override the default."""
        import importlib
        import core.rag as rag_mod

        with patch.dict(os.environ, {"GROQ_MODEL": "openai/gpt-oss-20b"}):
            importlib.reload(rag_mod)
            self.assertEqual(rag_mod._LLM_MODEL, "openai/gpt-oss-20b")

        # Restore
        importlib.reload(rag_mod)

    def test_blank_groq_model_env_var_falls_back_to_default(self):
        """A blank GROQ_MODEL value must fall back to the default model."""
        import importlib
        import core.rag as rag_mod

        with patch.dict(os.environ, {"GROQ_MODEL": "   "}):
            importlib.reload(rag_mod)
            self.assertEqual(rag_mod._LLM_MODEL, rag_mod._DEFAULT_LLM_MODEL)

        importlib.reload(rag_mod)


if __name__ == "__main__":
    unittest.main()
