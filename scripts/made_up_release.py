"""Write a small, entirely made-up release that has every table and document the dashboard knows.

The public demo lacks whatever needs sequencing reads, so this is how to see (and test) those pages without anyone's
genome. Gene symbols starting with FAKE, conditions and numbers are invented; nothing here is a real result.

    python scripts/made_up_release.py OUT [--sex XY|XX] [--bare]
    WGS_RELEASES=OUT npm run dev        # in viewer/

--bare leaves out everything that needs reads or scoring, like the demo.
"""

from __future__ import annotations

import argparse
import json
import random
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

RID = "2026-01-01_000000"
SRC = json.dumps([{"source": "clinvar", "version": "made-up", "record": "0", "url": "https://example.org/"}])
CHROMS = [str(i) for i in range(1, 23)] + ["X", "Y", "MT"]
GRADED = {
    "evidence_level": "Moderate",
    "evidence_reasons": ["Made-up reason"],
    "call_level": "High",
    "call_reasons": ["Made-up depth of 34 reads"],
    "overall": "Moderate",
}
QUOTE = json.dumps([{"quote": "A made-up sentence.", "url": "https://example.org/", "source": "Made-up 2020"}])


def claim(cid: str, section: str, group: str, gene: str, chrom: str, pos: int, **kw) -> dict:
    row = {
        "claim_id": f"variant:{cid}",
        "section": section,
        "group": group,
        "kind": "variant",
        "category": "pathogenic",
        "category_label": "Pathogenic",
        "subject": gene,
        "gene": gene,
        "rsid": None,
        "chrom": chrom,
        "pos": pos,
        "ref": "A",
        "alt": "G",
        "genotype": "A/G",
        "copies": 1,
        "zygosity": "het",
        "consequence": "missense",
        "impact": "MODERATE",
        "aa_change": "10A>10G",
        "conditions": f"Made-up condition of {gene}",
        "conditions_detail": "[]",
        "statement": f"Made-up statement about {gene}. You carry one copy.",
        "clinvar_significance": "Pathogenic",
        "clinvar_stars": 2,
        "gene_validity": "Definitive",
        "inheritance": "AD",
        "role": "possible",
        "role_reason": "Made-up reason",
        "condition_roles": "[]",
        "submitters": "[]",
        "acmg_sf": None,
        "acmg_reportable": False,
        "actionability": None,
        "am_score": None,
        "revel": None,
        "loeuf": None,
        "af_1kg": 0.0001,
        "af_1kg_eur": 0.0001,
        "gnomad_popmax_af": 0.0002,
        "gnomad_filtered": False,
        "alt_is_major": False,
        "sensitive": False,
        "sources": SRC,
        "recount": None,
        "recount_status": "confirmed",
        **GRADED,
    }
    return row | kw


