// Where each graded result sits on the chromosomes, for the Overview's map. Every mark is a row some other page
// already shows, with its grade unchanged; nothing is worked out here except its place.
import type { Manifest } from './data';
import { query, useRelease, type Row } from './db';

// The medicine-gene classes that aren't normal, as src/wgs/highlights.py has them (ADR-025).
const NOT_NORMAL = ['poor', 'intermediate', 'decreased', 'increased', 'rapid', 'ultrarapid', 'positive', 'risk', 'deficien', 'variable', 'susceptib'];

export interface Mark {
  id: string; section: string; gene: string; label: string; text: string; chrom: string; pos: number;
  /** 1 = on one copy, 2 = on both; null for a result about a whole gene or place, which covers both copies. */
  copies: number | null;
  overall: string; sensitive: boolean; highlight: boolean; rank: number | null;
}

/** Results with a place. Medicine genes count only when their effect isn't normal (the highlights rule, ADR-025), so a
 *  confidently normal gene isn't drawn as a heavy mark. Polygenic scores, HLA types and ancestry have none, so they are never on the map. The Brain &
 *  mind variants are left out too: they can be the same variants Health hides until revealed. */
function branches(m: Manifest): string[] {
  const t = m.tables, out: string[] = [];
  if (t.claims) out.push(`SELECT claim_id AS id, 'claims' AS tbl, section, coalesce(gene, subject) AS gene, category_label AS label,
    statement AS txt, chrom, pos, CAST(copies AS INTEGER) AS copies, overall, coalesce(sensitive, false) AS sensitive
    FROM claims WHERE chrom IS NOT NULL AND pos IS NOT NULL`);
  const place = (gene: string, c: string) => `(SELECT any_value(${c}) FROM genes x WHERE x.symbol = ${gene} AND length(x.chrom) <= 2)`;
  if (t.pgx_genes && t.genes) out.push(`SELECT g.gene, 'pgx_genes', 'pgx', g.gene, 'Medicine gene', g.phenotype,
    ${place('g.gene', 'x.chrom')}, ${place('g.gene', 'x.start')}, NULL, g.overall, false FROM pgx_genes g
    WHERE g.phenotype_class IN (${NOT_NORMAL.map((c) => `'${c}'`).join(', ')})`);
  if (t.trait_snps) out.push(`SELECT rsid, 'trait_snps', 'traits', gene, label, 'Genotype ' || genotype || '. ' || coalesce(effect_text, 'The study does not say which allele has the effect.'), chrom, pos, NULL, overall, false
    FROM trait_snps WHERE overall <> 'Not callable'`);
  if (t.special_genes && t.genes) out.push(`SELECT s.gene, 'special_genes', 'carrier', s.gene, 'Hard-to-read gene', s.statement,
    ${place('s.gene', 'x.chrom')}, ${place('s.gene', 'x.start')}, NULL, s.overall, false
    FROM special_genes s WHERE s.status NOT IN ('typical', 'not_determined')`);
  if (t.repeats && t.genes) out.push(`SELECT r.locus_id, 'repeats', 'health', coalesce(r.gene, r.locus_id), 'Repeat expansion', r.disease,
    ${place('r.gene', 'x.chrom')}, ${place('r.gene', 'x.start')}, NULL, r.overall, coalesce(r.sensitive, false)
    FROM repeats r WHERE r.status IN ('intermediate', 'disease_range')`);
  if (t.cnv_events) out.push(`SELECT event_id, 'cnv_events', 'health', array_to_string(genes, ', '), 'Deletion or duplication',
    replace(status, '_', ' '), chrom, start, NULL, overall, true FROM cnv_events WHERE status LIKE 'possible_%'`);
  return out;
}

export async function loadMarks(m: Manifest): Promise<Mark[]> {
  const parts = branches(m);
  if (!parts.length) return [];
  await useRelease(m);
  const hl = m.tables.highlights
    ? ['h.rank AS rank, h.notable_because AS why', 'LEFT JOIN highlights h ON h.ref_table = u.tbl AND h.ref_key = u.id'] : ['NULL AS rank, NULL AS why', ''];
  const { rows } = await query(`SELECT u.*, ${hl[0]} FROM (${parts.join(' UNION ALL ')}) u ${hl[1]}
    WHERE u.chrom IS NOT NULL AND u.pos IS NOT NULL ORDER BY u.pos`);
  return rows.map((r: Row) => ({
    id: `${r.tbl}:${r.id}`, section: r.section, gene: r.gene ?? '', label: r.label ?? '', text: (r.tbl === 'pgx_genes' && r.why) || r.txt || '',
    chrom: String(r.chrom).replace(/^chr/, '').replace(/^M$/, 'MT'), pos: Number(r.pos), copies: r.copies, overall: r.overall,
    sensitive: !!r.sensitive, highlight: r.rank != null, rank: r.rank,
  }));
}

export const GRADE_ORDER = ['Strong', 'Moderate', 'Limited', 'Not callable'];
export const byGrade = (a: Mark, b: Mark) =>
  GRADE_ORDER.indexOf(a.overall) - GRADE_ORDER.indexOf(b.overall) || a.pos - b.pos;
