"""search.py — backward-compatibility shim.

All logic has moved to services/web_search.py.
Existing code that does ``import search`` or ``from search import ...``
continues to work without modification.
New code should import from services.web_search directly.
"""

from services.web_search import perform_web_search, _MAX_QUERY_LEN

__all__ = ["perform_web_search", "_MAX_QUERY_LEN"]
