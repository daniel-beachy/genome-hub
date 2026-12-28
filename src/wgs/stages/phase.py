"""Read-backed phasing (ADR-031): which of two changes in one gene sit on the same chromosome copy.

The VCF is unphased: for two heterozygous changes in a gene it can't say whether they are on the same copy (one
from one parent, "in cis") or on different copies ("in trans"). For a recessive gene that difference matters (primer
§2), and medicine-gene star alleles are defined per copy. WhatsHap answers it from reads (or read pairs) that cover
two heterozygous sites at once, chaining such links through every heterozygous site in the gene into "phase blocks".
Two changes can be compared only inside one block; across blocks the answer is "not linked".

Phased are the genes where the dashboard shows two or more heterozygous changes: disease-like findings (carrier,
monogenic, predicted, uncertain) and medicine-gene variant positions. Only the span from the first to the last of
those changes (plus a margin) is read, and the phased VCF is kept with the regions it was made for, so a knowledge
refresh that leaves the regions alone reuses it instead of reading the CRAM again.

CYP2D6 is left out: its look-alike CYP2D7 makes short-read phasing unreliable,
and its result comes from Cyrius, which reads the genes' copy numbers instead. Nothing here changes a grade; the
pairs are shown next to the findings they concern.
"""

from __future__ import annotations

import itertools
import json
import shutil
from pathlib import Path

import duckdb
import pandas as pd

from ..pipeline import Context, Stage, run, write_json
from . import annotate, pgx, reference, variants

GROUPS = ("carrier", "monogenic", "predicted", "uncertain")
SKIP_GENES = {"CYP2D6"}
RELATIONS = ["same_copy", "different_copies", "not_linked"]
PAD = 2000  # bases read on either side of a gene's outermost changes


def out_dir(ctx: Context) -> Path:
    p = ctx.work / "phase"
    p.mkdir(parents=True, exist_ok=True)
    return p


def out_table(ctx: Context) -> Path:
    return out_dir(ctx) / "phasing.parquet"


def out_summary(ctx: Context) -> Path:
    return out_dir(ctx) / "phasing.json"


def _tool() -> str | None:
    from .pgx import _env_tool

    return _env_tool("phase", "whatshap")


def relation(a: dict | None, b: dict | None) -> str:
    """Same copy / different copies / not linked, from two phased records ({ps, alt_on} or None if unphased)."""
    if not a or not b or a.get("ps") is None or a.get("ps") != b.get("ps"):
        return "not_linked"
    return "same_copy" if a["alt_on"] == b["alt_on"] else "different_copies"


def _of_interest(ctx: Context) -> pd.DataFrame:
    """Heterozygous changes the dashboard shows: disease-like findings and medicine-gene variant positions."""
    con = duckdb.connect()
    claims = con.execute(f"""SELECT DISTINCT gene, chrom, pos, ref, alt, claim_id AS ref_key, 'claims' AS ref_table,
          coalesce(aa_change, rsid, chrom || ':' || pos) AS label, section
        FROM '{annotate.claims_path(ctx)}'
        WHERE "group" IN {GROUPS} AND copies = 1
          AND coalesce(zygosity, 'het') = 'het' AND gene IS NOT NULL AND pos IS NOT NULL""").df()
    pos = pgx.out_paths(ctx)["positions"]
    meds = con.execute(f"""SELECT gene, chrom37 AS chrom, pos37 AS pos, ref, alts[1] AS alt, gene AS ref_key,
          'pgx_genes' AS ref_table, coalesce(rsid, chrom37 || ':' || pos37) AS label, 'pgx' AS section
        FROM '{pos}' WHERE status = 'variant' AND gt IN ('0/1', '1/0', '0|1', '1|0') AND chrom37 IS NOT NULL
          AND gene IN (SELECT gene FROM '{pos}' WHERE status = 'variant' GROUP BY gene HAVING count(*) >= 2)""").df() \
        if pos.exists() else pd.DataFrame()
    both = pd.concat([claims, meds], ignore_index=True)
    both["chrom"] = both["chrom"].astype(str).str.removeprefix("chr")
    return both[~both["gene"].isin(SKIP_GENES)].drop_duplicates(["gene", "chrom", "pos", "ref", "alt"])


def pairable(want: pd.DataFrame) -> pd.DataFrame:
    """Only genes with two or more changes can form a pair."""
    return want[want.groupby("gene")["gene"].transform("size") >= 2]


def spans(want: pd.DataFrame, prefix: str, pad: int = PAD) -> str:
    """BED text: one interval per gene, from its first to its last change, padded."""
    g = want.groupby(["gene", "chrom"])["pos"].agg(["min", "max"]).reset_index().sort_values(["chrom", "min"])
    return "".join(f"{prefix}{r.chrom}\t{max(0, int(r.min) - 1 - pad)}\t{int(r.max) + pad}\n" for r in g.itertuples())


def _phased(vcf: Path) -> dict[tuple, dict]:
    import pysam

    out = {}
    with pysam.VariantFile(str(vcf)) as vf:
        sample = list(vf.header.samples)[0]
        for r in vf:
            s = r.samples[sample]
            gt = s.get("GT")
            if not r.alts or len(r.alts) != 1 or not gt or None in gt or sorted(gt) != [0, 1]:
                continue
            key = (r.chrom.removeprefix("chr"), r.pos, r.ref, r.alts[0])
            out[key] = {"ps": s.get("PS"), "alt_on": gt.index(1)} if s.phased and s.get("PS") is not None else None
    return out


