"""llmjson — extract, repair, and validate JSON from messy LLM output.

Stdlib only. The model returns JSON wrapped in ```fences```, with trailing
commas, single quotes, `True`/`None`, comments, or truncated mid-stream —
`llmjson.loads()` gets you the object anyway.
"""

from .parse import loads, loads_all, try_loads, LLMJSONError
from .repair import repair
from .extract import find_json, first_json
from .coerce import coerce, CoerceError

__all__ = [
    "loads", "loads_all", "try_loads", "repair",
    "find_json", "first_json", "coerce",
    "LLMJSONError", "CoerceError",
]
__version__ = "0.1.0"
