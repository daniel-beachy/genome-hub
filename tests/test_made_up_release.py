"""The made-up release must keep up with the dashboard: every table and document a page part looks for is in it."""

import importlib.util
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("made_up_release", ROOT / "scripts" / "made_up_release.py")
made_up = importlib.util.module_from_spec(spec)
spec.loader.exec_module(made_up)


def test_has_everything_the_viewer_looks_for(tmp_path):
    manifest = json.loads((made_up.write(tmp_path) / made_up.RID / "manifest.json").read_text())
    parts = (ROOT / "viewer/src/lib/parts.ts").read_text()
    tables = {n for call in re.findall(r"\bT\(('[^)]*)\)", parts) for n in re.findall(r"'(\w+)'", call)}
    documents = set(re.findall(r"\bD\('(\w+)'\)", parts))
    assert {"repeats", "pgs_traits", "ancestry_components"} <= tables and "coverage" in documents
    assert tables <= set(manifest["tables"])
    assert documents <= set(manifest["documents"])


def test_only_made_up_genes(tmp_path):
    named = {r["gene"] for rows in made_up.tables("XY").values() for r in rows if r.get("gene")}
    assert {g for g in named if not g.startswith("FAKE")} == {"CYP2D6"}  # the page treats this one specially


def test_bare_leaves_out_what_needs_reads(tmp_path):
    manifest = json.loads((made_up.write(tmp_path, bare=True) / made_up.RID / "manifest.json").read_text())
    assert not set(made_up.NEEDS_MORE["tables"]) & set(manifest["tables"])
    assert "claims" in manifest["tables"]
