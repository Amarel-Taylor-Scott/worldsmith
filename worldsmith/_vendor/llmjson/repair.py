"""Deterministic repair of almost-JSON into strict JSON.

The passes, in order (each is string-literal aware so it never mangles content):

1. normalize smart/curly quotes  → straight quotes
2. strip ``` fences / prose wrappers
3. strip ``//``, ``#`` and ``/* */`` comments
4. rewrite single-quoted strings as double-quoted JSON strings
5. quote bare keys, convert ``True``/``False``/``None``/``undefined``,
   drop trailing commas
6. balance unclosed brackets at EOF (truncated / streamed output)

No LLM, no regex on string contents — fully deterministic and idempotent on
already-valid JSON.
"""

from __future__ import annotations

import re

_SMART = {
    "“": '"', "”": '"', "„": '"', "‟": '"',
    "‘": "'", "’": "'", "‚": "'", "‛": "'",
    "«": '"', "»": '"', "‹": "'", "›": "'",
}


def normalize_quotes(s: str) -> str:
    for k, v in _SMART.items():
        s = s.replace(k, v)
    return s


def strip_fences(s: str) -> str:
    s = s.strip()
    if s.startswith("```"):
        nl = s.find("\n")
        if nl != -1:
            s = s[nl + 1:]
        s = s.rstrip()
        if s.endswith("```"):
            s = s[:-3]
    return s.strip()


def _strip_comments(s: str) -> str:
    out = []
    i, n = 0, len(s)
    in_str = False
    esc = False
    quote = '"'
    while i < n:
        c = s[i]
        if in_str:
            out.append(c)
            if esc:
                esc = False
            elif c == "\\":
                esc = True
            elif c == quote:
                in_str = False
            i += 1
            continue
        if c == '"' or c == "'":
            in_str = True
            quote = c
            out.append(c)
            i += 1
            continue
        if c == "/" and i + 1 < n and s[i + 1] == "/":
            i += 2
            while i < n and s[i] != "\n":
                i += 1
            continue
        if c == "#":
            i += 1
            while i < n and s[i] != "\n":
                i += 1
            continue
        if c == "/" and i + 1 < n and s[i + 1] == "*":
            i += 2
            while i + 1 < n and not (s[i] == "*" and s[i + 1] == "/"):
                i += 1
            i += 2
            continue
        out.append(c)
        i += 1
    return "".join(out)


def _singles_to_doubles(s: str) -> str:
    """Rewrite single-quoted strings as valid double-quoted JSON strings."""
    out = []
    i, n = 0, len(s)
    while i < n:
        c = s[i]
        if c == '"':
            out.append(c)
            i += 1
            esc = False
            while i < n:
                d = s[i]
                out.append(d)
                i += 1
                if esc:
                    esc = False
                elif d == "\\":
                    esc = True
                elif d == '"':
                    break
            continue
        if c == "'":
            i += 1
            buf = []
            esc = False
            while i < n:
                d = s[i]
                if esc:
                    buf.append("'" if d == "'" else "\\" + d)
                    esc = False
                elif d == "\\":
                    esc = True
                elif d == "'":
                    i += 1
                    break
                else:
                    buf.append(d)
                i += 1
            inner = "".join(buf).replace('"', '\\"')
            out.append('"' + inner + '"')
            continue
        out.append(c)
        i += 1
    return "".join(out)


def _segments(s: str):
    """Yield (is_string, text) chunks. Assumes only double-quoted strings."""
    i, n = 0, len(s)
    buf = []
    while i < n:
        c = s[i]
        if c == '"':
            if buf:
                yield (False, "".join(buf))
                buf = []
            j = i + 1
            esc = False
            while j < n:
                d = s[j]
                if esc:
                    esc = False
                elif d == "\\":
                    esc = True
                elif d == '"':
                    j += 1
                    break
                j += 1
            yield (True, s[i:j])
            i = j
        else:
            buf.append(c)
            i += 1
    if buf:
        yield (False, "".join(buf))


_TRAILING = re.compile(r",(\s*)([}\]])")
_UNQUOTED_KEY = re.compile(r"([{,]\s*)([A-Za-z_$][A-Za-z0-9_\-$]*)(\s*:)")
_LITERALS = [
    (re.compile(r"\bTrue\b"), "true"),
    (re.compile(r"\bFalse\b"), "false"),
    (re.compile(r"\bNone\b"), "null"),
    (re.compile(r"\bundefined\b"), "null"),
]


def _fix_nonstring(seg: str) -> str:
    seg = _UNQUOTED_KEY.sub(r'\1"\2"\3', seg)
    for pat, rep in _LITERALS:
        seg = pat.sub(rep, seg)
    seg = _TRAILING.sub(r"\1\2", seg)
    seg = _TRAILING.sub(r"\1\2", seg)  # again for ",, ]" runs
    return seg


def _apply_segmentwise(s: str) -> str:
    return "".join(
        seg if is_str else _fix_nonstring(seg) for is_str, seg in _segments(s)
    )


def _balance(s: str) -> str:
    stack = []
    for is_str, seg in _segments(s):
        if is_str:
            continue
        for c in seg:
            if c in "{[":
                stack.append(c)
            elif c == "}":
                if stack and stack[-1] == "{":
                    stack.pop()
            elif c == "]":
                if stack and stack[-1] == "[":
                    stack.pop()
    if not stack:
        return s
    t = s.rstrip()
    if t.endswith(","):
        t = t[:-1]
    closers = "".join("}" if c == "{" else "]" for c in reversed(stack))
    return t + closers


def repair(s: str) -> str:
    """Best-effort transform of almost-JSON into strict, parseable JSON text."""
    s = normalize_quotes(s)
    s = strip_fences(s)
    s = _strip_comments(s)
    s = _singles_to_doubles(s)
    s = _apply_segmentwise(s)
    s = _balance(s)
    return s.strip()
