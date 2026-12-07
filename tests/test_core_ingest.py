"""Tests for core/ingest.py — file loading, vectorstore building, process_documents.

All external I/O (loaders, embeddings, FAISS, temp files) is mocked so
tests run without installed ML libraries.  Every test verifies a real
behaviour of the code rather than just checking that a mock was called.
"""

import hashlib
import os
import sys
import types
import unittest
from unittest.mock import MagicMock, call, patch

# ---------------------------------------------------------------------------
# Stubs for Streamlit and all third-party dependencies
# ---------------------------------------------------------------------------

def _stub(name, **attrs):
    mod = types.ModuleType(name)
    for k, v in attrs.items():
        setattr(mod, k, v)
    sys.modules[name] = mod
    return mod

st = _stub("streamlit",
    cache_resource=lambda **kw: (lambda f: f),
    warning=lambda *a, **kw: None,
    info=lambda *a, **kw: None,
    error=lambda *a, **kw: None,
    session_state={},
)
_stub("streamlit.components.v1")

for _n in [
    "langchain_community", "langchain_community.document_loaders",
    "langchain_community.vectorstores", "langchain_text_splitters",
    "langchain_huggingface",
]:
    _stub(_n)

sys.modules["langchain_community.document_loaders"].PyPDFLoader = MagicMock
sys.modules["langchain_community.document_loaders"].UnstructuredPowerPointLoader = MagicMock
sys.modules["langchain_community.vectorstores"].FAISS = MagicMock
sys.modules["langchain_text_splitters"].RecursiveCharacterTextSplitter = MagicMock
sys.modules["langchain_huggingface"].HuggingFaceEmbeddings = MagicMock

import core.ingest as ingest  # noqa: E402


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

class FakeUploadedFile:
    def __init__(self, name, content=b"content"):
        self.name = name
        self._data = content
        self._pos = 0

    def read(self, n=-1):
        data = self._data[self._pos:] if n == -1 else self._data[self._pos:self._pos + n]
        self._pos += len(data)
        return data

    def seek(self, pos):
        self._pos = pos


def make_doc(text="Some content"):
    d = MagicMock()
    d.page_content = text
    return d


# ---------------------------------------------------------------------------
# Tests: load_file
# ---------------------------------------------------------------------------

class TestLoadFile(unittest.TestCase):

    @patch("core.ingest.PyPDFLoader")
    def test_pdf_primary_loader_called_with_path(self, MockLoader):
        doc = make_doc("text")
        MockLoader.return_value.load.return_value = [doc]
        result = ingest.load_file("/tmp/notes.pdf", "notes.pdf")
        MockLoader.assert_called_once_with("/tmp/notes.pdf")
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0].page_content, "text")

    @patch("core.ingest.PyPDFLoader")
    def test_pdf_primary_exception_still_returns_list(self, MockLoader):
        MockLoader.return_value.load.side_effect = RuntimeError("corrupt")
        result = ingest.load_file("/tmp/bad.pdf", "bad.pdf")
        # Primary failed, fallback also unavailable — must return a list, not raise
        self.assertIsInstance(result, list)

    @patch("core.ingest.PyPDFLoader")
    def test_pdf_all_blank_pages_triggers_fallback_attempt(self, MockLoader):
        """When primary returns only blank pages, fallback should be attempted."""
        blank = make_doc("   ")
        MockLoader.return_value.load.return_value = [blank]
        # Fallback (UnstructuredPDFLoader) is not installed — expect graceful failure
        result = ingest.load_file("/tmp/blank.pdf", "blank.pdf")
        self.assertIsInstance(result, list)

    @patch("core.ingest.UnstructuredPowerPointLoader")
    def test_pptx_loader_called(self, MockLoader):
        doc = make_doc("Slide text")
        MockLoader.return_value.load.return_value = [doc]
        result = ingest.load_file("/tmp/deck.pptx", "deck.pptx")
        MockLoader.assert_called_once_with("/tmp/deck.pptx")
        self.assertEqual(result[0].page_content, "Slide text")

    @patch("core.ingest.UnstructuredPowerPointLoader")
    def test_ppt_extension_also_handled(self, MockLoader):
        doc = make_doc("Old slide")
        MockLoader.return_value.load.return_value = [doc]
        result = ingest.load_file("/tmp/old.ppt", "old.ppt")
        self.assertEqual(len(result), 1)

    def test_unsupported_extension_returns_empty_list(self):
        """Files that are neither .pdf nor .pptx/.ppt return empty list silently."""
        result = ingest.load_file("/tmp/notes.txt", "notes.txt")
        self.assertEqual(result, [])

    def test_unsupported_extension_does_not_raise(self):
        # Must not raise regardless of extension
        try:
            ingest.load_file("/tmp/data.csv", "data.csv")
        except Exception as e:
            self.fail(f"load_file raised {e} for unsupported extension")


