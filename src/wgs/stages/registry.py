"""Ordered list of pipeline stages. Each stage skips itself (with a reason) when its inputs are absent."""

from __future__ import annotations

from . import (
               ancestry,
               annotate,
               benchmark,
               coverage,
               genotypes,
               pgs,
               pgx,
               phase,
               publish,
               qc,
               reads,
               recount,
               reference,
               secondcall,
               special,
               traits,
               variants,
)

STAGES = [
    reference.STAGE,   # first: the variant store is left-aligned against it (ADR-033)
    variants.STAGE,
    genotypes.STAGE,
    reads.FASTQ,
    reads.ALIGNMENT,
    coverage.STAGE,
    reference.FULL,
    qc.STAGE,
    annotate.STAGE,
    pgx.CYRIUS,
    pgx.HLA,
    pgx.PGX,
    traits.STAGE,
    pgs.STAGE,
    ancestry.STAGE,
    special.STAGE,
    recount.STAGE,
    benchmark.STAGE,
    secondcall.STAGE,
    phase.STAGE,
    publish.STAGE,
]
