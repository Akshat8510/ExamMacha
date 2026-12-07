"""Check for unused imports in all new project modules.
Run with: PYTHONPATH=/home/jay/ExamMacha python3 tests/check_unused_imports.py
"""
import ast

FILES = [
    "app.py", "config.py",
    "core/utils.py", "core/ingest.py", "core/rag.py",
    "services/web_search.py",
    "features/flashcards.py", "features/quiz.py", "features/mindmap.py",
    "ui/styles.py", "ui/sidebar.py", "ui/chat_panel.py", "ui/studio_panel.py",
]

# Names that appear only in string annotations or docstrings are excluded
# by the AST walker — that's acceptable for our purposes.

def unused_imports(filepath):
    src = open(filepath).read()
    tree = ast.parse(src, filename=filepath)

    imported = {}  # name -> lineno
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                name = alias.asname or alias.name.split(".")[0]
                imported[name] = node.lineno
        elif isinstance(node, ast.ImportFrom):
            for alias in node.names:
                if alias.name == "*":
                    continue
                name = alias.asname or alias.name
                imported[name] = node.lineno

    used = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name):
            used.add(node.id)
        elif isinstance(node, ast.Attribute):
            if isinstance(node.value, ast.Name):
                used.add(node.value.id)

    return {k: v for k, v in imported.items() if k not in used}


found = False
for f in FILES:
    unused = unused_imports(f)
    if unused:
        for name, lineno in unused.items():
            print(f"  UNUSED  {f}:{lineno}  '{name}'")
        found = True

if not found:
    print("No unused imports detected in new modules.")
