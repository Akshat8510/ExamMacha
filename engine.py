"""engine.py — backward-compatibility shim.

All logic has moved to the core/ package:
  - core/utils.py   : validate_api_key, _file_digest, _files_cache_key
  - core/ingest.py  : load_file, _build_vectorstore, process_documents
  - core/rag.py     : get_doc_summary, get_rag_chain

This file re-exports every public name so that existing code that does
``import engine`` or ``from engine import ...`` continues to work without
modification.  New code should import from the core/ package directly.
"""

from core.utils import validate_api_key, file_digest as _file_digest, files_cache_key as _files_cache_key
from core.ingest import load_file as _load_file, _build_vectorstore, process_documents
from core.rag import get_doc_summary, get_rag_chain

# Expose the private helpers under their old names so existing tests that
# patch ``engine._file_digest`` or call ``engine._load_file`` still work.
_file_digest    = _file_digest       # noqa: F811
_files_cache_key = _files_cache_key  # noqa: F811
_load_file      = _load_file         # noqa: F811

__all__ = [
    "validate_api_key",
    "_file_digest",
    "_files_cache_key",
    "_build_vectorstore",
    "_load_file",
    "process_documents",
    "get_doc_summary",
    "get_rag_chain",
]
