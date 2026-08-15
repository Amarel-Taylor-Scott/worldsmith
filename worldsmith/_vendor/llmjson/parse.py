"""The high-level entry points: loads / loads_all / try_loads.

Strategy (cheapest first, so valid JSON pays nothing):
  1. strict ``json.loads``
  2. extract the first balanced span (drop surrounding prose) and retry
  3. ``repair`` the span and retry
Only if all fail do we raise ``LLMJSONError``.
"""

from __future__ import annotations

import json

from . import extract
from . import repair as _repair


class LLMJSONError(ValueError):
    """Raised when no JSON object/array could be recovered from the text."""


def loads(text: str, *, repair: bool = True):
    """Parse the first JSON value found in ``text``, repairing if needed."""
    if not isinstance(text, str):
        raise LLMJSONError("expected str, got %s" % type(text).__name__)

    try:
        return json.loads(text)
    except Exception:
        pass

    candidates = []
    span = extract.first_balanced(text)
    if span is not None:
        candidates.append(span)
    stripped = text.strip()
    if stripped and stripped not in candidates:
        candidates.append(stripped)

    for c in candidates:
        try:
            return json.loads(c)
        except Exception:
            pass

    if repair:
        for c in candidates:
            try:
                return json.loads(_repair.repair(c))
            except Exception:
                pass

    raise LLMJSONError("could not recover JSON from %d chars of text" % len(text))


def try_loads(text, default=None, **kw):
    """Like :func:`loads` but return ``default`` instead of raising."""
    try:
        return loads(text, **kw)
    except Exception:
        return default


def loads_all(text: str, *, repair: bool = True):
    """Parse every top-level JSON value in ``text`` (handles NDJSON / concatenated)."""
    out = []
    for span in extract.find_json(text):
        try:
            out.append(json.loads(span))
            continue
        except Exception:
            pass
        if repair:
            try:
                out.append(json.loads(_repair.repair(span)))
            except Exception:
                pass
    return out
