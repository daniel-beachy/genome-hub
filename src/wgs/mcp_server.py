"""`wgs mcp`: a local, read-only Model Context Protocol server over the newest release (Step 12).

An AI assistant that speaks MCP (Claude Code, Claude Desktop, …) starts this as a subprocess and talks JSON-RPC 2.0
over stdin/stdout, one message per line. It can read the release the same way `wgs query` does (ADR-027): only a
single SELECT over the release's own tables and documents, nothing written, nothing outside the releases folder. The
genome itself (FASTQ, CRAM, VCF) is never exposed; the assistant sees only rows it asks for.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import IO

from . import __version__
from .readonly import open_release, select
from .take import CITABLE

PROTOCOLS = ("2025-06-18", "2025-03-26", "2024-11-05")
MAX_ROWS = 1000
GUIDE = Path(__file__).resolve().parents[2] / "AGENTS.md"
INSTRUCTIONS = ("Read-only access to one person's whole-genome analysis (a dated release of graded results). "
                "Call `guide` before discussing results and follow it: give each result's grade and reasons, "
                "separate the science from the genotype call, ask before sensitive topics, never present anything "
                "as a diagnosis, and quote only the rows you need. Start with `highlights`; `findings` is an AI's "
                "ranked reading of them.")

TOOLS = [
    {"name": "guide", "description": "How to read and talk about these results: every table and column, the "
     "grading rules, and how to explain results responsibly. Read this first.",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "overview", "description": "The release: its id and date, knowledge versions, self-check results, "
     "and every table (row count, description) and JSON document (as a doc_<name> view).",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "highlights", "description": "The notable results from every section, strongest evidence first, "
     "each with why it was picked and the table and key of the row it came from.",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "result", "description": "Every column of one result, by table and key (e.g. claims + claim_id, "
     "pgx_genes + gene, pgs_traits + trait_id, highlights + highlight_id).",
     "inputSchema": {"type": "object", "required": ["table", "key"], "properties": {
         "table": {"type": "string", "enum": sorted(CITABLE)}, "key": {"type": "string"}}}},
    {"name": "ancestry", "description": "Ancestry and lineages in one small, stable record (schema "
     "genome-hub.ancestry/1) for other tools such as a family-tree hub: continental shares with their noise floors, "
     "the nearest reference populations and which of them the method can't tell apart, and the maternal (mtDNA) "
     "and paternal (Y) haplogroups with their tree path, quality and grades. Same as `wgs export-ancestry`.",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "findings", "description": "Claude's findings: an AI-written, ranked list of what matters most in this "
     "genome (what may affect the person's life, what is good to know, what is unusual, longevity) plus a dated "
     "findings log. Opinion, not a result: each item cites results as table:key, checked against the newest "
     "release (`stale` = a cited result changed since). Quote the cited rows and their grades, not the wording. "
     "To add to it, see ADR-026's addendum: edit notes/findings.md beside the releases, then run `wgs findings`.",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "query", "description": "Run one read-only SQL SELECT (DuckDB dialect) over the release's tables and "
     "doc_<name> views. Prefer narrow queries over dumping whole tables.",
     "inputSchema": {"type": "object", "required": ["sql"], "properties": {
         "sql": {"type": "string"},
         "limit": {"type": "integer", "minimum": 1, "maximum": MAX_ROWS, "default": 200}}}},
]


def _rows(cols: list[str], rows: list[tuple]) -> list[dict]:
    return [dict(zip(cols, r, strict=True)) for r in rows]


ANCESTRY_SCHEMA = "genome-hub.ancestry/1"
ANCESTRY_NOTES = [
    "Shares and nearest populations measure similarity to present-day reference people, not a family history.",
    "A share below its noise floor is not detected: reference people with none of that ancestry get as much by chance.",
    "When the nearest population sits in a group the method can't separate, quote the whole group.",
    "A haplogroup follows one line of ancestors (mother's mother's... or father's father's...) out of thousands.",
]


def _json(v):
    if isinstance(v, str) and v[:1] in "[{":
        try:
            return json.loads(v)
        except ValueError:
            return v
    return v


def ancestry(r) -> dict:
    """The ancestry tables and document of one release as one JSON-ready record (no personal identifiers)."""
    tables = r.manifest["tables"]

    def rows(sql: str, table: str | None = None) -> list[dict]:
        if table is not None and table not in tables:
            return []
        return [{k: _json(v) for k, v in d.items()} for d in _rows(*select(r.con, sql, MAX_ROWS))]

    doc = rows("SELECT * FROM doc_ancestry") if "ancestry" in r.docs else []
    doc = doc[0] if doc else {}
    nearest = doc.get("nearest") or {}
    lines = rows("SELECT line, haplogroup, quality, call_level, evidence_level, overall, call_reasons, tool, tree, "
                 "input, url, alternatives, path FROM haplogroups ORDER BY line", "haplogroups")
    for h in lines:
        h["path"] = [step["haplogroup"] for step in (h.get("path") or []) if step.get("state") == "D"]
    return {
        "schema": ANCESTRY_SCHEMA,
        "release": r.id,
        "created": r.manifest.get("created"),
        "truth_set": r.manifest.get("truth_set"),
        "sex": doc.get("sex"),
        "continental": rows("SELECT name, share, noise_floor, detected, overall FROM ancestry_components "
                            "ORDER BY share DESC", "ancestry_components"),
        "main_group": doc.get("main"),
        "nearest": {k: nearest.get(k) for k in ("nearest", "group", "accuracy", "evidence_level",
                                                "evidence_reasons", "call_level", "overall", "panels")},
        "neighbour_populations": rows(
            "SELECT code, name, description, panel, neighbours, loo_recall, in_nearest_group, url "
            "FROM ancestry_populations WHERE neighbours > 0 ORDER BY neighbours DESC", "ancestry_populations"),
        "haplogroups": {h.pop("line"): h for h in lines},
        "knowledge": doc.get("knowledge"),
        "notes": ANCESTRY_NOTES,
    }


def call(releases_dir: Path, name: str, args: dict) -> object:
    if name == "guide":
        return GUIDE.read_text() if GUIDE.exists() else INSTRUCTIONS
    if name == "findings":
        from . import findings

        return findings.load(releases_dir) or {"findings": None, "note": "No findings have been written yet."}
    r = open_release(releases_dir)
    try:
        if name == "overview":
            m = r.manifest
            checks = (_rows(*select(r.con, "SELECT counts FROM doc_checks", 1))[0]["counts"]
                      if "checks" in r.docs else None)
            return {"release": r.id, "created": m.get("created"), "pipeline_version": m.get("pipeline_version"),
                    "truth_set": m.get("truth_set"), "knowledge": m.get("knowledge"), "self_checks": checks,
                    "tables": {k: {"rows": t.get("rows"), "description": t.get("description")}
                               for k, t in m["tables"].items()},
                    "documents": [f"doc_{d}" for d in r.docs]}
        if name == "highlights":
            if "highlights" not in r.manifest["tables"]:
                return []
            return _rows(*select(r.con, "SELECT rank, kind_label, section, title, statement, notable_because, "
                                        "overall, evidence_level, call_level, sensitive, ref_table, ref_key "
                                        "FROM highlights ORDER BY rank", MAX_ROWS))
        if name == "result":
            table, key = args["table"], str(args["key"])
            if table not in CITABLE or table not in r.manifest["tables"]:
                raise ValueError(f"no table {table} in this release")
            col = CITABLE[table][0]
            rows = r.con.execute(f"SELECT * FROM {table} WHERE CAST({col} AS VARCHAR) = ?", [key])
            found = _rows([d[0] for d in rows.description], rows.fetchall())
            if not found:
                raise ValueError(f"no {table} row with {col} = {key}")
            return found
        if name == "ancestry":
            return ancestry(r)
        if name == "query":
            limit = max(1, min(int(args.get("limit", 200)), MAX_ROWS))
            return _rows(*select(r.con, args["sql"], limit))
    finally:
        r.con.close()
    raise ValueError(f"unknown tool {name}")


def handle(releases_dir: Path, msg: dict) -> dict | None:
    method, mid = msg.get("method"), msg.get("id")
    if mid is None:  # a notification (initialized, cancelled, …): no reply
        return None
    if method == "initialize":
        asked = msg.get("params", {}).get("protocolVersion")
        result = {"protocolVersion": asked if asked in PROTOCOLS else PROTOCOLS[0],
                  "capabilities": {"tools": {}}, "serverInfo": {"name": "wgs", "version": __version__},
                  "instructions": INSTRUCTIONS}
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": TOOLS}
    elif method == "tools/call":
        p = msg.get("params", {})
        try:
            out = call(releases_dir, p.get("name", ""), p.get("arguments") or {})
            text = out if isinstance(out, str) else json.dumps(out, default=str, indent=1)
            result = {"content": [{"type": "text", "text": text}], "isError": False}
        except Exception as e:  # a bad query is the assistant's to fix: report it as a tool error
            result = {"content": [{"type": "text", "text": f"{type(e).__name__}: {e}"}], "isError": True}
    else:
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"unknown method {method}"}}
    return {"jsonrpc": "2.0", "id": mid, "result": result}


def serve(releases_dir: Path, stdin: IO[str] = sys.stdin, stdout: IO[str] = sys.stdout) -> None:
    for line in stdin:
        if not line.strip():
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            reply = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "parse error"}}
        else:
            reply = handle(releases_dir, msg) if isinstance(msg, dict) else {
                "jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "batches are not supported"}}
        if reply is not None:
            stdout.write(json.dumps(reply, default=str) + "\n")
            stdout.flush()
