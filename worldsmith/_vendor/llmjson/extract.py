"""Locate JSON spans inside arbitrary text (an LLM reply with prose / fences).

We scan for an opening bracket and walk to its match, respecting string
literals (so a `{` inside `"..."` doesn't confuse the depth count). A span that
runs to end-of-text without closing is returned as-is — `repair` balances it.
"""

from __future__ import annotations

_OPEN = {"{": "}", "[": "]"}
_CLOSE = {"}", "]"}


def _scan_balanced(text: str, start: int) -> int:
    """Return the index just past the bracket matching the opener at ``start``.

    Returns ``len(text)`` if the structure is truncated (no matching close).
    """
    depth = 0
    in_str = False
    esc = False
    quote = '"'
    i, n = start, len(text)
    while i < n:
        c = text[i]
        if in_str:
            if esc:
                esc = False
            elif c == "\\":
                esc = True
            elif c == quote:
                in_str = False
        else:
            if c == '"' or c == "'":
                in_str = True
                quote = c
            elif c in _OPEN:
                depth += 1
            elif c in _CLOSE:
                depth -= 1
                if depth == 0:
                    return i + 1
        i += 1
    return n  # truncated


def find_json(text: str):
    """Return every top-level balanced JSON-looking span (as strings)."""
    spans = []
    i, n = 0, len(text)
    while i < n:
        if text[i] in _OPEN:
            end = _scan_balanced(text, i)
            spans.append(text[i:end])
            i = end
        else:
            i += 1
    return spans


def first_balanced(text: str):
    """Return the first balanced span, or ``None`` if there is no bracket."""
    for i, c in enumerate(text):
        if c in _OPEN:
            return text[i:_scan_balanced(text, i)]
    return None


# public alias
first_json = first_balanced
