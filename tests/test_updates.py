"""The monthly knowledge check: a later date or a new file name is newer; it alerts only for sources that matter."""

from __future__ import annotations

import json

from wgs.knowledge import Upstream, updates

URL = "https://example.org/clinvar.vcf.gz"


def test_compare_spots_newer_files_and_names():
    rec = [{"url": URL, "last_modified": "2026-10-19 19:29:38"}, {"url": "vendored:x.csv", "last_modified": None}]
    assert updates.compare(rec, [Upstream(URL, "2026-10-19T19:29:38Z")])[0] == "same"
    state, latest = updates.compare(rec, [Upstream(URL, "Wed, 09 Dec 2026 17:07:57 GMT")])
    assert state == "newer" and latest.strftime("%Y-%m-%d") == "2026-12-09"
    assert updates.compare(rec, [Upstream(URL.replace("clinvar", "clinvar2"), None)])[0] == "newer"
    assert updates.compare([{"url": URL, "last_modified": None}], [Upstream(URL, None)])[0] == "unknown"


def _result(*rows):
    return {"checked": "2026-12-11T10:00:00Z", "release": "r1", "release_created": "2026-10-24T23:59:50Z",
            "sources": [dict(zip(("id", "title", "state", "matters"), r, strict=True), in_release="v",
                             upstream_date="2026-12-09") for r in rows]}


def test_alert_only_when_something_that_matters_moved(tmp_path):
    report = tmp_path / "knowledge-check.md"
    report.write_text("x")
    status = tmp_path / "Library/Application Support/MacHub/status/genome-hub-knowledge.json"
    minor = _result(("hpo", "HPO", "newer", False), ("pgs_catalog", "PGS Catalog", "newer", False))
    assert updates.notify(minor, tmp_path, report) is None
    assert json.loads(status.read_text())["state"] == "ok"
    alert = updates.notify(_result(("clinvar", "ClinVar", "newer", True)), tmp_path, report)
    assert alert["id"] == "genome-hub-knowledge" and alert["summary"].startswith("ClinVar updated")
    assert alert["link"].startswith("file://")
    assert list((tmp_path / "Library/Application Support/MacHub/alerts").glob("*.json"))
    offline = _result(("clinvar", "ClinVar", "failed", True))
    assert updates.notify(offline, tmp_path, report) is None
    assert json.loads(status.read_text())["state"] == "skipped"
    assert "wgs refresh --pgs" in updates.report(minor)
