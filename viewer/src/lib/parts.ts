// What a release holds. A page or part of a page whose results aren't in the release is left out of the menu and of
// its page, and listed on "Not in this demo" / "Not in this release" with a line on what it would show, so nothing
// opens blank and nothing disappears without a word.
import type { Manifest } from './data';

const T = (...names: string[]) => (m: Manifest) => names.some((n) => !!m.tables[n]);
const D = (name: string) => (m: Manifest) => !!m.documents[name];

/** Whether a whole page has anything to show. Pages not listed always do. */
const PAGES: Record<string, (m: Manifest) => boolean> = {
  highlights: T('highlights'),
  pgx: T('pgx_genes', 'claims'),
  health: T('claims'),
  carrier: T('claims'),
  traits: T('trait_snps', 'pgs_scores', 'claims'),
  brain: T('brain_variants', 'pgs_scores'),
  ancestry: T('ancestry_components', 'haplogroups'),
  variants: T('variants'),
};
export const hasPage = (id: string, m: Manifest): boolean => PAGES[id]?.(m) ?? true;

export interface Part {
  id: string; page: string; title: string;
  /** One line: what it shows when the results are there. */
  shows: string;
  /** What it is worked out from, so the reader knows why it's missing. */
  needs: string;
  /** `qc` is the QC document, needed for the few parts the manifest can't answer for. */
  has: (m: Manifest, qc?: any) => boolean;
}

const READS = 'the raw sequencing reads';
const SCORES = 'polygenic scoring, an optional step that takes hours';
export const PARTS: Part[] = [
  { id: 'genome_stats', page: 'overview', title: 'How the genome compares', has: D('genome_stats'), needs: READS,
    shows: 'Counts of different kinds of variants next to a typical genome from the 1000 Genomes Project.' },
  { id: 'pgx_phase', page: 'pgx', title: 'Which copy each change is on', has: T('phasing'), needs: READS,
    shows: 'For medicine genes with two or more changes, whether reads show them on the same copy of the gene.' },
  { id: 'cnv', page: 'health', title: 'Deletions and duplications', has: T('cnv_genes'), needs: READS,
    shows: 'A scan of the actionable genes for missing or doubled stretches too large for the variant list.' },
  { id: 'repeats', page: 'health', title: 'Repeat expansions', has: T('repeats'), needs: READS,
    shows: 'The length of repeats that cause disease when they grow too long, such as in Huntington’s disease.' },
  { id: 'hla', page: 'health', title: 'Immune-system (HLA) types', has: T('hla_associations'), needs: READS,
    shows: 'Versions of the immune-system genes with well-established links to a condition, in both directions.' },
  { id: 'health_scores', page: 'health', title: 'Polygenic risk scores', has: T('pgs_traits'), needs: SCORES,
    shows: 'Percentiles for common diseases, each adding up many small effects, with how well each score was tested.' },
  { id: 'carrier_phase', page: 'carrier', title: 'Two changes in one gene', has: T('phasing'), needs: READS,
    shows: 'Whether two changes in a recessive gene sit on the same copy or on different ones.' },
  { id: 'special', page: 'carrier', title: 'Genes that need special tools', has: T('special_genes'), needs: READS,
    shows: 'Carrier genes with a near-identical twin, SMN1 and GBA1, read again by counting copies.' },
  { id: 'blood', page: 'traits', title: 'Blood group', has: T('blood_group'), needs: READS,
    shows: 'ABO and RhD, read from the genome.' },
  { id: 'trait_snps', page: 'traits', title: 'Single-variant traits', has: T('trait_snps'), needs: 'the GWAS Catalog step',
    shows: 'Traits such as eye colour that one variant shifts a good deal, with the study behind each.' },
  { id: 'trait_scores', page: 'traits', title: 'Polygenic scores for traits', has: T('pgs_traits'), needs: SCORES,
    shows: 'Percentiles for height and other body traits, and every other independently tested score to browse.' },
  { id: 'brain_scores', page: 'brain', title: 'Polygenic scores for brain and mind', has: T('pgs_traits'), needs: SCORES,
    shows: 'Percentiles for neurological and psychiatric conditions and sleep, with the caveats they need.' },
  { id: 'brain_variants', page: 'brain', title: 'Rare variants in brain-development genes', has: T('brain_variants'), needs: 'the SFARI Gene step',
    shows: 'Rare, protein-changing variants in genes linked to autism and neurodevelopment.' },
  { id: 'continental', page: 'ancestry', title: 'Continental make-up', has: T('ancestry_components'), needs: 'the comparison with reference people',
    shows: 'Which present-day reference groups the DNA is most like, and the nearest population.' },
  { id: 'lineages', page: 'ancestry', title: 'Maternal and paternal lineages', has: T('haplogroups'), needs: 'mitochondrial and Y-chromosome data',
    shows: 'The branches of the human family tree carried down the mother’s and father’s lines.' },
  { id: 'coverage', page: 'qc', title: 'Coverage', has: D('coverage'), needs: READS,
    shows: 'How many reads cover each position, along every chromosome.' },
  { id: 'balance', page: 'qc', title: 'Read counts at variants', needs: READS,
    has: (_m, qc) => !qc || !!(qc.sections?.vcf?.hist?.het_vaf?.length || qc.sections?.vcf?.hist?.depth?.length),
    shows: 'The share of reads showing each variant, and how many reads cover it.' },
  { id: 'sex', page: 'qc', title: 'Genetic sex check', needs: 'X and Y chromosome data',
    has: (_m, qc) => !qc || qc.inferred_sex?.call != null || qc.inferred_sex?.x_ratio != null,
    shows: 'Whether the data shows one X and one Y or two X, which catches swapped samples.' },
  { id: 'recount', page: 'qc', title: 'Findings re-counted from the reads', has: T('recount'), needs: READS,
    shows: 'Each position a finding rests on, counted again separately from the variant caller.' },
  { id: 'second', page: 'qc', title: 'A second opinion', has: D('secondcall'), needs: READS,
    shows: 'Variants a second, simpler caller found or missed in the same reads.' },
  { id: 'reads', page: 'qc', title: 'Raw read quality', has: (m) => D('fastq_stats')(m) || D('alignment_stats')(m), needs: READS,
    shows: 'How sure the machine was of each letter, and how well the reads fit the reference.' },
];

export const missingParts = (page: string, m: Manifest, qc?: any): Part[] =>
  hasPage(page, m) ? PARTS.filter((p) => p.page === page && !p.has(m, qc)) : [];
export const hasPart = (id: string, m: Manifest, qc?: any): boolean => PARTS.find((p) => p.id === id)!.has(m, qc);
export const missingTitle = (m: Manifest) => (m.truth_set ? 'Not in this demo' : 'Not in this release');
