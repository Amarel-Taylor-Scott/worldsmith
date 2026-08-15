"""A tiny, dependency-free shape coercion — *not* a full JSON-Schema.

Models often return the right data in the wrong type (``"5"`` for an int,
``"yes"`` for a bool, a scalar where you wanted a list). ``coerce`` nudges a
parsed object toward the shape you expect so downstream code is safe.

A *shape* is one of:
  - a type name string: ``"int"``, ``"float"``, ``"str"``, ``"bool"``, ``"list"``,
    ``"dict"``, ``"any"`` (or the python types ``int``/``str``/...)
  - a one-element list ``[elem_shape]`` — coerce each item to ``elem_shape``
  - a dict ``{key: shape}`` — coerce a mapping field-by-field

Example::

    coerce(obj, {"n": "int", "tags": ["str"], "ok": "bool"},
           defaults={"tags": []})
"""

from __future__ import annotations


class CoerceError(ValueError):
    pass


_TYPES = {
    "str": str, "string": str, "int": int, "integer": int,
    "float": float, "number": float, "bool": bool, "boolean": bool,
    "list": list, "array": list, "dict": dict, "object": dict, "any": object,
}

_TRUE = {"1", "true", "yes", "y", "on", "t"}


def _scalar(v, t):
    if t is str:
        return v if isinstance(v, str) else json_str(v)
    if t is int:
        if isinstance(v, bool):
            return int(v)
        if isinstance(v, str):
            return int(float(v.strip()))
        return int(v)
    if t is float:
        return float(v)
    if t is bool:
        if isinstance(v, str):
            return v.strip().lower() in _TRUE
        return bool(v)
    return v


def json_str(v):
    if isinstance(v, (dict, list)):
        import json
        return json.dumps(v, ensure_ascii=False)
    if v is None:
        return ""
    if isinstance(v, bool):
        return "true" if v else "false"
    return str(v)


def coerce(obj, shape, *, defaults=None, drop_extra=False):
    """Coerce ``obj`` to ``shape``. See module docstring."""
    if isinstance(shape, str):
        t = _TYPES.get(shape.lower())
        if t is None:
            raise CoerceError("unknown type %r" % shape)
        return obj if t in (list, dict, object) else _scalar(obj, t)

    if isinstance(shape, type):
        return _scalar(obj, shape) if shape in (str, int, float, bool) else obj

    if isinstance(shape, list):
        elem = shape[0] if shape else "any"
        if not isinstance(obj, list):
            obj = [] if obj is None else [obj]
        return [coerce(x, elem) for x in obj]

    if isinstance(shape, dict):
        defaults = defaults or {}
        src = obj if isinstance(obj, dict) else {}
        out = {}
        for k, sub in shape.items():
            if k in src:
                out[k] = coerce(src[k], sub)
            elif k in defaults:
                out[k] = defaults[k]
        if not drop_extra:
            for k, v in src.items():
                if k not in out:
                    out[k] = v
        return out

    return obj
