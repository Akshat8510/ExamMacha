"""Tests for the engine.py shim and the core/ modules it re-exports.

After refactoring, engine.py is a thin shim that re-exports from:
  - core.utils   : validate_api_key, _file_digest, _files_cache_key
  - core.ingest  : _load_file, _build_vectorstore, process_documents
  - core.rag     : get_doc_summary, get_rag_chain

These tests verify:
1. The shim re-exports every expected name correctly.
2. The core logic (now in core.*) still behaves correctly when
   accessed through the shim — patch targets updated to core.* modules.
3. The original test contracts (caching, error messages, return values)
   are preserved exactly.
"""

import hashlib
import sys
import types
import unittest
from unittest.mock import MagicMock, patch


# ---------------------------------------------------------------------------
# Stubs — must be installed before any project import
# ---------------------------------------------------------------------------

def _make_module(name):
    mod = types.ModuleType(name)
    sys.modules[name] = mod
    return mod

st = _make_module("streamlit")
st.cache_resource = lambda **kw: (lambda f: f)
st.warning        = lambda *a, **kw: None
st.info           = lambda *a, **kw: None
st.error          = lambda *a, **kw: None
st.session_state  = {}
_make_module("streamlit.components.v1")

for _mod in [
    "langchain_groq",
    "langchain_community",
    "langchain_community.document_loaders",
    "langchain_text_splitters",
    "langchain_community.vectorstores",
    "langchain_huggingface",
    "langchain_core",
    "langchain_core.prompts",
    "langchain",
    "langchain.chains",
    "langchain.chains.combine_documents",
]:
    _make_module(_mod)

sys.modules["langchain_groq"].ChatGroq = MagicMock
sys.modules["langchain_community.document_loaders"].PyPDFLoader = MagicMock
sys.modules["langchain_community.document_loaders"].UnstructuredPowerPointLoader = MagicMock
sys.modules["langchain_text_splitters"].RecursiveCharacterTextSplitter = MagicMock
sys.modules["langchain_community.vectorstores"].FAISS = MagicMock
sys.modules["langchain_huggingface"].HuggingFaceEmbeddings = MagicMock
sys.modules["langchain_core.prompts"].ChatPromptTemplate = MagicMock
sys.modules["langchain.chains"].create_retrieval_chain = MagicMock
sys.modules["langchain.chains.combine_documents"].create_stuff_documents_chain = MagicMock

import engine  # noqa: E402  (import after stubs)


# ---------------------------------------------------------------------------
# Helper: minimal UploadedFile stand-in
# ---------------------------------------------------------------------------

class FakeUploadedFile:
    def __init__(self, name: str, content: bytes = b"hello world"):
        self.name  = name
        self._data = content
        self._pos  = 0

    def read(self, n: int = -1) -> bytes:
        data = self._data[self._pos:] if n == -1 else self._data[self._pos:self._pos + n]
        self._pos += len(data)
        return data

    def seek(self, pos: int) -> None:
        self._pos = pos

    def getbuffer(self) -> bytes:
        return self._data


# ---------------------------------------------------------------------------
# Tests: shim re-exports expected names
# ---------------------------------------------------------------------------

class TestShimExports(unittest.TestCase):
    """Verify that the engine shim exposes every name the old module did."""

    def test_validate_api_key_exported(self):
        self.assertTrue(callable(engine.validate_api_key))

    def test_file_digest_exported(self):
        self.assertTrue(callable(engine._file_digest))

    def test_files_cache_key_exported(self):
        self.assertTrue(callable(engine._files_cache_key))

    def test_load_file_exported(self):
        self.assertTrue(callable(engine._load_file))

    def test_build_vectorstore_exported(self):
        self.assertTrue(callable(engine._build_vectorstore))

    def test_process_documents_exported(self):
        self.assertTrue(callable(engine.process_documents))

    def test_get_doc_summary_exported(self):
        self.assertTrue(callable(engine.get_doc_summary))

    def test_get_rag_chain_exported(self):
        self.assertTrue(callable(engine.get_rag_chain))


# ---------------------------------------------------------------------------
# Tests: _file_digest  (via shim — exercises core.utils)
# ---------------------------------------------------------------------------

class TestFileDigest(unittest.TestCase):

    def test_same_content_same_digest(self):
        f1 = FakeUploadedFile("a.pdf", b"content")
        f2 = FakeUploadedFile("b.pdf", b"content")
        self.assertEqual(engine._file_digest(f1), engine._file_digest(f2))

    def test_different_content_different_digest(self):
        f1 = FakeUploadedFile("a.pdf", b"hello")
        f2 = FakeUploadedFile("a.pdf", b"world")
        self.assertNotEqual(engine._file_digest(f1), engine._file_digest(f2))

    def test_seek_reset_after_digest(self):
        f = FakeUploadedFile("a.pdf", b"data")
        engine._file_digest(f)
        self.assertEqual(f.read(), b"data")

    def test_digest_is_sha256_hex(self):
        content = b"test"
        f = FakeUploadedFile("a.pdf", content)
        self.assertEqual(engine._file_digest(f), hashlib.sha256(content).hexdigest())


