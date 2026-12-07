"""Check for circular imports across all project layers.
Run with: PYTHONPATH=/home/jay/ExamMacha python3 tests/check_circular.py
"""
import sys, types
from unittest.mock import MagicMock

def mk(name, **attrs):
    mod = types.ModuleType(name)
    for k, v in attrs.items():
        setattr(mod, k, v)
    sys.modules[name] = mod
    return mod

# Streamlit
st = mk("streamlit",
    cache_resource=lambda **kw: (lambda f: f),
    warning=lambda *a, **kw: None, info=lambda *a, **kw: None,
    error=lambda *a, **kw: None, markdown=lambda *a, **kw: None,
    button=lambda *a, **kw: False, radio=lambda *a, **kw: None,
    toggle=lambda *a, **kw: False, file_uploader=lambda *a, **kw: None,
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
    checkbox=lambda *a, **kw: False, code=lambda *a, **kw: None,
    rerun=lambda: None, stop=lambda: None,
    set_page_config=lambda **kw: None, session_state={},
)
c = mk("streamlit.components")
v = mk("streamlit.components.v1", html=lambda *a, **kw: None)
c.v1 = v
st.components = c

for n in [
    "langchain_groq", "langchain_community",
    "langchain_community.document_loaders",
    "langchain_community.vectorstores",
    "langchain_community.tools",
    "langchain_community.tools.tavily_search",
    "langchain_text_splitters", "langchain_huggingface",
    "langchain_core", "langchain_core.prompts",
    "langchain", "langchain.chains",
    "langchain.chains.combine_documents",
]:
    mk(n)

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
mk("dotenv", load_dotenv=lambda: None)

# Import every layer — a circular import raises ImportError
layers = [
    "core.utils",
    "core.ingest",
    "core.rag",
    "services.web_search",
    "features.flashcards",
    "features.quiz",
    "features.mindmap",
    "ui.styles",
    "ui.sidebar",
    "ui.chat_panel",
    "ui.studio_panel",
    "config",
]

failures = []
for layer in layers:
    try:
        __import__(layer)
        print(f"  OK  {layer}")
    except Exception as e:
        print(f"  FAIL {layer}: {e}")
        failures.append((layer, e))

print()
if failures:
    print(f"CIRCULAR / IMPORT ERRORS: {len(failures)}")
    sys.exit(1)
else:
    print(f"All {len(layers)} layers import without circular dependency")
    sys.exit(0)
