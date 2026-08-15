"""Spec → one self-contained HTML file.

The engine is inlined and the spec is embedded as JSON with every `<` escaped
to \\u003c (blocks </script> breakout). The output makes ZERO external
requests — captions render with system font stacks, so the file works on an
airgapped file:// open (tests/test_render.py enforces this).
"""

from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).parent


def build_html(spec: dict) -> str:
    template = (HERE / "template.html").read_text(encoding="utf-8")
    engine = (HERE / "engine.js").read_text(encoding="utf-8")
    p = spec["palette"]
    # "<" only occurs inside JSON strings — escaping it neutralizes </script> and <script alike.
    spec_json = json.dumps(spec, separators=(",", ":")).replace("<", "\\u003c")

    def esc(s: str) -> str:
        return (str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))

    counts = spec["features"]["counts"]
    subs = {
        "@@TITLE@@": esc(spec["name"]),
        "@@VERSION@@": str(spec.get("worldsmith", "?")),
        "@@SEED@@": str(spec["seed"]),
        "@@THEME@@": spec["theme"],
        "@@C_BG@@": p["sky_top"],
        "@@C_INK@@": p["caption"]["ink"],
        "@@C_ACCENT@@": p["caption"]["kicker"],
        "@@BOOT_TITLE@@": esc(spec["name"]),
        "@@BOOT_SUB@@": esc(f'{spec["theme"]} · seed {spec["seed"]} · '
                            f'{spec["size"]}×{spec["size"]} · {counts["trees"]} trees '
                            f'· {spec["duration"]:.0f}s'),
        "@@SPEC_JSON@@": spec_json,
        "@@ENGINE_JS@@": engine,
    }
    html = template
    for k, v in subs.items():
        html = html.replace(k, v)
    return html


def write_world(spec: dict, out_dir: str | Path, name: str) -> dict:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    html_path = out / f"{name}.html"
    spec_path = out / f"{name}.spec.json"
    html_path.write_text(build_html(spec), encoding="utf-8")
    spec_path.write_text(json.dumps(spec, indent=1), encoding="utf-8")
    return {"html": str(html_path), "spec": str(spec_path)}
