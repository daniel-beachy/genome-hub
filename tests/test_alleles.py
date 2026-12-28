"""Sites where your two copies differ from the reference in different ways (ADR-033). Everything here is made up."""

import json
import subprocess

import duckdb
import pandas as pd
import pytest

from wgs import alleles
from wgs.config import load_config
from wgs.discovery import discover
from wgs.knowledge import Built, Source, Store
from wgs.pipeline import Context, Stage, run_stage
from wgs.stages import annotate, pgs, recount, reference, variants

# Position:  1234567890 (tens per block). 101 on: GCATTGC AAAAAA TCAGC; the run of A at 108-113.
SEQ = "ACGTC" * 20 + "GCATTGC" + "AAAAAA" + "TCAGCCGT" + "ACGTC" * 20
HEADER = """##fileformat=VCFv4.2
##FILTER=<ID=PASS,Description="All filters passed">
##FORMAT=<ID=GT,Number=1,Type=String,Description="GT">
##FORMAT=<ID=GQ,Number=1,Type=Integer,Description="GQ">
##contig=<ID=chr1,length=LENGTH>
#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\tFORMAT\tSELF
""".replace("LENGTH", str(len(SEQ)))
ROWS = [
    ("chr1", 20, "C", "T", "0/1"),          # ordinary single-allele sites
    ("chr1", 30, "CA", "C", "1/1"),
    ("chr1", 103, "ATT", "A,AT", "1/2"),    # two deletions: the second is AT>A
    ("chr1", 106, "GC", "TC,G", "1/2"),     # one letter changed (G>T), and a deletion
    ("chr1", 115, "CAG", "CTG,TAG", "1/2"),  # A>T at 116 and C>T at 115
]
CLINVAR = [(1, 103, "AT", "A"), (1, 103, "ATT", "A"), (1, 106, "G", "T"), (1, 116, "A", "T"), (1, 20, "C", "T")]
KG = [("1", 103, "ATT", "AT", 0.25), ("1", 20, "C", "T", 0.5)]


class MadeUp(Source):
    licence = "none"

    def __init__(self, id_: str, name: str, sql: str):
        self.id, self.title, self.name, self.sql = id_, id_, name, sql

    def probe(self, pin=None):
        return []

    def build(self, upstream, scratch, out):
        duckdb.execute(f"COPY ({self.sql}) TO '{out / (self.name + '.parquet')}' (FORMAT parquet)")
        return Built(version="made-up", tables={self.name: out / f"{self.name}.parquet"}, upstream=[])


def _ref_in_header(rows):
    for _, pos, ref, _, _ in rows:
        assert SEQ[pos - 1:pos - 1 + len(ref)] == ref, f"the made-up reference has {SEQ[pos - 1:pos + 3]} at {pos}"


@pytest.fixture(params=[True, False], ids=["reference", "no reference"])
def ctx(tmp_path, request, monkeypatch):
    _ref_in_header(ROWS)
    data = tmp_path / "data"
    data.mkdir()
    vcf = data / "calls.vcf"
    vcf.write_text(HEADER + "".join(f"{c}\t{p}\t.\t{r}\t{a}\t50\tPASS\t.\tGT:GQ\t{g}:50\n" for c, p, r, a, g in ROWS))
    subprocess.run(["bgzip", "-f", str(vcf)], check=True)
    cfg = load_config(data=[str(data)], workspace=str(tmp_path / "ws"))
    ctx = Context(cfg=cfg, inv=discover(cfg), threads=2)
    fasta = None
    if request.param:
        fasta = tmp_path / "ref.fa"
        fasta.write_text(">chr1\n" + SEQ + "\n")
        subprocess.run(["samtools", "faidx", str(fasta)], check=True)
    monkeypatch.setattr(reference, "reference_fasta", lambda ctx: fasta)
    return ctx


