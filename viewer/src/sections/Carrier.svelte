<script lang="ts">
  // Carrier: recessive conditions where you have one altered copy. Shows how they are passed on,
  // then lists findings grouped by how solid they are.
  import type { Manifest } from '../lib/data';
  import type { SectionDef } from '../lib/sections';
  import type { Row } from '../lib/db';
  import Card from '../components/Card.svelte';
  import Inherit from '../components/Inherit.svelte';
  import Icon from '../components/Icon.svelte';
  import PageHead from '../components/PageHead.svelte';
  import ClaimList from '../components/ClaimList.svelte';
  import SpecialGenes from '../components/SpecialGenes.svelte';
  import PhasePairs from '../components/PhasePairs.svelte';
  import Explain from '../components/Explain.svelte';
  import Term from '../components/Term.svelte';
  import NotHere from '../components/NotHere.svelte';
  import { hasPart } from '../lib/parts';

  let { m, def }: { m: Manifest; def: SectionDef } = $props();
  let rows = $state<Row[]>([]);
  const solid = $derived(rows.filter((r) => ['pathogenic', 'likely_pathogenic'].includes(r.category)));
  const weak = $derived(rows.filter((r) => !['pathogenic', 'likely_pathogenic'].includes(r.category)));
</script>

<div class="grid">
  <PageHead {def}>Conditions that need <em>two</em> altered copies of a gene, where you have one. Carriers are almost always healthy; this matters mainly for family planning.</PageHead>

  <div class="two">
    <Card title="What being a carrier means" subtitle="Everyone carries a few recessive variants — most people never find out">
      <div class="passing">
        <Inherit />
        <div class="small">
          <p><strong>N</strong> = working copy, <strong>c</strong> = altered copy, marked in pink. Each parent passes on one of their two copies at random.</p>
          <p>If <em>both</em> parents carry a variant in the <em>same</em> gene, each child has a <strong>1 in 4</strong> chance of the condition, 1 in 2 of being a carrier, 1 in 4 of neither.</p>
          <p>If only one parent is a carrier, children can be carriers but (for <Term t="Autosomal recessive" label="autosomal recessive" /> conditions) not affected.</p>
        </div>
      </div>
      <Explain title="X-linked conditions are different" learn="Inheritance patterns">
        <p>Genes on the X chromosome follow a different pattern. People with XY chromosomes have only one X, so a single altered copy can cause an <Term t="X-linked" label="X-linked" /> recessive condition (e.g. some colour blindness, haemophilia). People with XX are usually carriers. This dashboard handles that automatically, using the sex inferred from your coverage.</p>
      </Explain>
    </Card>

    <Card title="Your carrier summary">
      <div class="summary">
        <div class="stat"><div class="n">{solid.length}</div><div class="small muted">classified carrier results<br /><span class="faint">(lab-classified pathogenic / likely pathogenic)</span></div></div>
        <div class="stat"><div class="n faint">{weak.length}</div><div class="small muted">weaker possibilities<br /><span class="faint">(labs disagree, or computer prediction)</span></div></div>
      </div>
      <p class="small muted">The average person carries one to three recessive disease variants that a carrier screen would detect, so a handful here is expected.</p>
      <div class="small partner">
        <strong><Icon name="users" /> Planning a family?</strong> What matters is whether a partner carries a variant in the <em>same gene</em>. Clinical carrier screening for both partners (ACOG recommends it for anyone considering pregnancy) checks hundreds of genes properly, including ones short-read sequencing struggles with — such as <em>SMN1</em> (spinal muscular atrophy), <em>HBA1/2</em> (alpha thalassaemia) and <em>FMR1</em> (fragile X){#if hasPart('special', m)}. This dashboard re-reads <em>SMN1</em> with a special tool (below), often can’t read <em>FMR1</em>, and does not assess <em>HBA1/2</em> yet.{:else}, which this dashboard does not assess yet.{/if}
      </div>
    </Card>
  </div>

  <Card title="Carrier findings" subtitle="One copy of a variant in a recessive gene. Click a row for the condition, who says so, and the reasons for each grade.">
    <ClaimList {m} section="carrier" onrows={(r) => (rows = r)} empty="No carrier findings: none of your variants is a known pathogenic variant in a recessive gene." />
  </Card>

  {#if hasPart('carrier_phase', m)}
  <Card title="Two changes in one gene" subtitle="Your VCF can’t say whether two changes in one gene sit on the same copy or on different ones. Reads that cover both can; the primer explains why that matters for recessive genes.">
    <PhasePairs {m} sections={['carrier', 'health', 'mixed']} />
  </Card>
  {/if}
  {#if hasPart('special', m)}
  <Card title="Genes that need special tools" subtitle="Two common carrier genes have a near-identical twin elsewhere in the genome, so the standard VCF can’t read them. Specialised callers re-read them from your reads by counting copies and the few letters that tell the twins apart.">
    <SpecialGenes {m} />
  </Card>
  {/if}
  <NotHere {m} page="carrier" />
</div>

<style>
  .two { display: grid; grid-template-columns: 3fr 2fr; gap: 16px; }
  @media (max-width: 1100px) { .two { grid-template-columns: minmax(0, 1fr); } }
  .passing { display: grid; grid-template-columns: minmax(280px, 1.35fr) 1fr; gap: 20px; align-items: center; margin: 6px 0 12px; }
  @media (max-width: 700px) { .passing { grid-template-columns: minmax(0, 1fr); } }
  .passing p { margin: 0 0 8px; }
  .summary { display: flex; flex-wrap: wrap; gap: 12px 28px; margin-bottom: 12px; }
  .stat { flex: 1 1 150px; }
  .n { font-size: 2.2rem; font-weight: 600; font-stretch: 112%; line-height: 1.15; }
  .partner { border-top: 1px solid var(--border); padding-top: 12px; }
  .partner strong { display: block; margin-bottom: 4px; font-size: 1rem; }
  .partner strong :global(svg) { color: var(--accent); }
</style>
