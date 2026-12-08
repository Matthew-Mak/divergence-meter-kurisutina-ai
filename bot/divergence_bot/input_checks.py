"""Checks that run before the model sees a message."""
from __future__ import annotations

import unicodedata
from enum import Enum


class InputProblem(Enum):
    EMPTY = "empty"
    NO_LETTERS = "no_letters"      # only punctuation, emoji, spaces
    TOO_LONG = "too_long"


def check_text(text: str | None, max_chars: int) -> InputProblem | None:
    """Return the problem with the text, or None if it can go to the model."""
    if text is None or not text.strip():
        return InputProblem.EMPTY
    if len(text) > max_chars:
        return InputProblem.TOO_LONG
    if not any(unicodedata.category(ch)[0] in ("L", "N") for ch in text):
        return InputProblem.NO_LETTERS
    return None