def _store(ctx):
    values = ", ".join(str((str(c), p, r, a, "pathogenic")) for c, p, r, a in CLINVAR)
    st = Store(ctx.cfg)
    for src in (
        MadeUp("clinvar", "variants", f"""SELECT chrom, pos::INTEGER AS pos, ref, alt,
            100 + pos + length(ref) AS variation_id, 'Pathogenic' AS significance,
            cls AS sig_class, 2 AS stars, 'made up' AS review_status,
            'Made-up condition' AS conditions, false AS low_penetrance, NULL::VARCHAR AS conflicting_detail,
            NULL::VARCHAR AS rsid, ['FAKE1'] AS genes, NULL::VARCHAR[] AS molecular_consequences
            FROM (VALUES {values}) v(chrom, pos, ref, alt, cls)"""),
        MadeUp("1000genomes", "af", f"""SELECT chrom, pos::INTEGER AS pos, ref, alt, af::FLOAT AS af, af::FLOAT AS afr,
            af::FLOAT AS amr, af::FLOAT AS eas, af::FLOAT AS eur, af::FLOAT AS sas
            FROM (VALUES {", ".join(map(str, KG))}) v(chrom, pos, ref, alt, af)""")):
        out = st.root / src.id / "made-up"
        out.mkdir(parents=True)
        st.record(src, src.build([], out, out), out, keep=1)
    return st


def _variants(ctx):
    assert run_stage(ctx, variants.STAGE)["status"] == "ran"
    return duckdb.execute(f"""SELECT pos, ref, alt, vtype, gt, multiallelic, site_pos
        FROM '{variants.variants_parquet(ctx)}' ORDER BY pos, ref, alt""").fetchall()


def test_split_alleles_are_written_the_way_databases_write_them(ctx):
    rows = _variants(ctx)
    assert [r[:4] for r in rows] == [
        (20, "C", "T", "SNV"), (30, "CA", "C", "DEL"),
        (103, "AT", "A", "DEL"), (103, "ATT", "A", "DEL"),
        (106, "G", "T", "SNV"), (106, "GC", "G", "DEL"),
        (115, "C", "T", "SNV"), (116, "A", "T", "SNV")]
    # ordinary sites are untouched and not called multi-allelic
    assert [r[5] for r in rows] == [False, False, True, True, True, True, True, True]
    assert [r[6] for r in rows] == [20, 30, 103, 103, 106, 106, 115, 115]


def test_each_change_finds_its_clinvar_record_and_frequency(ctx):
    _store(ctx)
    _variants(ctx)
    assert run_stage(ctx, annotate.STAGE)["status"] == "ran"
    got = {(p, r, a): (c, af) for p, r, a, c, af in duckdb.execute(
        f"SELECT pos, ref, alt, clinvar_class, af_1kg FROM '{annotate.annotations_path(ctx)}'").fetchall()}
    assert len(got) == 8
    for _, pos, ref, alt in CLINVAR:
        assert got[pos, ref, alt][0] == "pathogenic", (pos, ref, alt)
    assert got[103, "AT", "A"][1] == pytest.approx(0.25)     # listed there as ATT>AT
    assert got[20, "C", "T"][1] == pytest.approx(0.5)
    claims = {r[0] for r in duckdb.execute(f"SELECT claim_id FROM '{annotate.claims_path(ctx)}'").fetchall()}
    assert {"variant:1-103-AT-A:clinvar", "variant:1-103-ATT-A:clinvar", "variant:1-106-G-T:clinvar",
            "variant:1-116-A-T:clinvar", "variant:1-20-C-T:clinvar"} == claims


def test_left_aligned_only_with_a_reference(ctx):
    rows = [("chr1", 112, "AA", "A", "0/1")]      # one A less in the run: the same as deleting the first
    vcf = variants.vcf_file(ctx)
    plain = vcf.with_suffix("")
    plain.write_text(HEADER + "".join(f"{c}\t{p}\t.\t{r}\t{a}\t50\tPASS\t.\tGT:GQ\t{g}:50\n" for c, p, r, a, g in rows))
    subprocess.run(["bgzip", "-f", str(plain)], check=True)
    got = _variants(ctx)
    fasta = reference.reference_fasta(ctx)
    assert got[0][:3] == ((107, "CA", "C") if fasta else (112, "AA", "A"))
    assert got[0][5] is False                     # moved, but not a multi-allelic site
    recorded = json.loads((variants.out_dir(ctx) / "spelling.json").read_text())["reference"]
    assert recorded == (str(fasta) if fasta else None)


