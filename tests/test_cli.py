"""CLI smoke: every command works end-to-end (offline)."""

import json
from pathlib import Path

import pytest

from worldsmith.cli import main


def test_generate_writes_pair(tmp_path, capsys):
    main(["generate", "--seed", "42", "--theme", "alpine", "--size", "48",
          "--out", str(tmp_path)])
    out = capsys.readouterr().out
    assert "alpine-42.html" in out
    assert (tmp_path / "alpine-42.html").exists()
    assert (tmp_path / "alpine-42.spec.json").exists()


def test_generate_deterministic_files(tmp_path):
    main(["generate", "--seed", "7", "--theme", "ashen", "--size", "48",
          "--out", str(tmp_path / "a")])
    main(["generate", "--seed", "7", "--theme", "ashen", "--size", "48",
          "--out", str(tmp_path / "b")])
    a = (tmp_path / "a" / "ashen-7.html").read_bytes()
    b = (tmp_path / "b" / "ashen-7.html").read_bytes()
    assert a == b


def test_render_from_spec(tmp_path, capsys):
    main(["generate", "--seed", "5", "--theme", "archipelago", "--size", "48",
          "--out", str(tmp_path)])
    spec_path = tmp_path / "archipelago-5.spec.json"
    main(["render", str(spec_path), "--out", str(tmp_path / "re"), "--name", "again"])
    regen = (tmp_path / "re" / "again.html").read_text(encoding="utf-8")
    original = (tmp_path / "archipelago-5.html").read_text(encoding="utf-8")
    assert regen == original


def test_themes_lists_all(capsys):
    main(["themes"])
    out = capsys.readouterr().out
    for name in ("alpine", "desert_dusk", "archipelago", "ashen"):
        assert name in out


def test_brief_no_ai_generates_world(tmp_path, capsys):
    main(["brief", "--prompt", "a foggy island monastery", "--no-ai",
          "--seed", "42", "--size", "48", "--out", str(tmp_path)])
    out = capsys.readouterr().out
    assert "Mistfall Monastery" in out
    specs = list(tmp_path.glob("*.spec.json"))
    assert len(specs) == 1
    spec = json.loads(specs[0].read_text())
    assert spec["brief"]["_provenance"]["source"] == "fixture (--no-ai)"
    assert spec["theme"] == "alpine"


def test_brief_only_writes_brief_file(tmp_path):
    main(["brief", "--prompt", "x", "--no-ai", "--brief-only",
          "--out", str(tmp_path)])
    briefs = list(tmp_path.glob("*.brief.json"))
    assert len(briefs) == 1
    data = json.loads(briefs[0].read_text())
    assert data["name"] == "Mistfall Monastery"


def test_generate_with_saved_brief(tmp_path):
    main(["brief", "--prompt", "x", "--no-ai", "--brief-only",
          "--out", str(tmp_path)])
    brief_path = next(tmp_path.glob("*.brief.json"))
    main(["generate", "--seed", "9", "--size", "48", "--out", str(tmp_path),
          "--brief", str(brief_path), "--name", "briefed"])
    spec = json.loads((tmp_path / "briefed.spec.json").read_text())
    assert spec["name"] == "Mistfall Monastery"


def test_info_summarizes(tmp_path, capsys):
    main(["generate", "--seed", "3", "--theme", "alpine", "--size", "48",
          "--out", str(tmp_path)])
    capsys.readouterr()
    main(["info", str(tmp_path / "alpine-3.spec.json")])
    out = capsys.readouterr().out
    assert "seed=3" in out


def test_unknown_theme_exits(tmp_path):
    with pytest.raises(SystemExit):
        main(["generate", "--seed", "1", "--theme", "atlantis",
              "--out", str(tmp_path)])


def test_demo_covers_every_theme(tmp_path):
    main(["demo", "--seed", "11", "--size", "48", "--out", str(tmp_path)])
    stems = {p.name.split("-")[0] for p in tmp_path.glob("*.html")}
    assert stems == {"alpine", "desert_dusk", "archipelago", "ashen"}
