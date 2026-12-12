"""Claude's findings (ADR-026 addendum): checked against the newest release, the log may go uncited, and a later
release marks them stale when a cited result changed."""

from __future__ import annotations

import json

import pandas as pd

from wgs import findings, mcp_server

FINDINGS = """---
author: Claude (test)
written: 2026-12-11
written_for: r1
---
## May affect your care

- **Slow at one medicine** (*1/*3A, *only* sometimes) [[pgx_genes:TPMT]]

## Longevity

One allele looked up by position [[annotations:6:100:G:T]], in a readable stretch [[callable:6:50]]
([a study](https://example.org/x)), not [this](http://bad).

## Findings log

- 2026-12-11: first ranked review, written without a citation.
"""


def _release(rd, rid, phenotype):
    d = rd / "objects" / rid
    d.mkdir(parents=True)
    pd.DataFrame([{"gene": "TPMT", "diplotype": "*1/*3A", "phenotype": phenotype, "overall": "Strong"}]
                 ).to_parquet(d / "pgx_genes.parquet")
    pd.DataFrame([{"chrom": "6", "pos": 100, "ref": "G", "alt": "T", "rsid": "rs1", "gene": "FOXO3", "gt": "1/1"}]
                 ).to_parquet(d / "annotations.parquet")
    pd.DataFrame([{"chrom": "6", "start": 50, "end": 200, "state": "CALLABLE"}]).to_parquet(d / "callable.parquet")
    (rd / rid).mkdir()
    tables = {t: {"path": f"objects/{rid}/{t}.parquet"} for t in ("pgx_genes", "annotations", "callable")}
    (rd / rid / "manifest.json").write_text(json.dumps({"id": rid, "tables": tables}))
    (rd / "index.json").write_text(json.dumps({"latest": rid, "releases": [{"id": rid}]}))


def test_findings_are_checked_and_published_beside_the_releases(tmp_path):
    rd = tmp_path / "releases"
    _release(rd, "r1", "Intermediate")
    assert findings.build(rd) is None  # nothing written yet
    findings.source(rd).parent.mkdir(parents=True)
    findings.source(rd).write_text(FINDINGS)
    doc = findings.build(rd)
    assert doc["problems"] == [] and not doc["stale"] and doc["checked_against"] == "r1"
    cites = {c["ref"]: c for c in doc["citations"]}
    assert cites["annotations:6:100:G:T"]["title"] == "FOXO3 rs1"
    assert cites["callable:6:50"]["page"] == "qc"
    item = doc["blocks"][1]["items"][0]
    assert {"t": "text", "v": " (*1/*3A, "} in item and {"t": "i", "v": "only"} in item  # star alleles stay text
    para = next(b for b in doc["blocks"] if b["type"] == "p")["segments"]
    assert {"t": "a", "v": "a study", "href": "https://example.org/x"} in para
    assert not any(x.get("href", "").startswith("http:") for x in para)  # only https links become links
    assert doc["blocks"][-1]["type"] == "ul"  # the log, kept though it cites nothing
    assert findings.load(rd) == json.loads(findings.output(rd).read_text())
    assert mcp_server.call(rd, "findings", {})["checked_against"] == "r1"


def test_findings_go_stale_after_a_release_changes_a_cited_result(tmp_path):
    rd = tmp_path / "releases"
    _release(rd, "r1", "Intermediate")
    _release(rd, "r2", "Poor")
    findings.source(rd).parent.mkdir(parents=True)
    findings.source(rd).write_text(FINDINGS)
    doc = findings.build(rd)
    assert doc["checked_against"] == "r2" and doc["stale"]
    assert [c["ref"] for c in doc["citations"] if c["changed"]] == ["pgx_genes:TPMT"]


def test_uncited_text_outside_the_log_is_a_problem(tmp_path):
    rd = tmp_path / "releases"
    _release(rd, "r1", "Intermediate")
    findings.source(rd).parent.mkdir(parents=True)
    findings.source(rd).write_text(FINDINGS.replace("## Findings log", "A claim with no source.\n\n## Findings log"))
    assert findings.build(rd)["problems"][0].startswith("Cites nothing")


def test_a_cited_table_that_lost_its_columns_is_a_problem_not_a_crash(tmp_path):
    rd = tmp_path / "releases"
    _release(rd, "r1", "Intermediate")
    pd.DataFrame({"line": ["maternal"]}).to_parquet(rd / "objects" / "r1" / "callable.parquet")  # no chrom/start
    findings.source(rd).parent.mkdir(parents=True)
    findings.source(rd).write_text(FINDINGS)
    doc = findings.build(rd)
    assert any(p.startswith("Can't read table callable") for p in doc["problems"])