def test_the_store_is_redone_once_there_is_a_reference(ctx, monkeypatch, tmp_path):
    _variants(ctx)
    assert run_stage(ctx, variants.STAGE)["status"] == "cached"
    if reference.reference_fasta(ctx):
        monkeypatch.setattr(reference, "reference_fasta", lambda ctx: None)
        assert run_stage(ctx, variants.STAGE)["status"] == "ran"


def test_reference_comes_before_the_variant_store():
    from wgs.stages.registry import STAGES

    names = [s.name for s in STAGES if isinstance(s, Stage)]
    assert names.index("reference") < names.index("variants") < names.index("annotate")


def test_trimming_in_sql_and_awk_agree():
    pairs = [("ATT", "AT"), ("CA", "TA"), ("CAG", "CTG"), ("AC", "GT"), ("ATAT", "AT"), ("AAAA", "AA"), ("A", "ATT"),
             ("GATC", "GATCATC"), ("C", "<DEL>"), ("CAG", "<DEL>")]
    want = [(10, "AT", "A"), (10, "C", "T"), (11, "A", "T"), (10, "AC", "GT"), (10, "ATA", "A"), (10, "AAA", "A"),
            (10, "A", "ATT"), (10, "G", "GATC"), (10, "C", "<DEL>"), (10, "CAG", "<DEL>")]
    lines = "".join(f"1\t10\t.\t{r}\t{a}\t.\n" for r, a in pairs)
    out = subprocess.run(["awk", alleles.AWK_TRIM], input=lines, capture_output=True, text=True, check=True).stdout
    assert [(int(f[1]), f[3], f[4]) for f in (ln.split("\t") for ln in out.splitlines())] == want
    values = ", ".join(f"({i}, 10, '{r}', '{a}')" for i, (r, a) in enumerate(pairs[:8]))
    rel = f"(VALUES {values}) v(i, pos, ref, alt)"
    assert duckdb.execute(f"SELECT pos, ref, alt FROM {alleles.trimmed_sql(rel)} ORDER BY i").fetchall() == want[:8]


def _frame(rows):
    return pd.DataFrame(rows, columns=["chrom", "pos", "ref", "alt", "gt", "multiallelic", "site_pos"])


def test_other_allele_counts_only_where_it_changes_the_same_letters():
    two_deletions = _frame([("1", 103, "AT", "A", "1/0", True, 103), ("1", 103, "ATT", "A", "0/1", True, 103)])
    assert recount._other_copies(two_deletions, "1", 103, "AT", "A") == 1
    # C>T at 115 leaves the A at 116 alone: that copy's reads show the reference there
    apart = _frame([("1", 115, "C", "T", "1/0", True, 115), ("1", 116, "A", "T", "0/1", True, 115)])
    assert recount._other_copies(apart, "1", 116, "A", "T") == 0
    # a deletion that takes the letter away shows neither
    gone = _frame([("1", 115, "CAG", "C", "1/0", True, 115), ("1", 116, "A", "T", "0/1", True, 115)])
    assert recount._other_copies(gone, "1", 116, "A", "T") == 1


def test_scores_match_a_panel_that_pads_its_sites(ctx, tmp_path):
    _variants(ctx)
    con = duckdb.connect()
    con.execute(f"""COPY (SELECT '1' AS chrom, 0 AS start, 300 AS "end", 'CALLABLE' AS state)
        TO '{tmp_path / 'c.parquet'}'""")
    con.execute("""CREATE TABLE sites AS SELECT * FROM (VALUES
        ('1', 20, 'plain', 'C', 'T'), ('1', 115, 'padded', 'CA', 'CT'),
        ('1', 40, 'none', 'C', 'A'), ('1', 106, 'snv', 'G', 'T')) v(chrom, pos, id, ref, alt)""")
    sql = pgs.genotype_sql("sites", variants.variants_parquet(ctx), tmp_path / "c.parquet")
    got = {r[2]: r for r in con.execute(sql).fetchall()}
    assert got["plain"][-1] == "0/1" and got["none"][-1] == "0/0"
    assert got["padded"] == ("1", 115, "padded", "CA", "CT", "0/1")   # written as the panel has it
    assert got["snv"][-1] in ("0/1", "./.")                          # never "no variant"
