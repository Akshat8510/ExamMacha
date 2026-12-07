"""core/utils.py — reusable, dependency-free helpers.

No Streamlit, no LangChain, no external services.  Every other module that
needs these utilities imports from here, keeping the dependency graph clean.
"""

import hashlib


# ---------------------------------------------------------------------------
# API key validation
# ---------------------------------------------------------------------------

def validate_api_key(api_key: "str | None", name: str = "GROQ_API_KEY") -> str:
    """Return the stripped key or raise a clear ValueError when it is absent.

    Parameters
    ----------
    api_key:
        The raw value read from an environment variable (may be None or empty).
    name:
        The variable name, used only in the error message.
    """
    if not api_key or not api_key.strip():
        raise ValueError(
            f"{name} is not set. "
            "Add it to your .env file or set it as an environment variable."
        )
    return api_key.strip()


# ---------------------------------------------------------------------------
# Content-hash helpers for cache-key construction
# ---------------------------------------------------------------------------

def file_digest(uploaded_file) -> str:
    """Return a stable SHA-256 hex digest for a file-like object's bytes.

    Resets the read position both before and after reading so the caller
    can continue using the file object normally.

    Parameters
    ----------
    uploaded_file:
        Any object with ``seek(int)`` and ``read()`` methods — compatible with
        Streamlit's ``UploadedFile`` and plain ``io.BytesIO``.
    """
    uploaded_file.seek(0)
    digest = hashlib.sha256(uploaded_file.read()).hexdigest()
    uploaded_file.seek(0)
    return digest


def files_cache_key(uploaded_files) -> str:
    """Build a deterministic cache key from a list of uploaded files.

    The key encodes both the file name and the content hash so that:
    - re-uploading the same file with a different name misses the cache
      (correct: different logical document set)
    - re-uploading the same content under the same name hits the cache
      (correct: nothing changed)
    - uploading a file whose content has changed misses the cache
      (correct: document was modified)
    """
    return "|".join(f"{f.name}:{file_digest(f)}" for f in uploaded_files)
