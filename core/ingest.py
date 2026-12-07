"""core/ingest.py — document loading, chunking, embedding and FAISS indexing.

Responsibilities
----------------
- Accept raw file bytes (PDF / PPTX).
- Extract text via LangChain document loaders.
- Split text into overlapping chunks.
- Embed chunks with a local HuggingFace sentence-transformer.
- Build and return a FAISS vector index.

Streamlit is used only for user-facing status messages (st.warning / st.info /
st.error) and for the @st.cache_resource decorator on the internal builder.
No session_state is read or written here.
"""

import os
import tempfile

import streamlit as st
from langchain_community.document_loaders import PyPDFLoader, UnstructuredPowerPointLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.vectorstores import FAISS
from langchain_huggingface import HuggingFaceEmbeddings

from core.utils import files_cache_key

# Embedding model — fixed so callers never need to know the model name
_EMBEDDING_MODEL = "sentence-transformers/paraphrase-MiniLM-L3-v2"

# Chunking parameters
_CHUNK_SIZE    = 1000
_CHUNK_OVERLAP = 150


# ---------------------------------------------------------------------------
# Internal: file loader (PDF + PPTX, with PDF fallback)
# ---------------------------------------------------------------------------

def load_file(temp_path: str, filename: str) -> list:
    """Load LangChain Document objects from a file on disk.

    Uses ``PyPDFLoader`` as the primary loader for PDFs and falls back to
    ``UnstructuredPDFLoader`` when the primary returns no usable text
    (e.g. for some complex layouts).  PPTX files use
    ``UnstructuredPowerPointLoader``.

    Parameters
    ----------
    temp_path:
        Absolute path to the file on disk.
    filename:
        Original file name, used only for log messages and extension detection.

    Returns
    -------
    list
        A (possibly empty) list of LangChain ``Document`` objects.
    """
    docs: list = []
    ext = filename.lower()

    if ext.endswith(".pdf"):
        try:
            loader = PyPDFLoader(temp_path)
            docs = loader.load()
        except Exception as e:
            st.warning(f"⚠️ Primary PDF loader failed for {filename}: {e}")

        # Fallback when primary returns nothing useful
        if not docs or all(not d.page_content.strip() for d in docs):
            try:
                from langchain_community.document_loaders import UnstructuredPDFLoader
                loader2 = UnstructuredPDFLoader(temp_path, mode="elements")
                docs = loader2.load()
                if docs:
                    st.info(f"ℹ️ Used fallback text extractor for {filename}")
            except Exception as e2:
                st.warning(f"⚠️ Fallback loader also failed for {filename}: {e2}")

    elif ext.endswith((".pptx", ".ppt")):
        try:
            loader = UnstructuredPowerPointLoader(temp_path)
            docs = loader.load()
        except Exception as e:
            st.warning(f"⚠️ Could not load {filename}: {e}")

    return docs


# ---------------------------------------------------------------------------
# Internal: vectorstore builder (st.cache_resource-decorated)
# ---------------------------------------------------------------------------

@st.cache_resource(show_spinner=False)
def _build_vectorstore(cache_key: str, file_data: list) -> FAISS:
    """Build a FAISS vectorstore from a list of (filename, raw_bytes) tuples.

    ``st.cache_resource`` caches the return value using ``cache_key`` as the
    lookup key.  By passing only plain Python types (str, bytes) the decorator
    can hash the arguments without warnings.

    Parameters
    ----------
    cache_key:
        Stable string derived from file names and content hashes.
    file_data:
        ``list[tuple[str, bytes]]`` — filename and raw file bytes.
    """
    all_docs: list = []

    for filename, raw_bytes in file_data:
        suffix = os.path.splitext(filename)[1].lower()
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            tmp.write(raw_bytes)
            temp_path = tmp.name

        try:
            docs = load_file(temp_path, filename)
        finally:
            if os.path.exists(temp_path):
                os.remove(temp_path)

        # Drop blank pages
        docs = [d for d in docs if d.page_content.strip()]

        if docs:
            all_docs.extend(docs)
        else:
            st.error(
                f"❌ **{filename}** — no readable text found. "
                "This looks like a scanned/image-based PDF. "
                "Please export it as a text-based PDF."
            )

    if not all_docs:
        raise ValueError(
            "No readable text could be extracted from any uploaded file.\n"
            "Tip: Make sure your PDF is not a scanned image. "
            "Try opening it and selecting text with Ctrl+A — "
            "if you can't select text, it's image-based."
        )

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=_CHUNK_SIZE,
        chunk_overlap=_CHUNK_OVERLAP,
    )
    chunks = splitter.split_documents(all_docs)

    if not chunks:
        raise ValueError(
            "Documents loaded but produced no usable chunks. "
            "The file may contain only images or negligible text."
        )

    embeddings = HuggingFaceEmbeddings(model_name=_EMBEDDING_MODEL)
    return FAISS.from_documents(chunks, embeddings)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def process_documents(uploaded_files) -> FAISS:
    """Convert a list of Streamlit ``UploadedFile`` objects into a FAISS index.

    Uses content hashing to build a stable cache key so the expensive
    embedding step is skipped when the same files are submitted again.

    Parameters
    ----------
    uploaded_files:
        List of Streamlit ``UploadedFile`` objects from ``st.file_uploader``.

    Returns
    -------
    FAISS
        A populated FAISS vectorstore ready for similarity search.
    """
    cache_key = files_cache_key(uploaded_files)
    file_data: list = []
    for f in uploaded_files:
        f.seek(0)
        file_data.append((f.name, f.read()))
        f.seek(0)
    return _build_vectorstore(cache_key, file_data)
