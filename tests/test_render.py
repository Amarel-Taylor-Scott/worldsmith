"""Rendered HTML: self-contained, escaped, deterministic, harness-complete."""

import hashlib
import re

from worldsmith.render import build_html, write_world
from worldsmith.spec import build_spec

SPEC = build_spec(seed=42, theme="alpine", size=48)
HTML = build_html(SPEC)


def test_zero_external_requests():
    """The output must work on an airgapped file:// open — no CDN, no fonts."""
    for pattern in ("http://", "https://", "//cdn", "fonts.googleapis",
                    "@import", "src=\"http"):
        # http(s) may appear inside JS comments only if not fetched; be strict:
        # allow nothing outside the descriptive header comment.
        body = HTML.split("-->", 1)[1]
        assert pattern not in body, f"external reference {pattern!r} in output"


def test_no_network_apis_in_engine():
    body = HTML.split("-->", 1)[1]
    for api in ("fetch(", "XMLHttpRequest", "WebSocket(", "importScripts",
                "navigator.sendBeacon"):
        assert api not in body, f"{api} has no business in a deterministic engine"


def test_spec_json_escaped_against_script_breakout():
    assert "\\u003c" in HTML or "<" not in re.search(
        r"window\.SPEC = (.*);", HTML).group(1)
    m = re.search(r"window\.SPEC = (.*);\n", HTML)
    assert m, "SPEC embed missing"
    assert "</script" not in m.group(1)


def test_same_spec_same_html_md5():
    h1 = hashlib.md5(build_html(SPEC).encode()).hexdigest()
    h2 = hashlib.md5(build_html(SPEC).encode()).hexdigest()
    assert h1 == h2
    other = build_spec(seed=43, theme="alpine", size=48)
    h3 = hashlib.md5(build_html(other).encode()).hexdigest()
    assert h1 != h3


def test_harness_contract_markers_present():
    for marker in ("__READY__", "__FATAL__", "__tick", "__seek", "__start",
                   "__DURATION__", "fixedstep", "autostart", "preserveDrawingBuffer"):
        assert marker in HTML, f"harness marker {marker} missing"


def test_engine_inlined_and_title_escaped():
    assert "worldsmith engine" in HTML
    spec = build_spec(seed=42, theme="alpine", size=48)
    spec["name"] = "<Evil> & Sons"
    html = build_html(spec)
    assert "&lt;Evil&gt; &amp; Sons" in html
    assert "<Evil>" not in html


def test_write_world_outputs_pair(tmp_path):
    out = write_world(SPEC, tmp_path, "w42")
    html_p, spec_p = out["html"], out["spec"]
    assert html_p.endswith("w42.html")
    assert spec_p.endswith("w42.spec.json")
    text = open(html_p, encoding="utf-8").read()
    assert "window.SPEC" in text
    import json
    reloaded = json.load(open(spec_p, encoding="utf-8"))
    assert reloaded["seed"] == 42


def test_boot_card_mentions_world_identity():
    assert SPEC["name"] in HTML or SPEC["name"].replace("<", "&lt;") in HTML
    assert f'seed {SPEC["seed"]}' in HTML
