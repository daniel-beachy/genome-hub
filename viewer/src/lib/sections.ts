// Dashboard sections, in navigation order. `step` = plan step that delivers it (docs/PLAN.md).
import type { IconName } from './icons';

export type Group = 'start' | 'results' | 'data';
/** The menu's headings, in order. */
export const GROUPS: [Group, string][] = [['start', ''], ['results', 'Results'], ['data', 'Data and background']];

export interface SectionDef {
  id: string; title: string; icon: IconName; group: Group; module?: string; step?: number; ready?: boolean;
  blurb: string; evidence?: string; learn?: string;
}

export const SECTION_DEFS: SectionDef[] = [
  { id: 'overview', title: 'Overview', icon: 'home', group: 'start', ready: true, blurb: 'Start here: what is in this release and where to go next.' },
  { id: 'findings', title: 'Claude’s findings', icon: 'note', group: 'start', ready: true, blurb: 'An AI’s ranked reading of your results — what may affect your life, what is good to know and what is unusual about you — with every point citing the results it rests on, re-checked after each refresh, and a dated log of each review.' },
  { id: 'highlights', title: 'Highlights', icon: 'star', group: 'start', step: 11, ready: true, blurb: 'The most notable ways your genome differs from a typical one, each with how strongly it is supported.', learn: 'Evidence grade' },
  { id: 'pgx', title: 'Medicines', icon: 'pill', group: 'results', module: 'pgx', ready: true, blurb: 'How your genes affect the way you process common medicines (pharmacogenomics), with the published prescribing guideline behind each result.', evidence: 'CPIC and DPWG guidelines via ClinPGx; PharmCAT star-allele calling; CYP2D6 copy number from reads.', learn: 'Pharmacogenomics' },
  { id: 'health', title: 'Health', icon: 'health', group: 'results', module: 'health', ready: true, blurb: 'Variants with documented links to disease: the 84 medically actionable genes, single-gene findings, computer predictions and common risk factors — each with its evidence grade.', evidence: 'ClinVar (per-lab submissions), ACMG SF v3.3, ClinGen validity & actionability, Mondo/HPO/Orphanet, gnomAD, AlphaMissense, REVEL.', learn: 'From variant to meaning' },
  { id: 'carrier', title: 'Carrier', icon: 'carrier', group: 'results', module: 'carrier', ready: true, blurb: 'Recessive conditions where you carry one altered copy — usually no effect on you, but relevant for family planning.', evidence: 'ClinVar pathogenic / likely pathogenic with review stars and per-lab conditions; HPO/Orphanet inheritance; predictions for recessive genes.', learn: 'Inheritance patterns' },
  { id: 'traits', title: 'Traits', icon: 'trait', group: 'results', module: 'traits', ready: true, blurb: 'Physical traits — eye colour, milk digestion, coffee and alcohol, height and more — from well-replicated single variants and polygenic scores, with how strong the genetic evidence really is.', evidence: 'GWAS Catalog (single variants), PGS Catalog scores, 1000 Genomes reference panel for percentiles.', learn: 'Polygenic scores' },
  { id: 'brain', title: 'Brain & mind', icon: 'brain', group: 'results', module: 'traits', ready: true, blurb: 'Polygenic scores for neurological and psychiatric conditions, sleep and cognition — with the caveats they need — plus rare variants in brain-development genes.', evidence: 'PGS Catalog scores with independent evaluations; SFARI Gene; prediction tools (REVEL, AlphaMissense, LOEUF).', learn: 'Polygenic scores' },
  { id: 'ancestry', title: 'Ancestry', icon: 'globe', group: 'results', module: 'ancestry', step: 7, ready: true, blurb: 'Which present-day reference populations your DNA is most like, with how sure the method can be, plus your maternal (mitochondrial) and paternal (Y) lineages.', evidence: '1000 Genomes reference panel (IGSR population data); PhyloTree via haplogrep3 (mtDNA); YFull tree via Yleaf (Y).', learn: 'Ancestry' },
  { id: 'changes', title: 'What changed', icon: 'history', group: 'data', ready: true, blurb: 'How your results moved since the previous release when ClinVar, gene or population data were updated — and why.', learn: 'Keeping results current' },
  { id: 'qc', title: 'Data quality', icon: 'shield', group: 'data', module: 'qc', ready: true, blurb: 'Can this data be trusted? Coverage, read quality, variant-call sanity checks, sex check and reference proof.', learn: 'Reading the QC report' },
  { id: 'variants', title: 'Variants', icon: 'search', group: 'data', ready: true, blurb: 'Browse and search every variant in your genome, with a plain-language reading of each.' },
  { id: 'sql', title: 'SQL', icon: 'terminal', group: 'data', ready: true, blurb: 'Ask your own questions of the data with SQL, right in the browser.' },
  { id: 'learn', title: 'Learn', icon: 'book', group: 'data', ready: true, blurb: 'A friendly introduction to genetics and every term used in this dashboard.' },
];