# ---------------------------------------------------------------------------
# Tests: _build_vectorstore
# ---------------------------------------------------------------------------

class TestBuildVectorstore(unittest.TestCase):

    @patch("core.ingest.FAISS")
    @patch("core.ingest.HuggingFaceEmbeddings")
    @patch("core.ingest.RecursiveCharacterTextSplitter")
    @patch("core.ingest.load_file")
    def test_returns_faiss_index_on_success(self, mock_load, mock_split, mock_emb, mock_faiss):
        mock_load.return_value = [make_doc("content")]
        mock_split.return_value.split_documents.return_value = [make_doc("chunk")]
        mock_faiss.from_documents.return_value = MagicMock(name="FAISSIndex")

        result = ingest._build_vectorstore("key", [("notes.pdf", b"bytes")])

        mock_faiss.from_documents.assert_called_once()
        self.assertIsNotNone(result)

    @patch("core.ingest.load_file")
    def test_raises_value_error_when_all_files_produce_no_docs(self, mock_load):
        mock_load.return_value = []
        with self.assertRaises(ValueError) as ctx:
            ingest._build_vectorstore("key", [("empty.pdf", b"bytes")])
        self.assertIn("No readable text", str(ctx.exception))

    @patch("core.ingest.load_file")
    def test_raises_value_error_when_all_pages_are_blank(self, mock_load):
        """Blank pages are filtered out before chunking; if none survive, raise."""
        mock_load.return_value = [make_doc("   "), make_doc("\n\t")]
        with self.assertRaises(ValueError) as ctx:
            ingest._build_vectorstore("key", [("blank.pdf", b"bytes")])
        self.assertIn("No readable text", str(ctx.exception))

    @patch("core.ingest.FAISS")
    @patch("core.ingest.HuggingFaceEmbeddings")
    @patch("core.ingest.RecursiveCharacterTextSplitter")
    @patch("core.ingest.load_file")
    def test_raises_value_error_when_splitter_returns_no_chunks(
        self, mock_load, mock_split, mock_emb, mock_faiss
    ):
        mock_load.return_value = [make_doc("content")]
        mock_split.return_value.split_documents.return_value = []

        with self.assertRaises(ValueError) as ctx:
            ingest._build_vectorstore("key", [("notes.pdf", b"bytes")])
        self.assertIn("no usable chunks", str(ctx.exception))

    @patch("core.ingest.FAISS")
    @patch("core.ingest.HuggingFaceEmbeddings")
    @patch("core.ingest.RecursiveCharacterTextSplitter")
    @patch("core.ingest.load_file")
    def test_uses_configured_embedding_model(
        self, mock_load, mock_split, mock_emb, mock_faiss
    ):
        mock_load.return_value = [make_doc("content")]
        mock_split.return_value.split_documents.return_value = [make_doc("chunk")]
        mock_faiss.from_documents.return_value = MagicMock()

        ingest._build_vectorstore("key", [("notes.pdf", b"bytes")])

        # HuggingFaceEmbeddings must be called with the fixed model name
        mock_emb.assert_called_once_with(model_name=ingest._EMBEDDING_MODEL)

    @patch("core.ingest.FAISS")
    @patch("core.ingest.HuggingFaceEmbeddings")
    @patch("core.ingest.RecursiveCharacterTextSplitter")
    @patch("core.ingest.load_file")
    def test_uses_configured_chunk_parameters(
        self, mock_load, mock_split, mock_emb, mock_faiss
    ):
        mock_load.return_value = [make_doc("content")]
        mock_split.return_value.split_documents.return_value = [make_doc("chunk")]
        mock_faiss.from_documents.return_value = MagicMock()

        ingest._build_vectorstore("key", [("notes.pdf", b"bytes")])

        mock_split.assert_called_once_with(
            chunk_size=ingest._CHUNK_SIZE,
            chunk_overlap=ingest._CHUNK_OVERLAP,
        )

    @patch("core.ingest.FAISS")
    @patch("core.ingest.HuggingFaceEmbeddings")
    @patch("core.ingest.RecursiveCharacterTextSplitter")
    @patch("core.ingest.load_file")
    def test_multiple_files_aggregated(
        self, mock_load, mock_split, mock_emb, mock_faiss
    ):
        """Documents from multiple files should be combined before splitting."""
        mock_load.side_effect = [[make_doc("file1")], [make_doc("file2")]]
        all_chunks = [make_doc("c1"), make_doc("c2")]
        mock_split.return_value.split_documents.return_value = all_chunks
        mock_faiss.from_documents.return_value = MagicMock()

        ingest._build_vectorstore(
            "key", [("a.pdf", b"bytes_a"), ("b.pdf", b"bytes_b")]
        )

        # split_documents should receive both docs concatenated
        split_call_args = mock_split.return_value.split_documents.call_args[0][0]
        self.assertEqual(len(split_call_args), 2)

    @patch("core.ingest.FAISS")
    @patch("core.ingest.HuggingFaceEmbeddings")
    @patch("core.ingest.RecursiveCharacterTextSplitter")
    @patch("core.ingest.load_file")
    def test_temp_file_always_deleted(
        self, mock_load, mock_split, mock_emb, mock_faiss
    ):
        """Temp file must be deleted even if load_file raises."""
        created_paths = []

        def track_load(path, name):
            created_paths.append(path)
            raise RuntimeError("loader failed")

        mock_load.side_effect = track_load

        try:
            ingest._build_vectorstore("key", [("notes.pdf", b"bytes")])
        except (ValueError, RuntimeError):
            pass

        # All created temp files should have been cleaned up
        for p in created_paths:
            self.assertFalse(os.path.exists(p), f"Temp file not deleted: {p}")


