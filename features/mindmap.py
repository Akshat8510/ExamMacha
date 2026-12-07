"""features/mindmap.py — Mermaid mind-map generation and rendering.

Responsibilities
----------------
- Prompt the RAG chain to produce valid Mermaid ``mindmap`` syntax.
- Extract the diagram block from raw LLM output (strips prose and fences).
- Sanitize node labels to prevent Mermaid parse errors.
- Render the diagram in a sandboxed iframe via ``streamlit.components.v1``.

No LLM initialisation or RAG chain building occurs here.
"""

import re

import streamlit.components.v1 as components


# ---------------------------------------------------------------------------
# Generation
# ---------------------------------------------------------------------------

def generate_mindmap(chain) -> str:
    """Ask the RAG chain to produce a Mermaid mindmap diagram.

    Parameters
    ----------
    chain:
        A LangChain retrieval chain (from ``core.rag.get_rag_chain``).

    Returns
    -------
    str
        Sanitized Mermaid diagram code, ready for ``render_mindmap_fullscreen``.
    """
    prompt = (
        "Generate a Mermaid.js mindmap for the key concepts in these notes.\n"
        "STRICT RULES:\n"
        "1. First line must be exactly: mindmap\n"
        "2. Second line must be: root((Topic Name)) — use actual subject name\n"
        "3. Use exactly 2-space indentation per level\n"
        "4. Add 4-5 main branches, each with 2-3 sub-items\n"
        "5. Node labels must be SHORT (1-5 words). "
        "No parentheses, brackets, quotes, colons, semicolons inside labels\n"
        "6. Output ONLY the raw mermaid code. "
        "No explanation, no backticks, no code fences.\n\n"
        "Correct example:\n"
        "mindmap\n"
        "  root((Machine Learning))\n"
        "    Supervised\n"
        "      Classification\n"
        "      Regression\n"
        "    Unsupervised\n"
        "      Clustering\n"
        "      Dimensionality Reduction\n"
        "    Evaluation\n"
        "      Accuracy\n"
        "      F1 Score\n"
    )
    res = chain.invoke({"input": prompt})
    return extract_mermaid(res["answer"])


# ---------------------------------------------------------------------------
# Parsing helpers
# ---------------------------------------------------------------------------

def extract_mermaid(raw: str) -> str:
    """Strip prose and code fences; return only the Mermaid diagram block.

    Parameters
    ----------
    raw:
        Raw string from the LLM, potentially wrapped in markdown fences or
        preceded by explanatory prose.
    """
    if not raw:
        return ""

    if "```mermaid" in raw:
        raw = raw.split("```mermaid", 1)[1].split("```", 1)[0]
    elif "```" in raw:
        raw = raw.split("```", 1)[1].split("```", 1)[0]

    lines = raw.strip().splitlines()

    start = 0
    for idx, line in enumerate(lines):
        stripped = line.strip().lower()
        if stripped == "mindmap" or stripped.startswith(("graph ", "flowchart")):
            start = idx
            break

    return "\n".join(lines[start:]).strip()


def sanitize_mermaid(code: str) -> str:
    """Remove characters that break Mermaid node label parsing.

    The ``mindmap`` keyword line and any ``root((...))`` line are preserved
    intact because they intentionally use Mermaid's bracket syntax.
    All other node label lines have quotes, brackets, braces, colons and
    semicolons stripped while preserving indentation.
    """
    safe_lines = []
    for line in code.split("\n"):
        stripped = line.lstrip()
        indent   = line[: len(line) - len(stripped)]

        if stripped.lower().startswith("mindmap") or stripped.startswith("root"):
            safe_lines.append(line)
        else:
            clean = re.sub(r'["\'\(\)\[\]\{\}:;]', "", stripped)
            safe_lines.append(indent + clean)

    return "\n".join(safe_lines)


# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------

def render_mindmap_fullscreen(code: str) -> None:
    """Render a Mermaid diagram in a full-width sandboxed iframe.

    The diagram code is sanitized then injected into a JavaScript backtick
    template literal.  Backticks, dollar signs and backslashes are escaped to
    prevent JS template-literal injection.

    Parameters
    ----------
    code:
        Raw Mermaid diagram code (output of ``generate_mindmap`` or
        ``extract_mermaid``).
    """
    safe_code = sanitize_mermaid(code)

    # Escape for JS backtick template literal — these are JS injection vectors,
    # not Python f-string issues.
    js_safe = safe_code.replace("\\", "\\\\").replace("`", "\\`").replace("$", "\\$")

    components.html(
        f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>
  * {{ margin:0; padding:0; box-sizing:border-box; }}
  body {{
    background:#0d1117;
    display:flex;
    flex-direction:column;
    align-items:center;
    padding:20px 16px;
    font-family:sans-serif;
  }}
  #wrap {{
    background:#ffffff;
    border-radius:16px;
    padding:24px 28px;
    width:100%;
    overflow:auto;
    box-shadow:0 0 50px rgba(59,130,246,0.15);
  }}
  #wrap svg {{
    width:100% !important;
    height:auto !important;
    min-height:420px;
  }}
  #err {{
    display:none;
    background:#2d0f0f;
    border:1px solid #ef4444;
    border-radius:10px;
    padding:14px 18px;
    color:#fca5a5;
    font-family:monospace;
    font-size:12px;
    width:100%;
    margin-top:12px;
    white-space:pre-wrap;
    word-break:break-all;
  }}
</style>
</head>
<body>
  <div id="wrap"><pre class="mermaid" id="diagram"></pre></div>
  <div id="err"></div>
  <script type="module">
    import mermaid from 'https://cdn.jsdelivr.net/npm/mermaid@10/dist/mermaid.esm.min.mjs';
    mermaid.initialize({{
      startOnLoad: false,
      theme: 'default',
      securityLevel: 'strict',
      mindmap: {{ useMaxWidth: true, padding: 24 }},
    }});
    const code = `{js_safe}`;
    document.getElementById('diagram').textContent = code;
    try {{
      await mermaid.run({{ nodes: [document.getElementById('diagram')] }});
    }} catch(e) {{
      const err = document.getElementById('err');
      err.style.display = 'block';
      err.textContent = 'Render error: ' + e.message;
    }}
  </script>
</body>
</html>""",
        height=700,
        scrolling=True,
    )
