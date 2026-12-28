"""VCF → columnar variant store (Parquet)."""

from __future__ import annotations

import json
from pathlib import Path

import duckdb

from .. import alleles
from ..pipeline import CANONICAL, Context, Stage, run, write_json

QUERY_FMT = r"%CHROM\t%POS\t%ID\t%REF\t%ALT\t%QUAL\t%FILTER\t%INFO/OLD\t[%GT\t%GQ\t%DP\t%AD\t%VAF]\n"
SAMPLE_TAGS = ("GT", "GQ", "DP", "AD", "VAF")
COLUMNS = {
    "chrom_raw": "VARCHAR", "pos": "BIGINT", "vid": "VARCHAR", "ref": "VARCHAR", "alt": "VARCHAR",
    "qual": "VARCHAR", "filter": "VARCHAR", "old": "VARCHAR", "gt": "VARCHAR", "gq": "VARCHAR",
    "dp": "VARCHAR", "ad": "VARCHAR", "vaf": "VARCHAR",
}


def vcf_file(ctx: Context) -> Path | None:
    f = ctx.inv.first("vcf") or ctx.inv.first("gvcf")
    return f.path if f else None


def out_dir(ctx: Context) -> Path:
    p = ctx.work / "variants"
    p.mkdir(parents=True, exist_ok=True)
    return p


def variants_parquet(ctx: Context) -> Path:
    return out_dir(ctx) / "variants.parquet"


def vcf_index(ctx: Context) -> Path:
    """Index stored in the workspace so input folders stay read-only."""
    return out_dir(ctx) / "input.vcf.gz.tbi"


def ensure_index(ctx: Context) -> None:
    vcf = vcf_file(ctx)
    if not Path(str(vcf) + ".tbi").exists():
        run(["bcftools", "index", "-f", "-t", "--threads", "2", "-o", str(vcf_index(ctx)), str(vcf)],
            log=ctx.logs / "variants.log")


def usable_fasta(ctx: Context) -> Path | None:
    """The verified reference, if it has every contig the VCF has records on: `bcftools norm` stops without."""
    from . import reference

    fasta = reference.reference_fasta(ctx)
    if not fasta:
        return None
    ensure_index(ctx)
    return fasta if reference.covers(reference.fai_contigs(fasta), reference.vcf_contigs(ctx)) else None


def _spelling_file(ctx: Context) -> Path:
    return out_dir(ctx) / "spelling.json"


def spelling_fasta(ctx: Context) -> Path | None:
    """The reference the variant store was left-aligned against, or None when its alleles were only trimmed. The
    annotate stage joins to the store on position, REF and ALT, so it must write alleles the same way."""
    p = _spelling_file(ctx)
    fasta = json.loads(p.read_text()).get("reference") if p.exists() else None
    return Path(fasta) if fasta else None


def vcf_with_index(ctx: Context) -> str:
    vcf = vcf_file(ctx)
    own = Path(str(vcf) + ".tbi")
    return str(vcf) if own.exists() else f"{vcf}##idx##{vcf_index(ctx)}"


def query_format(format_tags: set[str]) -> str:
    """QUERY_FMT with '.' for the per-sample fields this VCF doesn't define. bcftools stops at an undefined tag, and
    not every VCF has DeepVariant's: a truth set (Genome in a Bottle) has only GT and GQ in the demo input."""
    fmt = QUERY_FMT
    for tag in SAMPLE_TAGS:
        if tag not in format_tags:
            fmt = fmt.replace(f"%{tag}", ".")
    return fmt


def _format_tags(vcf: Path) -> set[str]:
    import pysam

    with pysam.VariantFile(str(vcf)) as vf:
        return set(vf.header.formats)


def _sql_num(col: str, typ: str) -> str:
    return f"TRY_CAST(NULLIF(NULLIF({col}, '.'), '') AS {typ})"


