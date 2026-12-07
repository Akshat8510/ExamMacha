"""config.py — application configuration and startup validation.

Responsibilities
----------------
- Load environment variables from .env (via python-dotenv).
- Validate that required API keys are present before the app renders.
- Provide a single place to change Streamlit page-config settings.

Nothing in this file performs LLM calls, renders UI widgets (other than a
fatal error message), or imports from other project modules.
"""

import os

import streamlit as st
from dotenv import load_dotenv

# Load .env on import so os.getenv() works everywhere.
load_dotenv()

# ---------------------------------------------------------------------------
# Page configuration — called once before any st.* rendering
# ---------------------------------------------------------------------------

PAGE_TITLE = "PrepGraph Studio"
PAGE_ICON  = "🎓"


def configure_page() -> None:
    """Call ``st.set_page_config`` with the application's standard settings.

    Must be the **first** Streamlit call in app.py.
    """
    st.set_page_config(
        page_title=PAGE_TITLE,
        page_icon=PAGE_ICON,
        layout="wide",
        initial_sidebar_state="expanded",
    )


# ---------------------------------------------------------------------------
# Startup validation
# ---------------------------------------------------------------------------

def validate_environment() -> None:
    """Stop the app with a clear message when required API keys are absent.

    Checks ``GROQ_API_KEY`` (mandatory).  ``TAVILY_API_KEY`` is optional and
    is validated lazily in ``services/web_search.py`` only when web search is
    actually invoked.
    """
    groq_key = os.getenv("GROQ_API_KEY")
    if not groq_key or not groq_key.strip():
        st.error(
            "🔑 **GROQ_API_KEY is not set.**\n\n"
            "Add it to your `.env` file in the project root:\n"
            "```\nGROQ_API_KEY=your_key_here\n```\n\n"
            "Get your key at [Groq Console](https://console.groq.com/keys)"
        )
        st.stop()