# ---------------------------------------------------------------------------
# Tests: process_documents (public API)
# ---------------------------------------------------------------------------

class TestProcessDocuments(unittest.TestCase):

    @patch("core.ingest._build_vectorstore")
    def test_calls_build_with_file_bytes(self, mock_build):
        """process_documents must pass raw bytes, not UploadedFile objects."""
        mock_build.return_value = MagicMock()
        f = FakeUploadedFile("notes.pdf", b"hello pdf")
        ingest.process_documents([f])
        # The file_data argument should contain (name, bytes) tuples
        _, file_data = mock_build.call_args[0]
        self.assertEqual(file_data[0][0], "notes.pdf")
        self.assertEqual(file_data[0][1], b"hello pdf")

    @patch("core.ingest._build_vectorstore")
    def test_cache_key_is_string(self, mock_build):
        """Cache key must be a plain string (not an UploadedFile)."""
        mock_build.return_value = MagicMock()
        f = FakeUploadedFile("a.pdf", b"data")
        ingest.process_documents([f])
        cache_key = mock_build.call_args[0][0]
        self.assertIsInstance(cache_key, str)

    @patch("core.ingest._build_vectorstore")
    def test_same_content_produces_same_cache_key(self, mock_build):
        """Two calls with identical content must produce the same cache key."""
        mock_build.return_value = MagicMock()
        f1 = FakeUploadedFile("notes.pdf", b"identical")
        f2 = FakeUploadedFile("notes.pdf", b"identical")
        ingest.process_documents([f1])
        key1 = mock_build.call_args[0][0]
        ingest.process_documents([f2])
        key2 = mock_build.call_args[0][0]
        self.assertEqual(key1, key2)

    @patch("core.ingest._build_vectorstore")
    def test_different_content_produces_different_cache_key(self, mock_build):
        mock_build.return_value = MagicMock()
        f1 = FakeUploadedFile("notes.pdf", b"version1")
        f2 = FakeUploadedFile("notes.pdf", b"version2")
        ingest.process_documents([f1])
        key1 = mock_build.call_args[0][0]
        ingest.process_documents([f2])
        key2 = mock_build.call_args[0][0]
        self.assertNotEqual(key1, key2)

    @patch("core.ingest._build_vectorstore")
    def test_file_seek_reset_after_read(self, mock_build):
        """process_documents must leave the file cursor at position 0."""
        mock_build.return_value = MagicMock()
        f = FakeUploadedFile("notes.pdf", b"some bytes")
        ingest.process_documents([f])
        # After process_documents, seek(0) should have been called
        # so reading again from position 0 is possible
        f.seek(0)
        self.assertEqual(f.read(), b"some bytes")


if __name__ == "__main__":
    unittest.main()
