"""services/web_search.py — Tavily web search integration.

Responsibilities
----------------
- Accept a plain string query.
- Call the Tavily Search API.
- Return a formatted, source-labelled string of results.

This module never raises exceptions to callers — all error conditions are
handled internally and returned as informative strings.  The contract is:
``perform_web_search(query: str) -> str`` always returns a str.
"""

import os

from langchain_community.tools.tavily_search import TavilySearchResults

# Tavily rejects queries beyond ~400 characters; truncate proactively.
_MAX_QUERY_LEN = 400


def perform_web_search(query: str) -> str:
    """Search the web using Tavily and return formatted, source-labelled results.

    Parameters
    ----------
    query:
        The search query string.  Very long queries are silently truncated to
        ``_MAX_QUERY_LEN`` characters before being sent to the API.

    Returns
    -------
    str
        Formatted results ready to be prepended to an LLM prompt, or an
        informative message explaining why no results were returned.
        Never raises.
    """
    if not query or not query.strip():
        return "Search skipped: empty query."

    api_key = os.getenv("TAVILY_API_KEY")
    if not api_key or not api_key.strip():
        return "Search skipped: No Tavily API key found in environment."

    trimmed_query = query.strip()[:_MAX_QUERY_LEN]

    try:
        search_tool = TavilySearchResults(api_key=api_key.strip(), max_results=4)
        results = search_tool.invoke(trimmed_query)

        if not results:
            return "No web results found for this query."

        formatted = []
        for i, r in enumerate(results, 1):
            url     = r.get("url", "")
            content = r.get("content", "").strip()
            if content:
                formatted.append(f"[Source {i}] {url}\n{content}")

        return "\n\n".join(formatted) if formatted else "No usable content in web results."

    except Exception as e:
        return f"Web search error: {e}"