def build(ctx: Context) -> dict:
    vcf = vcf_file(ctx)
    log = ctx.logs / "variants.log"
    ensure_index(ctx)
    tsv = ctx.scratch / "variants.tsv"
    fasta = usable_fasta(ctx)
    run(["bash", "-o", "pipefail", "-c", f"{alleles.split_command(str(vcf), fasta, old_tag='OLD')} | "
         f"bcftools query -f '{query_format(_format_tags(vcf))}' > '{tsv}'"], log=log)

    chrom_order = "CASE c " + " ".join(f"WHEN '{c}' THEN {i}" for i, c in enumerate(CANONICAL)) + " ELSE 99 END"
    out = variants_parquet(ctx)
    tmp = out.with_suffix(".parquet.tmp")
    con = duckdb.connect()
    con.execute(f"SET threads={ctx.threads}; SET preserve_insertion_order=false;")
    con.execute(f"""
        CREATE TEMP VIEW raw AS SELECT * FROM read_csv('{tsv}', delim='\t', header=false, quote='', escape='',
            columns={COLUMNS!r}, auto_detect=false);
    """)
    con.execute(f"""
        COPY (
          WITH t AS (
            SELECT *, regexp_replace(regexp_replace(chrom_raw, '^chr', ''), '^M$', 'MT') AS c,
                   string_split(ad, ',') AS ads,
                   -- OLD is the record as it was, `chrom|pos|ref|alts|n`: set for a split site, and also for a
                   -- record that was only left-aligned, which isn't a multi-allelic site
                   CASE WHEN old LIKE '%|%|%|%' THEN string_split(old, '|') END AS was FROM raw)
          SELECT
            c AS chrom, ({chrom_order})::UTINYINT AS chrom_order, pos::INTEGER AS pos,
            NULLIF(vid, '.') AS vcf_id, ref, alt,
            CASE WHEN length(ref)=1 AND length(alt)=1 THEN 'SNV'
                 WHEN length(ref)=length(alt) THEN 'MNV'
                 WHEN length(ref)<length(alt) THEN 'INS' ELSE 'DEL' END AS vtype,
            {_sql_num('qual', 'FLOAT')} AS qual, filter,
            gt,
            CASE WHEN gt IN ('./.', '.', './0', '0/.') THEN 'nocall'
                 WHEN gt IN ('0/0', '0', '0|0') THEN 'ref'
                 WHEN gt IN ('1', '2') THEN 'hemi'
                 WHEN split_part(replace(gt, '|', '/'), '/', 1) = split_part(replace(gt, '|', '/'), '/', 2)
                      THEN 'hom'
                 ELSE 'het' END AS zygosity,
            {_sql_num('gq', 'SMALLINT')} AS gq, {_sql_num('dp', 'SMALLINT')} AS dp,
            TRY_CAST(ads[1] AS SMALLINT) AS ad_ref, TRY_CAST(ads[2] AS SMALLINT) AS ad_alt,
            {_sql_num('vaf', 'FLOAT')} AS vaf,
            coalesce(contains(was[4], ','), false) AS multiallelic,
            -- where the original record starts: the alleles of one split site share it
            coalesce(TRY_CAST(was[2] AS INTEGER), pos::INTEGER) AS site_pos
          FROM t
          -- Splitting e.g. a 0/2 site yields a meaningless 0/0 row for allele 1; drop those.
          WHERE NOT (coalesce(contains(was[4], ','), false) AND gt IN ('0/0', '0|0') AND filter = 'PASS')
          ORDER BY chrom_order, chrom, pos, ref, alt
        ) TO '{tmp}' (FORMAT parquet, COMPRESSION zstd, ROW_GROUP_SIZE 100000);
    """)
    tmp.replace(out)
    stats = con.execute(f"""
        SELECT count(*) AS records,
               count(*) FILTER (WHERE filter='PASS') AS pass,
               count(*) FILTER (WHERE filter='RefCall') AS refcall,
               count(*) FILTER (WHERE filter='NoCall') AS nocall
        FROM '{out}'""").fetchone()
    tsv.unlink(missing_ok=True)
    write_json(_spelling_file(ctx), {"reference": str(fasta) if fasta else None})
    return {"records": stats[0], "pass": stats[1], "refcall": stats[2], "nocall": stats[3],
            "left_aligned": fasta is not None, "parquet_bytes": out.stat().st_size}


STAGE = Stage(
    name="variants", version="3", title="Variant store (VCF → Parquet)", fn=build,
    inputs=lambda ctx: [vcf_file(ctx)],
    outputs=lambda ctx: [variants_parquet(ctx), _spelling_file(ctx)],
    available=lambda ctx: None if vcf_file(ctx) else "no VCF found",
    params=lambda ctx: {"left_aligned": usable_fasta(ctx) is not None},
)
