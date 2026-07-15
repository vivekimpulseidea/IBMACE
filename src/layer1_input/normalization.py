from __future__ import annotations

import re
import unicodedata

MAX_INPUT_LENGTH = 10_000


class InputValidationError(ValueError):
    pass


def normalize_input(raw_input: str) -> tuple[str, list[str]]:
    if raw_input is None or not str(raw_input).strip():
        raise InputValidationError("Integration requirement is empty.")

    warnings: list[str] = []
    text = unicodedata.normalize("NFKC", str(raw_input))
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = "".join(ch for ch in text if ch >= " " or ch in "\n\t")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = text.strip()

    if not text:
        raise InputValidationError("Integration requirement is empty after normalization.")

    if len(text) > MAX_INPUT_LENGTH:
        warnings.append(
            f"Input truncated from {len(text)} to {MAX_INPUT_LENGTH} characters."
        )
        text = text[:MAX_INPUT_LENGTH]

    return text, warnings