# ---------------------------------------------------------------------------
# Tests: _files_cache_key  (via shim — exercises core.utils)
# ---------------------------------------------------------------------------

class TestFilesCacheKey(unittest.TestCase):

    def test_key_contains_filename(self):
        f = FakeUploadedFile("notes.pdf", b"abc")
        self.assertIn("notes.pdf", engine._files_cache_key([f]))

    def test_key_changes_with_content(self):
        f1 = FakeUploadedFile("notes.pdf", b"v1")
        f2 = FakeUploadedFile("notes.pdf", b"v2")
        self.assertNotEqual(
            engine._files_cache_key([f1]),
            engine._files_cache_key([f2]),
        )

    def test_multiple_files_separated(self):
        f1 = FakeUploadedFile("a.pdf", b"aaa")
        f2 = FakeUploadedFile("b.pdf", b"bbb")
        key = engine._files_cache_key([f1, f2])
        self.assertIn("a.pdf", key)
        self.assertIn("b.pdf", key)
        self.assertIn("|", key)


# ---------------------------------------------------------------------------
# Tests: validate_api_key  (via shim — exercises core.utils)
# ---------------------------------------------------------------------------

class TestValidateApiKey(unittest.TestCase):

    def test_valid_key_returned(self):
        self.assertEqual(engine.validate_api_key("sk-abc"), "sk-abc")

    def test_whitespace_stripped(self):
        self.assertEqual(engine.validate_api_key("  sk-abc  "), "sk-abc")

    def test_none_raises(self):
        with self.assertRaises(ValueError):
            engine.validate_api_key(None)

    def test_empty_raises(self):
        with self.assertRaises(ValueError):
            engine.validate_api_key("")

    def test_whitespace_only_raises(self):
        with self.assertRaises(ValueError):
            engine.validate_api_key("   ")

    def test_custom_name_in_error(self):
        with self.assertRaises(ValueError) as ctx:
            engine.validate_api_key(None, "TAVILY_API_KEY")
        self.assertIn("TAVILY_API_KEY", str(ctx.exception))


# ---------------------------------------------------------------------------
# Tests: _load_file  — patch core.ingest where the logic lives
# ---------------------------------------------------------------------------

class TestLoadFile(unittest.TestCase):

    @patch("core.ingest.PyPDFLoader")
    def test_pdf_loads_via_primary(self, MockLoader):
        fake_doc = MagicMock()
        fake_doc.page_content = "Some text"
        MockLoader.return_value.load.return_value = [fake_doc]

        docs = engine._load_file("/tmp/test.pdf", "test.pdf")
        self.assertEqual(len(docs), 1)
        MockLoader.assert_called_once_with("/tmp/test.pdf")

    @patch("core.ingest.PyPDFLoader")
    def test_pdf_primary_failure_returns_empty(self, MockLoader):
        MockLoader.return_value.load.side_effect = RuntimeError("parse error")
        docs = engine._load_file("/tmp/bad.pdf", "bad.pdf")
        self.assertIsInstance(docs, list)

    @patch("core.ingest.UnstructuredPowerPointLoader")
    def test_pptx_loads(self, MockLoader):
        fake_doc = MagicMock()
        fake_doc.page_content = "Slide text"
        MockLoader.return_value.load.return_value = [fake_doc]

        docs = engine._load_file("/tmp/deck.pptx", "deck.pptx")
        self.assertEqual(len(docs), 1)

    def test_unsupported_extension_returns_empty(self):
        docs = engine._load_file("/tmp/notes.txt", "notes.txt")
        self.assertEqual(docs, [])


# ---------------------------------------------------------------------------
# Tests: _build_vectorstore  — patch core.ingest where the logic lives
# ---------------------------------------------------------------------------

