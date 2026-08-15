"""worldsmith CLI.

  worldsmith themes                                    list world engines
  worldsmith generate --seed 7 --theme alpine          seed → spec + HTML flythrough
  worldsmith generate --brief brief.json               apply a saved AI brief
  worldsmith demo                                      one world per theme
  worldsmith render out/world.spec.json                spec → HTML (no regeneration)
  worldsmith brief --prompt "a foggy island monastery" AI world brief → world
  worldsmith record out/world.html                     flythrough → video (playwright)
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

from . import __version__
from .render import build_html, write_world
from .spec import build_spec, load_spec, new_seed, save_spec, spec_summary
from .themes import THEMES

PLAYWRIGHT_VENV = Path("/home/username/code_projects/repos/image_gen_v1/.venv/bin/python")


def _parse_seed(s):
    if s is None or s == "auto":
        return None
    return int(s, 0) & 0xFFFFFFFF


def _theme_arg(s):
    if s in (None, "auto"):
        return None
    if s not in THEMES:
        sys.exit(f"unknown theme {s!r} — have: {', '.join(THEMES)}")
    return s


def _generate(seed, theme, size, duration, out, name, brief=None, quiet=False):
    seed = new_seed() if seed is None else seed
    try:
        spec = build_spec(seed=seed, theme=theme, size=size, duration=duration,
                          brief=brief)
    except ValueError as e:
        sys.exit(f"✗ {e}")
    name = name or f"{spec['theme']}-{seed}"
    paths = write_world(spec, out, name)
    if not quiet:
        print(f"✓ {paths['html']}")
        print(f"  {spec_summary(spec)}")
    return paths, spec


def cmd_generate(args):
    brief = None
    if args.brief:
        try:
            brief = json.loads(Path(args.brief).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as e:
            sys.exit(f"✗ could not read brief {args.brief}: {e}")
    paths, _spec = _generate(_parse_seed(args.seed), _theme_arg(args.theme),
                             args.size, args.duration, args.out, args.name,
                             brief=brief)
    print("  view:   open in a browser (tap to fly)")
    print(f"  record: worldsmith record {paths['html']}")


def cmd_demo(args):
    base = _parse_seed(args.seed)
    base = new_seed() if base is None else base
    for i, theme in enumerate(THEMES):
        _generate((base + i * 7919) & 0xFFFFFFFF, theme, args.size,
                  args.duration, args.out, None)


def cmd_render(args):
    try:
        spec = load_spec(args.spec)
    except (OSError, ValueError, json.JSONDecodeError) as e:
        sys.exit(f"✗ {e}")
    out = Path(args.out) if args.out else Path(args.spec).parent
    name = args.name or Path(args.spec).name.replace(".spec.json", "") \
        .replace(".json", "")
    out.mkdir(parents=True, exist_ok=True)
    html = out / f"{name}.html"
    html.write_text(build_html(spec), encoding="utf-8")
    print(f"✓ {html}")


def cmd_brief(args):
    from .brief import BriefError, world_brief
    try:
        brief = world_brief(args.prompt, model=args.model, no_ai=args.no_ai,
                            fixture=args.fixture)
    except BriefError as e:
        sys.exit(f"✗ {e}")
    print(f"  brief from {brief.get('_provenance', {}).get('source', '?')}: "
          f"{brief.get('name')!r}"
          + (f" · theme {brief['theme']}" if "theme" in brief else ""))
    if args.brief_only:
        out = Path(args.out)
        out.mkdir(parents=True, exist_ok=True)
        path = out / f"{(brief.get('name') or 'brief').lower().replace(' ', '-')[:32]}.brief.json"
        path.write_text(json.dumps(brief, indent=2), encoding="utf-8")
        print(f"✓ {path}")
        print(f"  apply: worldsmith generate --brief {path}")
        return
    paths, spec = _generate(_parse_seed(args.seed), _theme_arg(args.theme),
                            args.size, args.duration, args.out, args.name,
                            brief=brief)
    print("  the brief is saved inside the spec — regeneration is offline + exact")
    print(f"  record: worldsmith record {paths['html']}")


def cmd_themes(_args):
    for name, th in THEMES.items():
        tp = th["terrain"]
        print(f"{name:14s} {th['label']:16s} — {th['tagline']}")
        print(f"{'':14s} water={tp['water_level']} trees×{tp['tree_density']} "
              f"relief×{tp['height_scale']} ({th['tree_kind']})")


def cmd_info(args):
    try:
        spec = load_spec(args.spec)
    except (OSError, ValueError, json.JSONDecodeError) as e:
        sys.exit(f"✗ {e}")
    print(spec_summary(spec))
    if "brief" in spec:
        prov = spec["brief"].get("_provenance", {})
        print(f"  brief: {prov.get('source', '?')} — prompt {prov.get('prompt', '?')!r}")


def _record(argv):
    try:
        import playwright  # noqa: F401
        from . import record
        record.main(argv)
        return
    except ImportError:
        pass
    if PLAYWRIGHT_VENV.exists():
        script = Path(__file__).parent / "record.py"
        r = subprocess.run([str(PLAYWRIGHT_VENV), str(script), *argv])
        if r.returncode != 0:
            sys.exit(r.returncode)
        return
    sys.exit("✗ playwright not available — install it, or run under a venv that has it")


def cmd_record(args):
    _record(args.rest)


def _add_world_args(p, out_default="out"):
    p.add_argument("--seed", default="auto", help="'auto' or an integer (hex ok)")
    p.add_argument("--theme", default="auto", help=f"auto | {' | '.join(THEMES)}")
    p.add_argument("--size", type=int, default=96, help="world grid size (48..128)")
    p.add_argument("--duration", type=float, default=30.0, help="flythrough seconds (20..60)")
    p.add_argument("--out", default=out_default)
    p.add_argument("--name", help="output base name (default theme-seed)")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="worldsmith", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", action="version", version=f"worldsmith {__version__}")
    sub = ap.add_subparsers(dest="cmd", required=True)

    g = sub.add_parser("generate", help="seed/theme (+ optional saved brief) → spec + HTML")
    _add_world_args(g)
    g.add_argument("--brief", help="saved brief JSON to apply (from `worldsmith brief`)")
    g.set_defaults(fn=cmd_generate)

    d = sub.add_parser("demo", help="one world per theme")
    _add_world_args(d, out_default="out/demo")
    d.set_defaults(fn=cmd_demo)

    r = sub.add_parser("render", help="existing spec JSON → HTML (no regeneration)")
    r.add_argument("spec")
    r.add_argument("--out")
    r.add_argument("--name")
    r.set_defaults(fn=cmd_render)

    b = sub.add_parser("brief", help="AI world brief (local Ollama, cloud fallback) → world")
    b.add_argument("--prompt", required=True, help='e.g. "a foggy island monastery"')
    b.add_argument("--model", default="glm-5.2:cloud")
    b.add_argument("--no-ai", action="store_true", help="use the canned fixture brief (offline)")
    b.add_argument("--fixture", help="fixture brief path (with --no-ai)")
    b.add_argument("--brief-only", action="store_true", help="save the brief JSON, don't generate")
    _add_world_args(b)
    b.set_defaults(fn=cmd_brief)

    sub.add_parser("themes", help="list world engines").set_defaults(fn=cmd_themes)

    i = sub.add_parser("info", help="summarize a spec file")
    i.add_argument("spec")
    i.set_defaults(fn=cmd_info)

    rec = sub.add_parser("record", help="flythrough HTML → video (see record.py --help)")
    rec.add_argument("rest", nargs=argparse.REMAINDER)
    rec.set_defaults(fn=cmd_record)

    args = ap.parse_args(argv)
    args.fn(args)


if __name__ == "__main__":
    main()
