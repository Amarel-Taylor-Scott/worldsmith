"""The optional AI layer: prompt → "world brief" → clamped spec inputs.

`worldsmith brief --prompt "a foggy island monastery"` asks a local Ollama
model (fallback: Ollama Cloud) for a STRICT-JSON brief — name, mood, theme,
terrain nudges, landmark choice, captions. Everything that comes back is
parsed tolerantly (vendored llmjson) and then CLAMPED into the documented
ranges before it touches the generator, so a hallucinated `height_scale: 900`
can never produce a broken world.

The clamped brief is SAVED INTO the spec. From that moment the AI is out of
the loop: regenerating from the spec (or re-running generate with the saved
brief) is fully deterministic and offline.

Tests never touch the network: `--no-ai` (and the test suite) use the canned
fixture in examples/fixture_brief.json.
"""

from __future__ import annotations

import json
import subprocess
import urllib.request
from pathlib import Path

from ._vendor import llmjson
from .spec import BRIEF_CLAMPS, LANDMARK_CHOICES
from .themes import THEMES

LOCAL_URL = "http://localhost:11434/api/chat"
CLOUD_URL = "https://ollama.com/v1/chat/completions"
DEFAULT_MODEL = "glm-5.2:cloud"
CREDCTL = Path("/home/username/code_projects/credential-broker/credctl")
FIXTURE = Path(__file__).resolve().parent.parent / "examples" / "fixture_brief.json"

SYSTEM_PROMPT = """You design tiny voxel worlds. Reply with ONE JSON object, nothing else.

Schema (all fields optional except name):
{
  "name": "short world name, <= 40 chars",
  "mood": "one-line mood, <= 80 chars",
  "theme": "alpine" | "desert_dusk" | "archipelago" | "ashen",
  "terrain": {
    "height_scale": 0.5..1.5,   // relief multiplier
    "roughness":    0.5..1.5,   // detail multiplier
    "water_bias":   -3..3,      // integer, raises/lowers the waterline
    "tree_density": 0.0..1.5,
    "rock_density": 0.0..1.5
  },
  "landmark": "tower" | "hall" | "both" | "none",
  "captions": ["3 to 5 short overlay lines, <= 60 chars each"]
}

Pick the theme that best fits the request. Keep captions evocative and short.
"""


class BriefError(RuntimeError):
    pass


# ---------------------------------------------------------------- clamping

def _num(v, lo, hi, default):
    try:
        f = float(v)
    except (TypeError, ValueError):
        return default
    return max(lo, min(hi, f))


def clamp_brief(data: dict) -> dict:
    """Whatever the model said → a brief every field of which is in range."""
    if not isinstance(data, dict):
        raise BriefError(f"brief must be a JSON object, got {type(data).__name__}")
    out: dict = {}
    name = str(data.get("name") or "").strip()
    out["name"] = name[:40] if name else "Unnamed Reach"
    mood = str(data.get("mood") or "").strip()
    if mood:
        out["mood"] = mood[:80]

    theme = data.get("theme")
    if isinstance(theme, str):
        t = theme.strip().lower().replace("-", "_").replace(" ", "_")
        if t in THEMES:
            out["theme"] = t

    terrain_in = data.get("terrain") or {}
    terrain: dict = {}
    if isinstance(terrain_in, dict):
        for key in ("height_scale", "roughness", "tree_density", "rock_density"):
            if key in terrain_in:
                lo, hi = BRIEF_CLAMPS[key]
                terrain[key] = round(_num(terrain_in[key], lo, hi, (lo + hi) / 2), 3)
        if "water_bias" in terrain_in:
            lo, hi = BRIEF_CLAMPS["water_bias"]
            terrain["water_bias"] = int(_num(terrain_in["water_bias"], lo, hi, 0))
    if terrain:
        out["terrain"] = terrain

    lm = data.get("landmark")
    if isinstance(lm, str) and lm.strip().lower() in LANDMARK_CHOICES:
        out["landmark"] = lm.strip().lower()

    caps_in = data.get("captions")
    if isinstance(caps_in, list):
        caps = [str(c).strip()[:60] for c in caps_in if str(c).strip()]
        if caps:
            out["captions"] = caps[:5]

    return out


# ---------------------------------------------------------------- transport

def _post_json(url: str, payload: dict, headers: dict, timeout: float) -> dict:
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", **headers}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _cloud_key() -> str:
    r = subprocess.run([str(CREDCTL), "get", "OLLAMA_API_KEY"],
                       capture_output=True, text=True, timeout=20)
    if r.returncode != 0 or not r.stdout.strip():
        raise BriefError("could not fetch OLLAMA_API_KEY from the credential broker")
    return r.stdout.strip()


def fetch_brief_text(prompt: str, model: str = DEFAULT_MODEL,
                     timeout: float = 120.0) -> tuple[str, str]:
    """Ask the model. Returns (raw_text, transport) — local first, cloud fallback."""
    messages = [{"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f"World request: {prompt}"}]
    try:
        data = _post_json(LOCAL_URL, {
            "model": model, "messages": messages,
            "stream": False, "format": "json",
            "options": {"temperature": 0.7},
        }, {}, timeout)
        text = (data.get("message") or {}).get("content", "")
        if text.strip():
            return text, f"local ollama ({model})"
        raise BriefError("local ollama returned an empty message")
    except Exception as local_err:
        try:
            key = _cloud_key()
            data = _post_json(CLOUD_URL, {
                "model": model, "messages": messages,
                "stream": False,
            }, {"Authorization": f"Bearer {key}"}, timeout)
            text = data["choices"][0]["message"]["content"]
            if not str(text).strip():
                raise BriefError("cloud returned an empty message")
            return text, f"ollama cloud ({model})"
        except Exception as cloud_err:
            raise BriefError(
                f"brief failed — local: {local_err} · cloud: {cloud_err}") from cloud_err


# ---------------------------------------------------------------- entry

def load_fixture(path: str | Path | None = None) -> dict:
    return json.loads(Path(path or FIXTURE).read_text(encoding="utf-8"))


def world_brief(prompt: str, model: str = DEFAULT_MODEL, no_ai: bool = False,
                fixture: str | Path | None = None) -> dict:
    """Full flow: model (or fixture) → tolerant parse → clamp → provenance."""
    if no_ai:
        raw = load_fixture(fixture)
        brief = clamp_brief(raw)
        brief["_provenance"] = {"prompt": prompt, "source": "fixture (--no-ai)"}
        return brief
    text, transport = fetch_brief_text(prompt, model=model)
    try:
        data = llmjson.loads(text)
    except Exception as e:
        raise BriefError(f"model reply was not parseable JSON ({e}): {text[:400]}")
    brief = clamp_brief(data)
    brief["_provenance"] = {"prompt": prompt, "source": transport}
    return brief