class TestBuildVectorstore(unittest.TestCase):

    @patch("core.ingest.FAISS")
    @patch("core.ingest.HuggingFaceEmbeddings")
    @patch("core.ingest.RecursiveCharacterTextSplitter")
    @patch("core.ingest.load_file")
    def test_build_creates_faiss_index(
        self, mock_load, mock_splitter_cls, mock_embeddings_cls, mock_faiss
    ):
        fake_doc = MagicMock()
        fake_doc.page_content = "Some meaningful content"
        mock_load.return_value = [fake_doc]

        fake_chunk = MagicMock()
        fake_chunk.page_content = "chunk"
        mock_splitter_cls.return_value.split_documents.return_value = [fake_chunk]
        mock_faiss.from_documents.return_value = MagicMock()

        result = engine._build_vectorstore("test_key", [("notes.pdf", b"bytes")])

        mock_faiss.from_documents.assert_called_once()
        self.assertIsNotNone(result)

    @patch("core.ingest.load_file")
    def test_raises_when_no_docs_extracted(self, mock_load):
        mock_load.return_value = []
        with self.assertRaises(ValueError) as ctx:
            engine._build_vectorstore("key", [("empty.pdf", b"bytes")])
        self.assertIn("No readable text", str(ctx.exception))

    @patch("core.ingest.FAISS")
    @patch("core.ingest.HuggingFaceEmbeddings")
    @patch("core.ingest.RecursiveCharacterTextSplitter")
    @patch("core.ingest.load_file")
    def test_raises_when_no_chunks(
        self, mock_load, mock_splitter_cls, mock_embeddings_cls, mock_faiss
    ):
        fake_doc = MagicMock()
        fake_doc.page_content = "content"
        mock_load.return_value = [fake_doc]
        mock_splitter_cls.return_value.split_documents.return_value = []

        with self.assertRaises(ValueError) as ctx:
            engine._build_vectorstore("key", [("notes.pdf", b"bytes")])
        self.assertIn("no usable chunks", str(ctx.exception))

    @patch("core.ingest.load_file")
    def test_blank_pages_filtered(self, mock_load):
        blank = MagicMock()
        blank.page_content = "   "
        mock_load.return_value = [blank]
        with self.assertRaises(ValueError):
            engine._build_vectorstore("key", [("notes.pdf", b"bytes")])


# ---------------------------------------------------------------------------
# Tests: get_doc_summary  — patch core.rag where the logic lives
# ---------------------------------------------------------------------------

class TestGetDocSummary(unittest.TestCase):

    def test_returns_llm_content(self):
        fake_vs = MagicMock()
        fake_retriever = MagicMock()
        fake_retriever.invoke.return_value = [
            MagicMock(page_content="Topic: Thermodynamics")
        ]
        fake_vs.as_retriever.return_value = fake_retriever

        fake_response = MagicMock()
        fake_response.content = "Hey! Your notes cover Thermodynamics."

        with patch("core.rag.ChatGroq") as MockGroq:
            MockGroq.return_value.invoke.return_value = fake_response
            result = engine.get_doc_summary(fake_vs, "sk-valid-key")

        self.assertEqual(result, "Hey! Your notes cover Thermodynamics.")

    def test_llm_error_returns_fallback(self):
        fake_vs = MagicMock()
        fake_retriever = MagicMock()
        fake_retriever.invoke.return_value = []
        fake_vs.as_retriever.return_value = fake_retriever

        with patch("core.rag.ChatGroq") as MockGroq:
            MockGroq.return_value.invoke.side_effect = RuntimeError("timeout")
            result = engine.get_doc_summary(fake_vs, "sk-valid-key")

        self.assertIn("auto-summary failed", result)

    def test_missing_api_key_raises(self):
        with self.assertRaises(ValueError):
            engine.get_doc_summary(MagicMock(), "")


# ---------------------------------------------------------------------------
# Tests: get_rag_chain  — patch core.rag where the logic lives
# ---------------------------------------------------------------------------

class TestGetRagChain(unittest.TestCase):

    def setUp(self):
        # Reset session_state before each test so caching tests are isolated.
        st.session_state = {}
        sys.modules["streamlit"].session_state = {}
        # Also clear core.rag's reference to st.session_state
        import core.rag as _rag_mod
        _rag_mod.st.session_state = {}

    @patch("core.rag.create_retrieval_chain")
    @patch("core.rag.create_stuff_documents_chain")
    @patch("core.rag.ChatPromptTemplate")
    @patch("core.rag.ChatGroq")
    def test_chain_built_and_cached(self, MockGroq, MockPrompt, mock_stuff, mock_retrieval):
        fake_chain = MagicMock()
        mock_retrieval.return_value = fake_chain
        MockPrompt.from_messages.return_value = MagicMock()

        fake_vs = MagicMock()
        chain1 = engine.get_rag_chain(fake_vs, "sk-key", help_me_mode=False)
        chain2 = engine.get_rag_chain(fake_vs, "sk-key", help_me_mode=False)

        self.assertIs(chain1, chain2)
        MockGroq.assert_called_once()

    @patch("core.rag.create_retrieval_chain")
    @patch("core.rag.create_stuff_documents_chain")
    @patch("core.rag.ChatPromptTemplate")
    @patch("core.rag.ChatGroq")
    def test_help_mode_produces_separate_chain(self, MockGroq, MockPrompt, mock_stuff, mock_retrieval):
        mock_retrieval.side_effect = [MagicMock(), MagicMock()]
        MockPrompt.from_messages.return_value = MagicMock()

        fake_vs = MagicMock()
        chain_base = engine.get_rag_chain(fake_vs, "sk-key", help_me_mode=False)
        chain_help = engine.get_rag_chain(fake_vs, "sk-key", help_me_mode=True)

        self.assertIsNot(chain_base, chain_help)

    def test_missing_api_key_raises(self):
        with self.assertRaises(ValueError):
            engine.get_rag_chain(MagicMock(), None)


if __name__ == "__main__":
    unittest.main()
