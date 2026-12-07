"""Import smoke test — verifies every new module can be imported in isolation.

Run with: python3 tests/smoke_imports.py

Each import is wrapped so failures are reported individually rather than
stopping at the first error.  Exit code is 0 only when all imports succeed.
"""

import sys
import types

# ---------------------------------------------------------------------------
# Minimal stubs for Streamlit and all third-party libraries.
# The goal is NOT to test LangChain — just to verify our own module
# boundaries (no circular imports, no missing internal references).
# ---------------------------------------------------------------------------

def _stub(name, **attrs):
    mod = types.ModuleType(name)
    for k, v in attrs.items():
        setattr(mod, k, v)
    sys.modules[name] = mod
    return mod

from unittest.mock import MagicMock

# Streamlit
st = _stub("streamlit",
    cache_resource=lambda **kw: (lambda f: f),
    warning=lambda *a, **kw: None,
    info=lambda *a, **kw: None,
    error=lambda *a, **kw: None,
    markdown=lambda *a, **kw: None,
    button=lambda *a, **kw: False,
    radio=lambda *a, **kw: None,
    toggle=lambda *a, **kw: False,
    file_uploader=lambda *a, **kw: None,
    spinner=lambda *a, **kw: types.SimpleNamespace(
        __enter__=lambda s: None, __exit__=lambda s, *a: None),
    chat_input=lambda *a, **kw: None,
    chat_message=lambda *a, **kw: types.SimpleNamespace(
        __enter__=lambda s: s, __exit__=lambda s, *a: None),
    container=lambda *a, **kw: types.SimpleNamespace(
        __enter__=lambda s: s, __exit__=lambda s, *a: None),
    columns=lambda *a, **kw: (
        types.SimpleNamespace(__enter__=lambda s: s, __exit__=lambda s, *a: None),
        types.SimpleNamespace(__enter__=lambda s: s, __exit__=lambda s, *a: None),
    ),
    expander=lambda *a, **kw: types.SimpleNamespace(
        __enter__=lambda s: s, __exit__=lambda s, *a: None),
    checkbox=lambda *a, **kw: False,
    code=lambda *a, **kw: None,
    rerun=lambda: None,
    stop=lambda: None,
    set_page_config=lambda **kw: None,
    session_state={},
)
_comps   = _stub("streamlit.components")
_comps_v1= _stub("streamlit.components.v1", html=lambda *a, **kw: None)
st.components = _comps

# LangChain stubs
for _n in [
    "langchain_groq", "langchain_community",
    "langchain_community.document_loaders",
    "langchain_community.vectorstores",
    "langchain_community.tools",
    "langchain_community.tools.tavily_search",
    "langchain_text_splitters",
    "langchain_huggingface",
    "langchain_core", "langchain_core.prompts",
    "langchain", "langchain.chains",
    "langchain.chains.combine_documents",
]:
    _stub(_n)

sys.modules["langchain_groq"].ChatGroq = MagicMock
sys.modules["langchain_community.document_loaders"].PyPDFLoader = MagicMock
sys.modules["langchain_community.document_loaders"].UnstructuredPowerPointLoader = MagicMock
sys.modules["langchain_community.vectorstores"].FAISS = MagicMock
sys.modules["langchain_community.tools.tavily_search"].TavilySearchResults = MagicMock
sys.modules["langchain_text_splitters"].RecursiveCharacterTextSplitter = MagicMock
sys.modules["langchain_huggingface"].HuggingFaceEmbeddings = MagicMock
sys.modules["langchain_core.prompts"].ChatPromptTemplate = MagicMock
sys.modules["langchain.chains"].create_retrieval_chain = MagicMock()
sys.modules["langchain.chains.combine_documents"].create_stuff_documents_chain = MagicMock()

# python-dotenv
_stub("dotenv", load_dotenv=lambda: None)

# ---------------------------------------------------------------------------
# Import each module and report
# ---------------------------------------------------------------------------

MODULES = [
    # core
    "core.utils",
    "core.ingest",
    "core.rag",
    # services
    "services.web_search",
    # features
    "features.flashcards",
    "features.quiz",
    "features.mindmap",
    # ui
    "ui.styles",
    "ui.sidebar",
    "ui.chat_panel",
    "ui.studio_panel",
    # config
    "config",
    # legacy shims (must still be importable)
    "engine",
    "search",
    "toolkit",
]

failures = []
for mod_name in MODULES:
    try:
        __import__(mod_name)
        print(f"  OK  {mod_name}")
    except Exception as e:
        print(f"  FAIL {mod_name}: {e}")
        failures.append((mod_name, e))

print()
if failures:
    print(f"FAILED: {len(failures)} module(s) could not be imported")
    sys.exit(1)
else:
    print(f"All {len(MODULES)} modules imported successfully")
    sys.exit(0)
