"""Is there newer knowledge than the newest release used? A monthly check that needs no drive and downloads nothing.

The newest release records, in its `knowledge` document, the upstream files each source was built from and their
Last-Modified dates. This asks each source where its data lives now (`Source.probe`, the same HEAD requests a
refresh starts with) and reports the sources whose files have moved on: a new file name (PharmCAT 3.5 after 3.4) or
a later date. Nothing is fetched or rebuilt; acting on it is still `wgs knowledge refresh` + `wgs run`, which need
the drive (`wgs refresh`). `wgs knowledge check --notify` (run monthly by launchd, `wgs knowledge schedule`) also
tells Mac Hub.
"""

from __future__ import annotations

import email.utils
import json
import tempfile
from datetime import UTC, datetime, timedelta
from pathlib import Path

# Sources whose updates can change a finding, a medicine result or a score; the rest (gene descriptions, frozen
# references, the accuracy benchmark) are listed but don't trigger an alert on their own.
# The PGS Catalog releases most weeks and refreshing it can mean hours of scoring (`wgs refresh --pgs`, ask first),
# so it is reported but never alerts on its own.
MATTERS = {"clinvar", "clingen", "pharmcat", "gwas_catalog", "strchive", "imgt_hla", "orphanet",
           "sfari", "mane", "constraint", "acmg_sf"}
# Probing these needs the drive (the knowledge store) and they change nothing about the owner's results.
SKIP = {"giab"}
SLOW = {"pgs_catalog", "pgs_reference"}


def _when(s: str | None) -> datetime | None:
    """Last-Modified as recorded ("2026-10-19 19:29:38", "2026-10-19T19:29:38Z" or an HTTP date)."""
    if not s:
        return None
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00")).replace(tzinfo=UTC)
    except ValueError:
        pass
    try:
        return email.utils.parsedate_to_datetime(s).astimezone(UTC)
    except (TypeError, ValueError):
        return None


def compare(recorded: list[dict], now: list) -> tuple[str, datetime | None]:
    """'newer', 'same' or 'unknown' for one source, plus the newest upstream date seen now."""
    rec = {u["url"]: _when(u.get("last_modified")) for u in recorded if u["url"].startswith("http")}
    cur = {u.url: _when(u.last_modified) for u in now if u.url.startswith("http")}
    latest = max((d for d in cur.values() if d), default=None)
    if set(rec) != set(cur):
        return "newer", latest
    dated = [(rec[u], cur[u]) for u in cur if rec[u] and cur[u]]
    if any(c - r > timedelta(minutes=1) for r, c in dated):
        return "newer", latest
    if len(dated) < len(cur):
        return "unknown", latest
    return "same", latest


def check(releases: Path) -> dict:
    from .registry import SOURCES

    index = json.loads((releases / "index.json").read_text())
    rid = index["latest"]
    manifest = json.loads((releases / rid / "manifest.json").read_text())
    know = json.loads((releases / manifest["documents"]["knowledge"]["path"]).read_text())
    out = {"checked": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"), "release": rid,
           "release_created": manifest["created"], "sources": []}
    with tempfile.TemporaryDirectory() as tmp:
        for src in SOURCES:
            info = know["sources"].get(src.id)
            if src.id in SKIP or not info:
                continue
            src.workspace, src.store = Path(tmp), None
            row = {"id": src.id, "title": src.title, "in_release": info.get("version"), "matters": src.id in MATTERS}
            for _attempt in (1, 2):  # EBI's FTP host refuses connections now and then
                try:
                    state, latest = compare(info.get("upstream", []), src.probe(None))
                    row |= {"state": state, "upstream_date": latest.strftime("%Y-%m-%d") if latest else None}
                    break
                except Exception as exc:  # one source failing must not stop the check
                    row |= {"state": "failed", "error": f"{type(exc).__name__}: {exc}"[:200]}
            out["sources"].append(row)
    return out


def report(result: dict) -> str:
    newer = [s for s in result["sources"] if s["state"] == "newer"]
    lines = [f"# Genome Hub: newer knowledge check, {result['checked'][:10]}", "",
             f"Your newest release is {result['release']} (built {result['release_created'][:10]}).", ""]
    if newer:
        lines += ["Sources with newer data than that release:", ""]
        lines += [f"- {s['title']}: release used {s['in_release']}; upstream now dated {s['upstream_date'] or '?'}"
                  + (" (refreshed only by `wgs refresh --pgs`: new scores can mean hours of reference scoring)"
                     if s["id"] in SLOW else "" if s["matters"] else " (doesn't change findings on its own)")
                  for s in newer]
        lines += ["", "To bring your results up to date (plug in the drive; about 20 minutes):", "",
                  "    cd ~/AI_PROJECTS/genome-hub", "    pixi run wgs refresh", "",
                  "Then open Genome Hub: \"What changed\" lists what moved, and Claude's findings turn amber where a "
                  "cited result changed."]
    else:
        lines += ["Every source that could be checked is unchanged."]
    other = [s for s in result["sources"] if s["state"] in ("unknown", "failed")]
    if other:
        lines += ["", "Couldn't tell: " + ", ".join(
            f"{s['title']} ({'no date published' if s['state'] == 'unknown' else 'check failed'})" for s in other)]
    return "\n".join(lines) + "\n"


def notify(result: dict, home: Path, report_file: Path) -> dict | None:
    """Mac Hub status file every run; an alert when a source that matters has moved on. Returns the alert."""
    machub = home / "Library" / "Application Support" / "MacHub"
    srcs = result["sources"]
    failed = sum(s["state"] == "failed" for s in srcs)
    state = "skipped" if srcs and failed == len(srcs) else "ok"
    status = {"state": state, "finished": result["checked"],
              "summary": "offline: no source answered" if state == "skipped" else
              f"{sum(s['state'] == 'newer' for s in srcs)} sources newer, {failed} not reachable"}
    _write(machub / "status" / "genome-hub-knowledge.json", status)
    matters = [s for s in srcs if s["state"] == "newer" and s["matters"]]
    if not matters:
        return None
    names = ", ".join(s["title"].split(" (")[0] for s in matters[:4]) + (" and more" if len(matters) > 4 else "")
    alert = {"title": "Genome Hub: newer genetics knowledge",
             "summary": f"{names} updated since your results ({result['release_created'][:10]}). Plug in the "
                        "drive and run a refresh (about 20 minutes) to see what changed for you.",
             "link": report_file.as_uri(), "source": "genome-hub", "id": "genome-hub-knowledge"}
    _write(machub / "alerts" / f"genome-hub-knowledge-{result['checked'][:10]}.json", alert)
    return alert


def _write(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=1))
    tmp.rename(path)
