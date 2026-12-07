"""core/rag.py — LLM initialisation, document summary and RAG chain.

Responsibilities
----------------
- Build the Groq/LLaMA LLM client.
- Generate a welcoming document summary from retrieved chunks.
- Build and cache a LangChain retrieval chain (RAG pipeline).

The chain is cached in ``st.session_state`` so it is built once per session
rather than on every Streamlit rerun.  Two separate chains are maintained:
one for normal mode and one for PrepHelp mode, keyed by a string constant.

No document loading or embedding logic lives here — that belongs in
``core/ingest.py``.  No Streamlit UI widgets are rendered here.

Model configuration
-------------------
The Groq model is read from the ``GROQ_MODEL`` environment variable at
import time.  If the variable is not set, the default is
``openai/gpt-oss-120b`` — Groq's current production model (the previous
default, ``llama-3.3-70b-versatile``, was retired from GroqCloud on
August 16 2026).

To override in ``.env``::

    GROQ_MODEL=openai/gpt-oss-20b
"""

import os

import streamlit as st
from langchain_groq import ChatGroq
from langchain_community.vectorstores import FAISS
from langchain_core.prompts import ChatPromptTemplate
from langchain.chains import create_retrieval_chain
from langchain.chains.combine_documents import create_stuff_documents_chain

from core.utils import validate_api_key

# ---------------------------------------------------------------------------
# Model configuration — single source of truth
# ---------------------------------------------------------------------------

# Default: Groq's current production model (openai/gpt-oss-120b).
# Override by setting GROQ_MODEL in your .env file.
_DEFAULT_LLM_MODEL = "openai/gpt-oss-120b"
_LLM_MODEL: str = os.getenv("GROQ_MODEL", _DEFAULT_LLM_MODEL).strip() or _DEFAULT_LLM_MODEL

# Number of chunks retrieved per query
_RETRIEVAL_K        = 4
_SUMMARY_RETRIEVAL_K = 6

# session_state keys for cached chains
_CHAIN_KEY_BASE = "_rag_chain_base"
_CHAIN_KEY_HELP = "_rag_chain_help"

# ---------------------------------------------------------------------------
# Prompt templates
# ---------------------------------------------------------------------------

_BASE_PERSONA = (
    "You are 'Macha' — a brilliant, caring senior student helping juniors ace their exams. "
    "You speak simply, clearly, and always get to the point. "
    "You have access to TWO sources of information:\n"
    "  1. The student's uploaded NOTES (in {context})\n"
    "  2. Any WEB SEARCH results the student has enabled (passed in the human message)\n\n"
    "RULES:\n"
    "- If the answer is clearly in the NOTES, use that primarily.\n"
    "- If the human message contains '--- WEB SEARCH CONTEXT ---', "
    "use that web info to supplement your answer.\n"
    "- If neither has the answer, say: "
    "'Macha couldn\\'t find this in your notes or the web — try rephrasing!'\n"
    "- ALWAYS use bullet points, bold key terms, and keep answers structured.\n"
    "- NEVER give generic life advice. Always answer technically based on notes.\n"
    "- Be concise. No unnecessary filler. Get to what the student needs.\n"
)

_PREPHELP_ADDON = (
    "\n\n🆘 MACCHA HELP MODE IS ON — Use this EXACT format for EVERY answer:\n"
    "**1. First Understand (Buddy Logic)** — Explain in simple words what this topic means.\n"
    "**2. Definition** — One clear exam definition.\n"
    "**3. Concept Explanation** — 2-3 bullet points. Simple words only.\n"
    "**4. Formula** (if applicable) — Write clearly.\n"
    "**5. Example** — One simple example.\n"
    "**6. Exam Conclusion** — One line to memorize.\n\n"
    "⚡ BUDDY STYLE RULES:\n"
    "- First help student understand\n"
    "- Then move to exam answer\n"
    "- Keep friendly tone like a senior helping junior\n"
    "- No generic advice\n"
    "- Use only notes context\n"
)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def get_doc_summary(vectorstore: FAISS, api_key: str) -> str:
    """Generate a short, friendly welcome summary of the uploaded notes.

    Retrieves a sample of document chunks and asks the LLM to describe the
    topic and key themes in 3-5 sentences.

    Parameters
    ----------
    vectorstore:
        Populated FAISS index from ``core.ingest.process_documents``.
    api_key:
        Groq API key (read from the environment by the caller).

    Returns
    -------
    str
        A friendly welcome message, or a fallback string if the LLM call fails.
    """
    api_key = validate_api_key(api_key, "GROQ_API_KEY")
    llm = ChatGroq(model=_LLM_MODEL, api_key=api_key)
    retriever = vectorstore.as_retriever(search_kwargs={"k": _SUMMARY_RETRIEVAL_K})
    docs = retriever.invoke("main topics overview summary introduction")
    context = "\n\n".join(d.page_content for d in docs)

    prompt = (
        "You are Macha, a friendly senior student helping juniors study.\n"
        "A student just uploaded their notes. Based on the content below, "
        "write a SHORT, warm welcome message (3-5 sentences max).\n\n"
        "Tell them:\n"
        "1. What subject/topic the notes seem to be about\n"
        "2. 3-4 key topics you spotted that they can ask about\n"
        "3. Encourage them to ask anything!\n\n"
        "Keep it friendly, concise, and use simple language. NO long paragraphs.\n\n"
        f"NOTES CONTENT:\n{context}\n\n"
        "Write the welcome message:"
    )

    try:
        response = llm.invoke(prompt)
        return response.content
    except Exception as e:
        return (
            "👋 Hey! I've read through your notes. "
            "Ask me anything and I'll help you prepare! "
            f"_(Note: auto-summary failed — {e})_"
        )


def get_rag_chain(vectorstore: FAISS, api_key: str, help_me_mode: bool = False):
    """Return a LangChain retrieval chain, reusing the cached instance.

    The chain is stored in ``st.session_state`` keyed by mode so toggling
    PrepHelp rebuilds once but subsequent reruns within the same session reuse
    the existing object without reconstructing the LLM client or prompt.

    Parameters
    ----------
    vectorstore:
        Populated FAISS index.
    api_key:
        Groq API key.
    help_me_mode:
        When ``True``, appends the PrepHelp structured-answer instructions to
        the system prompt.

    Returns
    -------
    A LangChain ``RetrievalChain`` ready for ``.invoke({"input": ...})``.
    """
    cache_key = _CHAIN_KEY_HELP if help_me_mode else _CHAIN_KEY_BASE
    if cache_key in st.session_state:
        return st.session_state[cache_key]

    api_key = validate_api_key(api_key, "GROQ_API_KEY")
    llm = ChatGroq(model=_LLM_MODEL, api_key=api_key)

    system_content = _BASE_PERSONA + (_PREPHELP_ADDON if help_me_mode else "")

    prompt = ChatPromptTemplate.from_messages([
        ("system", system_content),
        ("human", "{input}"),
    ])

    combine_docs_chain = create_stuff_documents_chain(llm, prompt)
    retriever = vectorstore.as_retriever(search_kwargs={"k": _RETRIEVAL_K})
    chain = create_retrieval_chain(retriever, combine_docs_chain)

    st.session_state[cache_key] = chain
    return chain