def _phase(ctx: Context) -> dict:
    fasta = reference.reference_fasta(ctx)
    aln = ctx.inv.first("cram") or ctx.inv.first("bam")
    log = ctx.logs / "phase.log"
    want = pairable(_of_interest(ctx))
    genes = sorted(want["gene"].unique())
    prefix = "chr" if "chr1" in reference.cram_contigs(ctx) else ""
    bed_text = spans(want, prefix) if len(want) else ""
    vcf, vcf_path = variants.vcf_with_index(ctx), Path(variants.vcf_file(ctx))
    version = run([_tool(), "--version"], capture=True).stdout.strip()
    key = {"regions": bed_text, "tool": version, "vcf": [str(vcf_path), vcf_path.stat().st_size],
           "reads": [str(aln.path), aln.path.stat().st_size]}
    phased_vcf, key_file = out_dir(ctx) / "phased.vcf.gz", out_dir(ctx) / "phased.key.json"
    reused = phased_vcf.exists() and key_file.exists() and json.loads(key_file.read_text()) == key
    if bed_text and not reused:
        work = ctx.scratch / "phase"
        shutil.rmtree(work, ignore_errors=True)
        work.mkdir(parents=True)
        bed = work / "spans.bed"
        bed.write_text(bed_text)
        sub = work / "het.vcf.gz"
        run(f"bcftools view -f PASS,. -g het -m2 -M2 -R '{bed}' '{vcf}' -Oz -o '{sub}'", shell=True, log=log)
        run(["bcftools", "index", "-f", "-t", str(sub)], log=log)
        key_file.unlink(missing_ok=True)
        run([_tool(), "phase", "--reference", str(fasta), "--ignore-read-groups", "--indels", "-o",
             str(phased_vcf), str(sub), str(aln.path)], log=log)
        write_json(key_file, key)
    calls = {}
    if bed_text:
        # The findings' positions and letters are left-aligned (ADR-033), and the raw VCF's may not be
        aligned = ctx.scratch / "phased.aligned.vcf"
        run(["bcftools", "norm", "-f", str(fasta), "-c", "w", "-Ov", "-o", str(aligned), str(phased_vcf)], log=log)
        calls = _phased(aligned)
        aligned.unlink()
    rows = []
    for gene, g in want.groupby("gene"):
        recs = g.to_dict("records")
        for a, b in itertools.combinations(sorted(recs, key=lambda r: r["pos"]), 2):
            pa_ = calls.get((a["chrom"], int(a["pos"]), a["ref"], a["alt"]))
            pb = calls.get((b["chrom"], int(b["pos"]), b["ref"], b["alt"]))
            rows.append({"gene": gene, "chrom": a["chrom"], "section": a["section"] if a["section"] == b["section"]
                         else "mixed", "a_pos": int(a["pos"]), "a_label": a["label"], "a_ref_table": a["ref_table"],
                         "a_ref_key": a["ref_key"], "b_pos": int(b["pos"]), "b_label": b["label"],
                         "b_ref_table": b["ref_table"], "b_ref_key": b["ref_key"],
                         "distance": int(b["pos"]) - int(a["pos"]), "relation": relation(pa_, pb),
                         "a_phased": pa_ is not None, "b_phased": pb is not None})
    df = pd.DataFrame(rows, columns=["gene", "chrom", "section", "a_pos", "a_label", "a_ref_table", "a_ref_key",
                                     "b_pos", "b_label", "b_ref_table", "b_ref_key", "distance", "relation",
                                     "a_phased", "b_phased"])
    df.to_parquet(out_table(ctx), index=False)
    het = len(calls)
    summary = {"tool": "WhatsHap " + version, "genes": genes, "regions": bed_text.count("\n"), "het_sites": het,
               "phased_sites": sum(1 for v in calls.values() if v), "blocks": len({(k[0], v["ps"])
                                                                                  for k, v in calls.items() if v}),
               "pairs": {r: int((df["relation"] == r).sum()) for r in RELATIONS}}
    write_json(out_summary(ctx), summary)
    return {"genes": len(genes), "pairs": len(df), "reused": reused, **summary["pairs"]}


def _inputs(ctx: Context) -> list[Path]:
    aln = ctx.inv.first("cram") or ctx.inv.first("bam")
    pos = pgx.out_paths(ctx)["positions"]
    return [p for p in (aln.path if aln else None, variants.vcf_file(ctx), annotate.claims_path(ctx),
                        pos if pos.exists() else None, reference.reference_fasta(ctx)) if p]


def _available(ctx: Context) -> str | None:
    if not (ctx.inv.first("cram") or ctx.inv.first("bam")):
        return "no CRAM/BAM found (phasing reads the reads)"
    if not variants.vcf_file(ctx):
        return "no VCF to phase"
    if not reference.reference_fasta(ctx):
        return "CRAM reference not verified yet (reference stage)"
    if not annotate.claims_path(ctx).exists():
        return "no findings yet (annotate stage)"
    if not _tool():
        return "WhatsHap not installed (pixi install -e phase)"
    return None


STAGE = Stage(
    name="phase", version="3", title="Read-backed phasing (WhatsHap) of genes with findings", fn=_phase,
    inputs=_inputs, outputs=lambda ctx: [out_table(ctx), out_summary(ctx)], available=_available,
    params=lambda ctx: {"groups": list(GROUPS), "skip": sorted(SKIP_GENES), "pad": PAD},
)
