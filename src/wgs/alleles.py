"""One way of writing a variant, so tables that name the same change agree (ADR-033).

Where your two copies differ from the reference in different ways, a caller writes one record with a shared REF
(`ATT` to `A,AT`). Splitting it leaves the second change as `ATT>AT`, while ClinVar, 1000 Genomes and the rest list
it as `AT>A`. Every table is joined on exact position, REF and ALT, so both sides are brought to the same shortest,
left-aligned form: with a reference genome by `bcftools norm -f`, else by trimming the letters REF and ALT share.
"""

from __future__ import annotations

import shlex
from pathlib import Path

# Trims shared trailing, then leading letters, keeping at least one of each (VCF columns 2, 4 and 5).
# Symbolic alleles such as <DEL> are left alone.
AWK_TRIM = r"""BEGIN { FS = OFS = "\t" }
/^#/ { print; next }
length($4) > 1 && length($5) > 1 && $5 !~ /[^ACGTNacgtn]/ {
  r = $4; a = $5; p = $2
  while (length(r) > 1 && length(a) > 1 && substr(r, length(r)) == substr(a, length(a))) {
    r = substr(r, 1, length(r) - 1); a = substr(a, 1, length(a) - 1) }
  while (length(r) > 1 && length(a) > 1 && substr(r, 1, 1) == substr(a, 1, 1)) {
    r = substr(r, 2); a = substr(a, 2); p++ }
  $2 = p; $4 = r; $5 = a }
{ print }"""

# A row whose REF and ALT are both longer than one letter may share letters that trimming would remove.
PADDED = "(length(ref) > 1 AND length(alt) > 1)"


def split_command(vcf: str, fasta: Path | None, *, old_tag: str = "", sort_in: Path | None = None) -> str:
    """Shell pipeline writing `vcf` (a path, or '-' for stdin) as uncompressed BCF, one allele per record, each in
    its shortest left-aligned form. `sort_in`: scratch folder for sorting, for readers that need records in order
    (trimming and left-aligning move positions)."""
    src = "-" if vcf == "-" else shlex.quote(vcf)
    tag = f" --old-rec-tag {old_tag}" if old_tag else ""
    if fasta:
        # -c w: a REF that disagrees with the reference is left as it is, and logged, rather than stopping the run
        cmd = f"bcftools norm -m -any -f {shlex.quote(str(fasta))} -c w{tag} --threads 2 -Ou {src}"
    else:
        cmd = (f"bcftools norm -m -any{tag} --threads 2 -Ov {src} | awk {shlex.quote(AWK_TRIM)} | "
               "bcftools view -Ou")
    return cmd + (f" | bcftools sort -T {shlex.quote(str(sort_in / 'sort'))} -Ou" if sort_in else "")


def trimmed_sql(source: str) -> str:
    """The same trimming for a DuckDB relation with pos, ref and alt columns; its other columns pass through."""
    shared = "len(list_filter(range(1, least(length(ref), length(alt))), i -> {f}(ref, i) = {f}(alt, i)))"
    tail = f"SELECT *, {shared.format(f='right')} AS _s FROM {source}"
    cut = ("SELECT * EXCLUDE (_s) REPLACE (left(ref, length(ref) - _s) AS ref, left(alt, length(alt) - _s) AS alt) "
           f"FROM ({tail})")
    head = f"SELECT *, {shared.format(f='left')} AS _p FROM ({cut})"
    return ("(SELECT * EXCLUDE (_p) REPLACE ((pos + _p)::INTEGER AS pos, substr(ref, _p + 1) AS ref, "
            f"substr(alt, _p + 1) AS alt) FROM ({head}))")


def padded_rows(table: Path | str) -> str:
    """The rows of a per-allele table written with a shared, padded REF, trimmed: one row per change. Join it beside
    the table itself (`coalesce(t.af, padded.af)`), which is cheaper than rewriting every row."""
    return ("(SELECT chrom, pos, ref, alt, max(COLUMNS(* EXCLUDE (chrom, pos, ref, alt))) "
            f"FROM {trimmed_sql(f'''(SELECT * FROM '{table}' WHERE {PADDED})''')} GROUP BY chrom, pos, ref, alt)")