def tables(sex: str) -> dict[str, list[dict]]:
    r = random.Random(1)
    genes = [
        ("FAKEACT", "17", 41_000_000),
        ("FAKECNV", "2", 47_000_000),
        ("FAKEPHASE", "7", 117_000_000),
        ("FAKEREP", "4", 3_000_000),
        ("FAKECAR", "11", 5_000_000),
        ("FAKERISK", "9", 22_000_000),
        ("FAKEXG", "X", 100_000_000),
        ("FAKEMT", "MT", 1_555),
        ("FAKEPRED", "1", 200_000_000),
        ("FAKEDRUG", "10", 96_000_000),
        ("FAKETWIN", "5", 70_000_000),
        ("FAKEPLAIN", "13", 32_000_000),
        ("CYP2D6", "22", 42_520_000),
        ("FAKETRAIT", "15", 28_000_000),
        ("FAKEBRAIN", "3", 9_000_000),
    ]
    where = {g: (c, p) for g, c, p in genes}
    at = lambda g: where[g]  # noqa: E731
    claims = [
        claim("act", "health", "monogenic", "FAKEACT", *at("FAKEACT"), sensitive=True, acmg_sf=1, acmg_reportable=True),
        claim(
            "cnv",
            "health",
            "monogenic",
            "FAKECNV",
            *at("FAKECNV"),
            sensitive=True,
            kind="cnv",
            rsid=None,
            conditions="A made-up deletion condition",
        ),
        claim(
            "risk", "health", "risk", "FAKERISK", *at("FAKERISK"), category="risk_factor", category_label="Risk factor"
        ),
        claim(
            "unc",
            "health",
            "uncertain",
            "FAKEPHASE",
            *at("FAKEPHASE"),
            sensitive=True,
            category="conflicting",
            category_label="Conflicting",
            overall="Limited",
        ),
        claim(
            "pred",
            "health",
            "predicted",
            "FAKEPRED",
            *at("FAKEPRED"),
            sensitive=True,
            category="predicted",
            category_label="Predicted damaging",
            overall="Limited",
            am_score=0.9,
            revel=0.8,
            loeuf=0.2,
        ),
        claim("car", "carrier", "carrier", "FAKECAR", *at("FAKECAR"), sensitive=True, inheritance="AR", role="carrier"),
        claim(
            "x",
            "health",
            "risk",
            "FAKEXG",
            *at("FAKEXG"),
            category="risk_factor",
            category_label="Risk factor",
            zygosity="hom" if sex == "XY" else "het",
            copies=1,
        ),
        claim(
            "mt",
            "health",
            "risk",
            "FAKEMT",
            *at("FAKEMT"),
            category="risk_factor",
            category_label="Risk factor",
            zygosity="hom",
            copies=1,
        ),
        claim(
            "drug",
            "pgx",
            "drug_response",
            "FAKEDRUG",
            *at("FAKEDRUG"),
            category="drug_response",
            category_label="Drug response",
        ),
        claim(
            "assoc",
            "traits",
            "association",
            "FAKETRAIT",
            *at("FAKETRAIT"),
            category="association",
            category_label="Association",
            overall="Limited",
        ),
    ]
    variants, annotations = [], []
    for i in range(400):
        c = CHROMS[i * len(CHROMS) // 400]
        v = {
            "chrom": c,
            "chrom_order": CHROMS.index(c),
            "pos": 100 + i * 40 if c == "MT" else 1_000_000 + i * 90_000,
            "rsid": None,
            "ref": "A",
            "alt": "G",
            "vtype": "SNV",
            "gt": "0/1",
            "zygosity": "het",
            "gq": 50,
            "dp": 34,
            "ad_ref": 17,
            "ad_alt": 17,
            "vaf": 0.5,
            "filter": "PASS",
            "multiallelic": False,
        }
        variants.append(v)
        annotations.append(
            v
            | {
                "gene": "FAKEPLAIN" if i % 9 == 0 else None,
                "genes": [],
                "consequence": "intron",
                "impact": "MODIFIER",
                "aa_change": None,
                "af_1kg": None if i % 5 == 0 else r.random(),
                "clinvar_class": None,
                "clinvar_stars": None,
                "clinvar_significance": None,
            }
        )
    phen = [
        ("FAKEDRUG", "*1/*2", "Intermediate Metabolizer", "intermediate"),
        ("CYP2D6", "*1/*1", "Normal Metabolizer", "normal"),
    ]
    pgx = [
        {
            "gene": g,
            "diplotype": d,
            "phenotype": p,
            "phenotype_class": k,
            "activity_score": "1.0",
            "call_source": "Made up",
            "allele1": "*1",
            "allele2": "*2",
            "allele1_function": "Normal function",
            "allele2_function": "No function",
            "positions_total": 10,
            "positions_missing": 0,
            "positions_variant": 1,
            "missing_rsids": [],
            "messages": [],
            "variants_of_interest": "[]",
            "related_drugs": ["fakedrug"],
            "outside_detail": json.dumps({"total_cn": 4, "warnings": []}),
            **GRADED,
        }
        for g, d, p, k in phen
    ]
    studies = json.dumps(
        [{"first_author": "Made-up", "published": "2020-01-01", "percentile": 71, "pgs_ids": ["PGS0"]}]
    )
    risk = json.dumps({"status": "not_established", "reason": "this is made-up data"})
    pgs_t = [
        {
            "trait_id": f"T{i}",
            "section": s,
            "label": f"Made-up {s or 'browse'} trait",
            "featured": s != "",
            "percentile": 71.0,
            "low": 60.0,
            "high": 80.0,
            "agreement": "single",
            "agreement_text": "One score",
            "n_scored": 1,
            "n_scores": 1,
            "n_studies": 1,
            "sex": None,
            "studies": studies,
            "compared_with": "EUR",
            "best_pgs_id": "PGS0",
            "risk_pgs_id": None,
            "abs_risk": risk,
            "trait_description": None,
            "overall": "Limited",
            "trait_url": None,
        }
        for i, s in enumerate(["health", "traits", "brain", ""])
    ]
    pgs_s = [
        {
            "pgs_id": f"PGS{i}",
            "trait_group": t["trait_id"],
            "label": t["label"],
            "trait_reported": t["label"],
            "percentile": 71.0,
            "passed": True,
            "compared_with": "EUR",
            "independent_pubs": 1,
            "independent_n": 1000,
            "evaluated_n": 1,
            "rank_in_trait": 1,
            "abs_risk": risk,
            "eval_effect": "made-up effect",
            "match_rate": 0.99,
            "call_confidence": "High",
            "name": f"Made-up score {i}",
            "matched": 990,
            "total": 1000,
            "evidence_level": "Limited",
            "evidence_reasons": ["Made-up reason"],
            "call_reasons": ["Made-up reason"],
            "overall": "Limited",
            "first_author": "Made-up",
            "section": t["section"],
        }
        for i, t in enumerate(pgs_t)
    ]
    sup = ["AFR", "AMR", "EAS", "EUR", "SAS"]
    pca = [
        {
            "iid": f"FAKE{i}",
            "you": False,
            "superpop": sup[i % 5],
            "population": f"P{i % 5}",
            **{f"pc{k}": r.gauss(i % 5 * (k % 3), 0.4) for k in range(1, 11)},
        }
        for i in range(150)
    ]
    you = {"iid": "self", "you": True, "superpop": None, "population": None, **{f"pc{k}": 1.0 for k in range(1, 11)}}
    hap = {
        "quality": 0.95,
        "tool": "made-up tool",
        "tree": "made-up tree",
        "input": "reads",
        "path": "[]",
        "found": json.dumps(["A1G"]),
        "missing": "[]",
        "alternatives": "[]",
        "url": "https://example.org/",
        **GRADED,
    }
    recount = [
        {
            "key": f"k{i}",
            "source": s,
            "gene": "FAKERISK",
            "rsid": None,
            "chrom": "9",
            "pos": 22_000_000 + i,
            "ref": "A",
            "alt": "G",
            "ref_reads": 17,
            "alt_reads": 16,
            "low_mapq_reads": 0,
            "expected": 1,
            "observed": 1,
            "status": st,
            "clear": True,
            "flags": [],
            "note": None,
            "difficult": [],
        }
        for i, (s, st) in enumerate([("claim", "confirmed"), ("claim", "unclear"), ("pgx", "confirmed")])
    ]
    # the same position as a hidden finding, with a verdict that puts it on the data-quality page
    c, p = at("FAKEACT")
    recount.append(recount[1] | {"key": "k-act", "gene": "FAKEACT", "chrom": c, "pos": p})
    out = {
        "claims": claims,
        "variants": variants,
        "annotations": annotations,
        "pgx_genes": pgx,
        "genes": [
            {
                "symbol": g,
                "gene_id": g,
                "chrom": c,
                "start": p,
                "end": p + 40_000,
                "strand": "+",
                "biotype": "protein_coding",
                "description": f"made-up gene {g}",
            }
            for g, c, p in genes
        ],
        "gene_about": [
            {
                "gene": "FAKEDRUG",
                "name": "made-up gene",
                "medlineplus_text": "Made-up text.",
                "medlineplus_url": "https://example.org/",
                "medlineplus_reviewed": "2020",
                "ncbi_summary": None,
                "ncbi_summary_source": None,
                "ncbi_url": None,
            }
        ],
        "pgx_drugs": [
            {
                "drug": "fakedrug",
                "source": s,
                "matched": True,
                "tier": t,
                "genes": ["FAKEDRUG"],
                "phenotypes": ["Intermediate Metabolizer"],
                "recommendation": "<p>Made-up advice.</p>",
                "implications": ["Made-up"],
                "classification": "Strong",
                "population": "general",
                "messages": [],
                "url": "https://example.org/",
                **GRADED,
            }
            for s, t in (("CPIC", "change"), ("DPWG", "standard"))
        ],
        "callable": [{"chrom": c, "start": 0, "end": 200_000_000, "state": "CALLABLE"} for c in CHROMS],
        "acmg_genes": [
            {
                "gene": g,
                "category": k,
                "conditions": "Made-up condition",
                "inheritance": "AD",
                "report": "All P and LP",
                "gene_bp": 40_000,
                "callable_fraction": 0.99,
            }
            for g, k in (("FAKEACT", "Cancer"), ("FAKECNV", "Cardiovascular"), ("FAKEPLAIN", "Cancer"))
        ],
        "trait_snps": [
            {
                "rsid": "rs0",
                "label": "Made-up trait",
                "section": "traits",
                "gene": "FAKETRAIT",
                "chrom": "15",
                "body_system": "Made-up",
                "genotype": "G/G",
                "effect_allele": "G",
                "effect_copies": 2,
                "ref": "A",
                "effect_af": 0.2,
                "genotype_share": 0.1,
                "genotype_share_eur": 0.2,
                "publications": 3,
                "effect_text": "Each copy of G does something made up",
                "pmid": "0",
                "study": None,
                "ci_text": None,
                "pos": 28_000_000,
                "first_author": "Made-up",
                "published": "2020",
                "trait_reported": "made-up",
                "sample": "1,000 made-up people",
                "call_confidence": "High",
                **GRADED,
            }
        ],
        "brain_variants": [
            {
                "chrom": "3",
                "pos": 9_000_000,
                "ref": "A",
                "alt": "G",
                "rsid": None,
                "gene": "FAKEBRAIN",
                "zygosity": "het",
                "consequence": "missense",
                "aa_change": None,
                "sfari_score": 1,
                "syndromic": False,
                "category": "Made-up",
                "reports": 2,
                "flagged": True,
                "revel": 0.8,
                "gnomad_popmax_af": 0.0001,
                "gnomad_filtered": False,
                "af_1kg": None,
                "am_score": None,
                "loeuf": 0.2,
                "sources": SRC,
                "evidence_level": "Limited",
                "evidence_reasons": ["Made-up"],
            },
            {
                "chrom": "1",
                "pos": 200_000_000,
                "ref": "A",
                "alt": "G",
                "rsid": None,
                "gene": "FAKEPRED",
                "zygosity": "het",
                "consequence": "missense",
                "aa_change": None,
                "sfari_score": 1,
                "syndromic": False,
                "category": "Made-up",
                "reports": 2,
                "flagged": True,
                "revel": 0.8,
                "gnomad_popmax_af": 0.0001,
                "gnomad_filtered": False,
                "af_1kg": None,
                "am_score": None,
                "loeuf": 0.2,
                "sources": SRC,
                "evidence_level": "Limited",
                "evidence_reasons": ["Made-up"],
            },
        ],
        "repeats": [
            {
                "locus_id": f"FAKE_{g}",
                "gene": g,
                "disease": f"Made-up repeat disease of {g}",
                "motif": "CAG",
                "status": st,
                "sensitive": sens,
                "clinical_estimate": "40",
                "alleles": "40",
                "vcf_agrees": False,
                "confidence_interval": "38-42",
                "benign_max": 26,
                "pathogenic_min": 40,
                "url": "https://example.org/",
                **GRADED,
            }
            for g, st, sens in (
                ("FAKEREP", "disease_range", True),
                ("FAKERISK", "typical", False),
                ("FAKEPLAIN", "not_readable", False),
            )
        ],
        "hla_associations": [
            {
                "association_id": "h1",
                "condition": "Made-up HLA condition",
                "direction": "risk",
                "kind": "association",
                "notable": True,
                "statement": "You carry a made-up HLA type",
                "markers": "FAKE*01",
                "carried": True,
                "quotes": QUOTE,
                **GRADED,
            }
        ],
        "blood_group": [
            {"system": s, "result": v, "statement": f"Made-up {s} result", "quotes": QUOTE, **GRADED}
            for s, v in (("ABO", "O"), ("RhD", "RhD-positive"))
        ],
        "special_genes": [
            {
                "gene": "FAKETWIN",
                "condition": "Made-up condition",
                "status": "carrier",
                "statement": "Made-up statement",
                "next_step": "a made-up test",
                "tool": "made-up tool",
                "sources": SRC,
                **GRADED,
            }
        ],
        "cnv_genes": [
            {"gene": g, "exons": 10, "extreme_gc_exons": 1, "low_mappability_exons": 0, "status": "checked"}
            for g in ("FAKEACT", "FAKECNV", "FAKEPLAIN")
        ],
        "cnv_events": [
            {
                "event_id": "e1",
                "genes": ["FAKECNV"],
                "exons": ["2"],
                "chrom": "2",
                "start": 47_000_000,
                "end": 47_002_000,
                "svtype": "DEL",
                "status": "possible_exon_deletion",
                "delly": True,
                "pe": 9,
                "sr": 4,
                "mean_ratio": 0.5,
                "gnomad": None,
                **GRADED,
            }
        ],
        "phasing": [
            {
                "gene": g,
                "section": s,
                "a_pos": p,
                "b_pos": p + 90,
                "a_label": f"{g} change 1",
                "a_ref_table": t,
                "b_label": f"{g} change 2",
                "distance": 90,
                "relation": "different_copies",
                "a_ref_key": k,
                "b_ref_table": t,
                "b_ref_key": k,
            }
            for g, s, p, t, k in (
                ("FAKEPHASE", "health", 117_000_000, "claims", "variant:unc"),
                ("FAKEDRUG", "pgx", 96_000_000, "pgx_genes", "FAKEDRUG"),
            )
        ],
        "pgs_traits": pgs_t,
        "pgs_scores": pgs_s,
        "pgs_genotype_qc": [
            {
                "kind": "snv",
                "band": 6,
                "panel_af_band": ">99%",
                "sites": 1000,
                "hom_ref_pct": 0.1,
                "het_pct": 1.0,
                "hom_alt_pct": 98.0,
                "missing_pct": 0.9,
                "your_af": 0.99,
                "panel_af": 0.99,
            }
        ],
        "ancestry_components": [
            {
                "superpop": s,
                "share": 0.9 if s == "EUR" else 0.025,
                "noise_floor": 0.03,
                "detected": s == "EUR",
                **GRADED,
            }
            for s in sup
        ],
        "ancestry_populations": [
            {
                "code": f"P{i}",
                "name": f"Made-up {i}",
                "description": f"Made-up population {i}",
                "neighbours": 5 - i,
                "loo_recall": 0.6,
                "confused_with": "{}",
                "samples": 100,
                "in_nearest_group": i == 0,
                "panel": "1000 Genomes",
                "url": None,
            }
            for i in range(5)
        ],
        "ancestry_pca": [*pca, you],
        "ancestry_region_pca": [*pca[:60], you],
        "haplogroups": [{"line": "maternal", "haplogroup": "FAKE-M1", **hap}]
        + ([{"line": "paternal", "haplogroup": "FAKE-P1", **hap}] if sex == "XY" else []),
        "coverage_bins": [
            {"chrom": c, "chrom_order": i, "start": s * 1_000_000, "depth": r.gauss(34, 3)}
            for i, c in enumerate(CHROMS[:22])
            for s in range(0, 40, 4)
        ],
        "recount": recount,
        "second_caller": [
            {
                "chrom": "1",
                "pos": 5,
                "ref": "A",
                "alt": "G",
                "gene": "FAKEPLAIN",
                "ref_reads": 10,
                "alt_reads": 11,
                "low_mapq_reads": 0,
                "verdict": "reads_support",
                "population": "rare",
                "gnomad_af": 0.001,
                "af_1kg": None,
                "vcf_filter": "NoCall",
                "vcf_pass_nearby": None,
                "clinvar_significance": None,
                "difficult": [],
            },
            {
                "chrom": "1",
                "pos": 6,
                "ref": "A",
                "alt": "G",
                "gene": "FAKELEAD",
                "ref_reads": 10,
                "alt_reads": 11,
                "low_mapq_reads": 0,
                "verdict": "reads_support",
                "population": "rare",
                "gnomad_af": 0.001,
                "af_1kg": None,
                "vcf_filter": "NoCall",
                "vcf_pass_nearby": None,
                "clinvar_significance": "Pathogenic",
                "difficult": [],
            },
        ],
    }
    out["highlights"] = highlights(out)
    return out


def highlights(t: dict[str, list[dict]]) -> list[dict]:
    picked = [
        ("monogenic", "Single-gene finding", "health", "FAKEACT", "claims", "variant:act", True),
        ("cnv", "Deletion or duplication", "health", "FAKECNV", "cnv_events", "e1", True),
        ("repeat", "Repeat expansion", "health", "FAKEREP", "repeats", "FAKE_FAKEREP", True),
        ("special", "Hard-to-read gene", "carrier", "FAKETWIN", "special_genes", "FAKETWIN", False),
        ("carrier", "Carrier status", "carrier", "FAKECAR", "claims", "variant:car", True),
        ("pgx", "Medicine gene", "pgx", "FAKEDRUG", "pgx_genes", "FAKEDRUG", False),
        ("trait", "Trait", "traits", "Made-up trait", "trait_snps", "rs0", False),
    ]
    return [
        {
            "rank": i + 1,
            "highlight_id": f"h{i}",
            "kind": k,
            "kind_label": kl,
            "section": s,
            "title": g,
            "statement": f"Made-up statement about {g}",
            "notable_because": "Made-up rule",
            "overall": "Moderate",
            "evidence_level": "Moderate",
            "call_level": "High",
            "ref_table": tb,
            "ref_key": key,
            "sensitive": sens,
            "extra": None,
            "sources": SRC,
        }
        for i, (k, kl, s, g, tb, key, sens) in enumerate(picked)
    ]


def documents(sex: str) -> dict[str, dict | list]:
    xy = sex == "XY"
    per = [{"chrom": c, "snv": 1000, "indel": 100, "het": 600, "hom": 500} for c in CHROMS if xy or c != "Y"]
    hist = {
        "het_vaf": [[x / 10, 100 - abs(x - 5) * 15] for x in range(1, 10)],
        "depth": [[x, 50] for x in range(10, 60, 5)],
        "gq": [[x, x * 3] for x in range(20, 60)],
        "indel_length": [[x, 100 - abs(x) * 5] for x in range(-12, 13)],
        "substitutions": [["A>G", 200], ["A>C", 100], ["C>T", 210]],
    }
    metrics = {
        "snv_count": 3_900_000,
        "indel_count": 800_000,
        "insertion_count": 400_000,
        "deletion_count": 400_000,
        "titv": 2.05,
        "het_hom_ratio": 1.6,
        "autosomal_mean_depth": 34.0,
    }
    fastq = {
        "q30_pct": 92.0,
        "gc_pct": 41.0,
        "mean_quality_by_cycle": [36.0] * 150,
        "platform_guess": "made-up",
        "flowcell": "MADEUP",
    }
    qc = {
        "sample": "MADE-UP",
        "metrics": metrics,
        "assessment": [
            {"metric": "titv", "value": 2.05, "low": 1.95, "high": 2.15, "status": "pass", "explanation": ""}
        ],
        "inferred_sex": {
            "call": sex,
            "x_ratio": 0.5 if xy else 1.0,
            "y_ratio": 0.5 if xy else 0.0,
            "chrX_nonpar_het_fraction": 0.01 if xy else 0.6,
            "chrY_pass_snvs": 9000 if xy else 0,
        },
        "sections": {
            "vcf": metrics | {"per_chrom": per, "hist": hist, "records_by_filter": {"PASS": 4_700_000}},
            "reference": {"origin": "made up", "reads_decoded": 1000, "contigs": 25, "vcf_ref_mismatches": 0},
            "concordance": {
                "concordance_pct": 99.99,
                "compared": 1000,
                "concordant_variant": 400,
                "concordant_reference": 599,
                "discordant": 1,
                "unverifiable": 3,
            },
        },
    }
    return {
        "qc": qc,
        "coverage": {
            "autosomal_mean_depth": 34.0,
            "fraction_at_least": {"1": 0.99, "10": 0.98, "20": 0.95, "30": 0.7},
            "callable_fraction": 0.95,
            "mt_mean_depth": 3000,
            "per_chrom": {c: {"mean": 34.0} for c in CHROMS if xy or c != "Y"},
        },
        "alignment_stats": {
            "region": "chr20",
            "reads": 1_000_000,
            "mapped_pct": 99.9,
            "properly_paired_pct": 98.0,
            "duplicate_pct": 3.0,
            "mapq0_pct": 2.0,
            "insert_size_mean": 350.0,
            "insert_size_sd": 70.0,
            "insert_size_hist": [[x, 100] for x in range(100, 700, 50)],
        },
        "fastq_stats": {"sampled_reads_per_file": 1000, "files": {"R1": fastq, "R2": fastq}},
        "reference_full": {"reads_decoded": 1_000_000, "md5_mismatches": 0},
        "inventory": {"files": [{"kind": "vcf", "name": "made-up.vcf.gz", "size": 1000, "folder": "input"}]},
        "sections": [],
        "annotate": {"alleles": 400, "high_impact": 0, "in_clinvar": 10, "claims": 10},
        "checks": {
            "counts": {"pass": 1, "fail": 0, "error": 0, "skipped": 0},
            "checks": [
                {"id": "x", "title": "A made-up check", "why": "made up", "status": "pass", "count": 0, "examples": []}
            ],
        },
        "secondcall": {
            "matched": 100,
            "only_bcftools": 2,
            "only_vcf": 2,
            "only_vcf_by_kind": {"indel": 1},
            "verdicts": {"reads_support": 2},
            "population": {"reads_support": {"rare": 2}},
            "clinvar_pathogenic": 1,
        },
        "knowledge": {
            "evidence_model": "5",
            "sources": {
                "clinvar": {
                    "title": "ClinVar",
                    "version": "made-up",
                    "description": "Made up",
                    "homepage": "https://example.org/",
                    "cadence": "weekly",
                    "licence": "none",
                }
            },
        },
        "changes": changes(),
        "genome_stats": {
            "caveat": "Made-up numbers.",
            "rows": [
                {
                    "id": "snv",
                    "label": "Made-up count",
                    "value": 3_900_000,
                    "typical": "3.5 to 4.5 million",
                    "in_range": True,
                    "homozygous": None,
                    "definition": "made up",
                    "quote": "A made-up sentence.",
                    "source": {"url": "https://example.org/", "source": "Made-up 2020"},
                }
            ],
        },
        "ancestry": {
            "main": "EUR",
            "zoom_pcs": [3, 4],
            "method": {"pca_variants": 1000},
            "nearest": {
                "group": ["P0"],
                "overall": "Limited",
                "evidence_reasons": ["Made-up reason"],
                "positions": 1000,
                "pcs": 4,
            },
        },
    }


NEEDS_MORE = {
    "tables": [
        "repeats",
        "hla_associations",
        "blood_group",
        "special_genes",
        "cnv_genes",
        "cnv_events",
        "phasing",
        "pgs_traits",
        "pgs_scores",
        "pgs_genotype_qc",
        "ancestry_components",
        "ancestry_populations",
        "ancestry_pca",
        "ancestry_region_pca",
        "haplogroups",
        "coverage_bins",
        "recount",
        "second_caller",
    ],
    "documents": [
        "coverage",
        "alignment_stats",
        "fastq_stats",
        "reference_full",
        "secondcall",
        "genome_stats",
        "ancestry",
    ],
}


def changes() -> dict:
    """Every kind of change the page can show. The sensitive ones point at findings that are hidden elsewhere, and two
    of the reclassified variants belong to them without saying so, as in a real release."""

    def moved(cid: str, gene: str, sensitive: bool = False, **kw) -> dict:
        return {
            "claim_id": f"variant:{cid}",
            "section": "health",
            "subject": gene,
            "gene": gene,
            "rsid": None,
            "chrom": "9",
            "pos": 7_000_000,
            "category_label": "Pathogenic",
            "overall": "Moderate",
            "statement": f"A made-up statement about {gene}.",
            "sensitive": sensitive,
            "why": ["clinvar"],
        } | kw

    def variant(chrom: str, pos: int, gene: str, old: str, new: str) -> dict:
        return {
            "chrom": chrom,
            "pos": pos,
            "ref": "A",
            "alt": "G",
            "rsid": None,
            "gene": gene,
            "old_class": old,
            "new_class": new,
            "old_stars": 1,
            "new_stars": 2,
            "clinvar_id": 1,
        }

    grades = {"overall": ["Limited", "Moderate"], "category": ["conflicting", "pathogenic"]}
    reworded = {"statement": ["Old made-up words.", "New made-up words."]}
    items = [
        variant("17", 41_000_000, "FAKEACT", "conflicting", "pathogenic"),
        variant("7", 5_000_000, "FAKEGONE", "pathogenic", "benign"),
        variant("9", 7_000_000, "FAKEOPEN", "uncertain", "benign"),
    ]
    status = {"kind": "changed", "fields": {"status": ["typical", "made_up"]}, "why": []}
    return {
        "schema": 2,
        "previous": "2025-12-01_000000",
        "first": False,
        "knowledge": {"clinvar": ["2025-12-01", "made-up"]},
        "evidence_model": ["4", "5"],
        "claims": {
            "counts": {"added": 1, "removed": 1, "regraded": 2, "changed": 3},
            "added": [moved("new", "FAKENEW", overall="Limited")],
            "removed": [moved("7-5000000-A-G:clinvar", "FAKEGONE", True)],
            "changed": [
                moved("act", "FAKEACT", True, kind="regraded", fields=grades),
                moved("open", "FAKEOPEN", kind="regraded", fields=grades | reworded),
                moved("words", "FAKEWORD", kind="reworded", fields=reworded),
            ],
        },
        "results": {
            "count": 2,
            "items": [
                {"key": "FAKE_FAKEREP", "name": "FAKEREP", "label": "Repeat expansion", "sensitive": True} | status,
                {"key": "FAKEDRUG", "name": "FAKEDRUG", "label": "Medicine gene", "sensitive": False} | status,
            ],
        },
        "reclassified": {
            "count": len(items),
            "review_changed": 1,
            "detail_changed": 2,
            "items": items,
            "by_change": [{"old": i["old_class"], "new": i["new_class"], "n": 1} for i in items],
        },
    }


def findings() -> dict:
    """Claude's findings, which sit beside the releases (`wgs findings`)."""
    cite = {"t": "cite", "ref": "highlights:h5"}
    gone = {"t": "cite", "ref": "claims:gone"}
    text = {"t": "t", "v": "A made-up point about a made-up gene. "}
    return {
        "author": "Made-up author",
        "written": "2026-01-01",
        "checked_against": RID,
        "stale": True,
        "problems": ["A made-up problem"],
        "blocks": [
            {"type": "h", "text": "Health and care"},
            {"type": "p", "segments": [text]},
            {"type": "ul", "items": [[{"t": "b", "v": "First. "}, text, cite], [text, gone]]},
            {"type": "h", "text": "Findings log"},
            {"type": "p", "segments": [{"t": "i", "v": "Made-up entry"}]},
        ],
        "citations": [
            {
                "ref": "highlights:h5",
                "found": True,
                "changed": True,
                "page": "highlights",
                "table": "highlights",
                "key": "h5",
                "title": "FAKEDRUG",
                "overall": "Moderate",
            },
            {"ref": "claims:gone", "found": False},
        ],
    }


def write(out: Path, sex: str = "XY", bare: bool = False) -> Path:
    (out / "objects").mkdir(parents=True, exist_ok=True)
    (out / RID).mkdir(exist_ok=True)
    manifest = {
        "schema": 1,
        "id": RID,
        "sample": "MADE-UP",
        "created": "2026-01-01T00:00:00Z",
        "digest": "made-up",
        "previous": None,
        "pipeline_version": "0.0.0",
        "tables": {},
        "documents": {},
        "knowledge": {"versions": {"acmg_sf": "made-up"}, "evidence_model": "5"},
    }
    for name, rows in tables(sex).items():
        if bare and name in NEEDS_MORE["tables"]:
            continue
        path = f"objects/{name}-madeup.parquet"
        pq.write_table(pa.Table.from_pylist(rows), out / path)
        manifest["tables"][name] = {"path": path, "bytes": (out / path).stat().st_size, "sha256": "", "rows": len(rows)}
    for name, doc in documents(sex).items():
        if bare and name in NEEDS_MORE["documents"]:
            continue
        path = f"objects/{name}-madeup.json"
        (out / path).write_text(json.dumps(doc))
        manifest["documents"][name] = {"path": path, "bytes": (out / path).stat().st_size, "sha256": ""}
    (out / RID / "manifest.json").write_text(json.dumps(manifest, indent=1))
    index = {
        "schema": 1,
        "latest": RID,
        "releases": [
            {k: manifest[k] for k in ("id", "sample", "created", "digest", "previous")}
            | {"manifest": f"{RID}/manifest.json", "summary": "Made up"}
        ],
    }
    (out / "index.json").write_text(json.dumps(index))
    if not bare:
        (out / "findings.json").write_text(json.dumps(findings()))
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out", type=Path)
    ap.add_argument("--sex", choices=["XY", "XX"], default="XY")
    ap.add_argument("--bare", action="store_true", help="leave out what needs reads or scoring, like the demo")
    a = ap.parse_args()
    print(write(a.out, a.sex, a.bare))
