"""toolkit.py — backward-compatibility shim.

All logic has moved to the features/ package:
  - features/flashcards.py : generate_flashcards, display_flashcards
  - features/quiz.py       : generate_quiz, _parse_quiz, display_quiz
  - features/mindmap.py    : generate_mindmap, _extract_mermaid,
                             _sanitize_mermaid, render_mindmap_fullscreen

Existing code that does ``import toolkit`` or ``from toolkit import ...``
continues to work without modification.
New code should import from the features/ package directly.
"""

from features.flashcards import generate_flashcards, display_flashcards
from features.quiz import generate_quiz, parse_quiz as _parse_quiz, display_quiz
from features.mindmap import (
    generate_mindmap,
    extract_mermaid as _extract_mermaid,
    sanitize_mermaid as _sanitize_mermaid,
    render_mindmap_fullscreen,
)

__all__ = [
    "generate_flashcards",
    "display_flashcards",
    "generate_quiz",
    "_parse_quiz",
    "display_quiz",
    "generate_mindmap",
    "_extract_mermaid",
    "_sanitize_mermaid",
    "render_mindmap_fullscreen",
]
