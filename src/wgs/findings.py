"""Claude's findings (ADR-026 addendum): an AI-written, ranked list of what matters in the genome, kept up to date.

It replaced Claude's take on 2026-12-11. The owner wanted one place in the hub that says, in an AI's words, what
the genome tells him that may affect his life, what is good to know and what is unusual about him, and that
changes as the science does. The text is held to the take's rules (`take.build`): every paragraph and list cites
results as `[[table:key]]`, every citation must exist in the newest release, and the list is marked stale when a
cited result changes after a refresh. Only the "Findings log" at the end, a dated record of each review, may go
without citations.

Unlike the take, the findings live beside the releases, not inside one, so a question session can update them
without the raw data or a pipeline run:

- source: `<releases>/../notes/findings.md` (private, never in this repo);
- published: `<releases>/findings.json`, rebuilt by `wgs findings` and after every `wgs run`.
"""

from __future__ import annotations

import json
from pathlib import Path

from . import take

LOG = "Findings log"


def source(releases: Path) -> Path:
    return releases.parent / "notes" / "findings.md"


def output(releases: Path) -> Path:
    return releases / "findings.json"


def _tables(releases: Path, rid: str | None) -> dict[str, Path] | None:
    m = releases / str(rid) / "manifest.json"
    if not rid or not m.exists():
        return None
    return {k: releases / v["path"] for k, v in json.loads(m.read_text())["tables"].items()}


def build(releases: Path, release: str | None = None) -> dict | None:
    """Check the findings against a release (default: the newest) and write `findings.json`. Returns the
    document, or None when no findings have been written (any old `findings.json` is then left alone)."""
    if release is None:
        index = releases / "index.json"
        if not index.exists():
            return None
        release = json.loads(index.read_text()).get("latest")
    tables = _tables(releases, release)
    if tables is None:
        return None
    doc = take.build(source(releases), tables, lambda rid: _tables(releases, rid), free_after=LOG)
    if doc is None:
        return None
    doc = {"kind": "findings", "checked_against": release, **doc}
    output(releases).write_text(take.to_json(doc))
    return doc


def load(releases: Path) -> dict | None:
    f = output(releases)
    return json.loads(f.read_text()) if f.exists() else None
