<script lang="ts">
  import type { Index, Manifest } from '../lib/data';
  import { loadDoc, loadFindings } from '../lib/data';
  import { compact, dateTime, int } from '../lib/format';
  import { SECTION_DEFS } from '../lib/sections';
  import { go } from '../lib/router.svelte';
  import { getReveal, setReveal } from '../lib/reveal';
  import { OVERALL_PILL } from '../lib/evidence';
  import { loadMarks, byGrade, type Mark } from '../lib/marks';
  import { CHROMOSOMES, bandAt } from '../lib/cytobands';
  import Card from '../components/Card.svelte';
  import Term from '../components/Term.svelte';
  import GenomeStats from '../components/GenomeStats.svelte';
  import NotHere from '../components/NotHere.svelte';
  import { hasPage, hasPart } from '../lib/parts';
  import Icon from '../components/Icon.svelte';
  import Karyogram from '../components/Karyogram.svelte';

  let { m, index }: { m: Manifest; index: Index } = $props();
  const load = $derived(Promise.all([loadDoc(m, 'qc'), loadDoc(m, 'coverage'), loadDoc(m, 'knowledge'), loadDoc(m, 'annotate')]));
  let hasFindings = $state(false);
  loadFindings().then((f) => (hasFindings = !!f));
  const tiles = $derived(SECTION_DEFS.filter((s) => s.id !== 'overview' && (s.id !== 'findings' || hasFindings) && hasPage(s.id, m)));

  let marks = $state<Mark[]>([]);
  let status = $state<'loading' | 'ready' | 'failed'>('loading');
  let run = 0;
  $effect(() => {
    const mine = ++run;
    status = 'loading'; marks = []; chrom = ''; section = '';
    loadMarks(m).then((r) => { if (mine === run) { marks = r; status = 'ready'; } })
      .catch(() => { if (mine === run) status = 'failed'; });
  });

  let reveal = $state(getReveal());
  let section = $state('');
  let chrom = $state('');
  let showAll = $state(false);
  let panel = $state<HTMLElement>();
  const title = (id: string) => SECTION_DEFS.find((s) => s.id === id)?.title ?? id;
  const open = $derived(marks.filter((k) => reveal || !k.sensitive));
  const nHidden = $derived(marks.filter((k) => k.sensitive).length);
  const sections = $derived(['pgx', 'health', 'carrier', 'traits'].map((id) => [id, open.filter((k) => k.section === id).length] as const).filter(([, n]) => n));
  const drawn = $derived(open.filter((k) => !section || k.section === section));
  const onChrom = $derived(chrom ? drawn.filter((k) => (chrom === 'XY' ? k.chrom === 'X' || k.chrom === 'Y' : k.chrom === chrom)).sort(byGrade) : []);
  const tops = $derived(drawn.filter((k) => k.highlight).sort((a, b) => a.rank! - b.rank!));
  const listed = $derived(chrom ? onChrom : tops);
  const mito = $derived(drawn.filter((k) => k.chrom === 'MT').length);

  function pick(c: string) {
    chrom = chrom === c ? '' : c;
    showAll = false;
    // on a narrow screen the list is under the map, out of sight
    if (chrom && panel && panel.getBoundingClientRect().top > innerHeight - 160)
      requestAnimationFrame(() => panel!.scrollIntoView({ block: 'nearest', behavior: 'smooth' }));
  }
  function toggleReveal() { reveal = !reveal; setReveal(reveal); }
  const length = (c: string) => (c === 'XY' ? 0 : Math.round((CHROMOSOMES.find((x) => x.name === c)?.length ?? 0) / 1e6));

  /** What this release holds for a section, from the manifest's row counts. */
  function holds(id: string): string {
    const n = (t: string) => m.tables[t]?.rows;
    if (id === 'highlights' && n('highlights') != null) return `${n('highlights')} results`;
    if (id === 'pgx' && n('pgx_genes')) return `${n('pgx_genes')} genes, ${int(n('pgx_drugs') ?? 0)} guideline entries`;
    if (id === 'health' && n('acmg_genes')) return `${n('acmg_genes')} actionable genes checked`;
    if (id === 'traits' && n('trait_snps')) return `${n('trait_snps')} single-variant traits`;
    if (id === 'brain' && n('brain_variants')) return `${n('brain_variants')} rare variants`;
    if (id === 'variants' && n('variants')) return `${compact(n('variants')!)} rows to search`;
    return '';
  }
</script>

{#await load then [qc, cov, know, ann]}
  {@const checks = qc?.assessment ?? []}
  {@const passed = checks.filter((c: any) => c.status === 'pass').length}
  {@const nVar = qc ? qc.metrics.snv_count + qc.metrics.indel_count : null}
  {@const per = Object.fromEntries((qc?.sections?.vcf?.per_chrom ?? []).map((r: any) => [r.chrom, r.snv + r.indel]))}
  {@const hasXY = 'X' in per || 'Y' in per}
  <div class="grid">
    <section class="map" aria-labelledby="map-title">
      <div class="top">
        <h1 id="map-title">{#if nVar}{compact(nVar).replace(' M', ' million').replace(' k', ',000')} differences from the reference genome{:else}23 pairs of chromosomes, about 3 billion letters{/if}</h1>
        <p class="lead">{m.truth_set ? `These are ${m.sample}’s chromosomes` : 'These are your chromosomes'}{#if cov}, each letter read about {Math.round(cov.autosomal_mean_depth)} times over{/if}. Each mark is a graded result at its place: the heavier the mark, the stronger the evidence, and most are light. Pick a chromosome to read what is on it.</p>
      </div>

      <div class="tools small">
        <div class="seg" role="group" aria-label="Show findings from">
          <button aria-pressed={!section} onclick={() => (section = '')}>All{#if status === 'ready'} <span class="faint">{open.length}</span>{/if}</button>
          {#each sections as [id, n]}<button aria-pressed={section === id} onclick={() => (section = section === id ? '' : id)}>{title(id)} <span class="faint">{n}</span></button>{/each}
        </div>
        <div class="key" aria-label="Key">
          <span><i class="s"></i>Strong</span><span><i class="mo"></i>Moderate</span><span><i class="l"></i>Limited</span>
          <span class="faint">Half width: on one copy. Full width: on both, or about the whole gene.</span>
        </div>
      </div>

      <div class="body">
        <Karyogram marks={drawn} selected={chrom} sex={qc?.inferred_sex?.call} {hasXY} counts={{ ...per, XY: (per.X ?? 0) + (per.Y ?? 0) }} onselect={pick} />
        <aside bind:this={panel} aria-live="polite">
          {#if chrom}
            <div class="row"><h2>Chromosome {chrom === 'XY' ? 'X and Y' : chrom}</h2><span class="spacer"></span><button class="link small" onclick={() => (chrom = '')}>Show highlights</button></div>
            <p class="small muted">{#if length(chrom)}{length(chrom)} million letters long.{/if}{' '}{#if per[chrom]}{int(per[chrom])} differences from the reference, {listed.length} result{listed.length === 1 ? '' : 's'} marked{section ? ` in ${title(section)}` : ''}.{:else}{listed.length} result{listed.length === 1 ? '' : 's'} marked.{/if}</p>
          {:else}
            <h2>{section ? `${title(section)} highlights` : 'Highlights on the map'}</h2>
          {/if}
          {#if status === 'loading'}<p class="small muted">Loading the findings…</p>
          {:else if status === 'failed'}<p class="small muted">The findings could not be read just now. The sections below still work; reload to try again.</p>
          {:else if !listed.length}<p class="small muted">{chrom ? 'Nothing graded here.' : 'No highlight here has a single place on a chromosome.'}</p>{/if}
          <ul>
            {#each showAll ? listed : listed.slice(0, 5) as k (k.id)}
              <li>
                <div class="row"><strong>{k.gene || k.label}</strong><span class="faint small narrow">{k.chrom}{bandAt(k.chrom, k.pos)}</span><span class="spacer"></span><span class="pill {OVERALL_PILL[k.overall]}">{k.overall}</span></div>
                <p class="small">{k.section === 'traits' && k.label !== k.gene ? `${k.label}. ` : ''}{k.text}</p>
                <button class="link small" onclick={() => go(k.section)}>{title(k.section)}<span class="sr"> section</span> <Icon name="right" /></button>
              </li>
            {/each}
          </ul>
          {#if listed.length > 5}<button class="small" onclick={() => (showAll = !showAll)}>{showAll ? 'Show fewer' : `Show all ${listed.length}`}</button>{/if}
        </aside>
      </div>

      <div class="notes small">
        {#if nHidden}
          <p class="hide"><Icon name={reveal ? 'unlock' : 'lock'} /> <span>{reveal ? `${nHidden} findings about serious conditions are on the map.` : `${nHidden} findings about serious conditions are left off the map until you choose to look.`} None is a diagnosis.</span>
            <button onclick={toggleReveal}>{reveal ? 'Hide them again' : 'Put them on the map'}</button></p>
        {/if}
        <p class="faint">Where a mark covers one copy, it is always drawn on the left: which of the two carries it is usually not known. Polygenic scores, HLA types and ancestry have no single place, so they are only in their sections.{#if mito}{' '}{mito} finding{mito > 1 ? 's are' : ' is'} in the mitochondrial DNA, a separate small ring that is not drawn.{/if}
          The bands are the pattern a lab sees after Giemsa staining, the same for everyone. This is a learning tool, not a medical test or diagnosis.</p>
      </div>
    </section>

    {#if qc}
      <dl class="facts">
        {#if nVar}<div><dt>Confident <Term t="Variant" label="variants" /></dt><dd class="kpi">{compact(nVar)}</dd></div>{/if}
        {#if ann?.in_clinvar != null}<div><dt>With a ClinVar record</dt><dd class="kpi">{int(ann.in_clinvar)}</dd></div>{/if}
        {#if qc.metrics.autosomal_mean_depth != null}<div><dt>Average <Term t="Coverage" label="depth" /></dt><dd class="kpi">{qc.metrics.autosomal_mean_depth}×</dd></div>{/if}
        {#if qc.inferred_sex?.call}<div><dt>Chromosomal sex</dt><dd class="kpi">{qc.inferred_sex.call}</dd></div>{/if}
        {#if checks.length}<div><dt>Quality checks passed</dt><dd class="kpi">{passed} of {checks.length}</dd></div>{/if}
      </dl>
    {/if}

    {#if hasPart('genome_stats', m)}
      <Card title="How your genome compares" subtitle="Your counts next to the typical genome in the 1000 Genomes Project, where the definitions are close enough to compare.">
        <GenomeStats {m} />
      </Card>
    {/if}

    <section>
      <div class="row"><h2>Where to go next</h2><span class="spacer"></span><button class="link" onclick={() => go('learn')}>New to genetics? Start with the primer <Icon name="right" /></button></div>
      <div class="index">
        {#each tiles as s}
          <button onclick={() => go(s.id)}>
            <Icon name={s.icon} size="1.35em" />
            <span><strong>{s.title}</strong>{#if holds(s.id)} <span class="faint small">{holds(s.id)}</span>{/if}<br /><span class="small muted">{s.blurb}</span></span>
          </button>
        {/each}
      </div>
    </section>

    <NotHere {m} page="overview" />

    <div class="grid cols-2">
      <Card title="How confident is each claim?" subtitle="Every finding carries two grades — how strong the science is, and how sure we are of your genotype. The overall grade is the weaker of the two.">
        <table class="small">
          <tbody>
            <tr><td><span class="pill gr g3">Strong</span></td><td>Expert-reviewed, replicated, and your genotype is confidently called.</td></tr>
            <tr><td><span class="pill gr g2">Moderate</span></td><td>Solid evidence with caveats, e.g. a single study or a modest effect.</td></tr>
            <tr><td><span class="pill gr g1">Limited</span></td><td>Preliminary, conflicting or tiny effect — shown for curiosity and learning.</td></tr>
            <tr><td><span class="pill gr g0">Not callable</span></td><td>Your data can’t answer this position (low coverage), so no claim is made.</td></tr>
          </tbody>
        </table>
        <button class="link small" onclick={() => go('learn', 'how-this-project-grades-its-confidence')}>How the grading works →</button>
        <p class="small faint">This is a personal learning tool, not a medical test. Anything health-related should be confirmed by a clinician with a clinical-grade test.</p>
      </Card>
      <Card title="Releases" subtitle="Each analysis run is saved as a dated, read-only release, so results can be compared over time.">
        <table class="small">
          <thead><tr><th>Release</th><th>Created</th><th>What changed</th></tr></thead>
          <tbody>
            {#each index.releases.filter((r) => r.sample === m.sample) as r}
              <tr><td class="mono">{r.id}{r.id === m.id ? ' ●' : ''}</td><td>{dateTime(r.created)}</td><td class="small muted">{r.summary ?? ''}</td></tr>
            {/each}
          </tbody>
        </table>
        <p class="small faint">Pipeline v{m.pipeline_version}. <button class="link" onclick={() => go('changes')}>See what changed →</button></p>
      </Card>
    </div>

    {#if know?.sources}
      <Card title="Where the knowledge comes from" subtitle="Public databases, downloaded and joined to your variants on this computer — your genome is never sent anywhere. Refresh with `wgs knowledge refresh`.">
        {#if ann}
          <div class="row small muted annstats">
            <span><strong>{int(ann.alleles)}</strong> variant alleles annotated</span>
            <span><strong>{int(ann.high_impact)}</strong> high-impact</span>
            <span><strong>{int(ann.in_clinvar)}</strong> in ClinVar</span>
            <span><strong>{int(ann.claims)}</strong> graded findings</span>
          </div>
        {/if}
        <details><summary>All {Object.keys(know.sources).length} sources, with version and licence</summary>
        <div class="wide"><table class="small">
          <thead><tr><th>Source</th><th>Version used</th><th>What it adds</th><th>Updates</th><th>Licence</th></tr></thead>
          <tbody>
            {#each Object.entries(know.sources) as [id, s]}
              {@const src = s as any}
              <tr><td><a href={src.homepage} target="_blank" rel="noreferrer">{src.title ?? id}</a></td><td class="mono">{src.version}</td>
                <td class="muted">{src.description}</td><td class="muted">{src.cadence}</td><td class="faint">{src.licence}</td></tr>
            {/each}
            <tr><td>Evidence model</td><td class="mono">v{know.evidence_model}</td><td class="muted">The grading rules themselves (ADR-013). Changing them is tracked like a data update.</td><td></td><td></td></tr>
          </tbody>
        </table></div>
        </details>
      </Card>
    {/if}
  </div>
{/await}

<style>
  .map { min-width: 0; }
  .top { margin-bottom: 14px; }
  h1 { margin-bottom: 8px; max-width: 34ch; }
  .lead { margin: 0; max-width: 78ch; }
  .tools { display: flex; flex-wrap: wrap; gap: 10px 24px; align-items: center; margin-bottom: 16px; }
  .seg { display: flex; flex-wrap: wrap; gap: 4px; }
  .seg button { background: none; padding: 5px 10px; }
  .seg button[aria-pressed='true'] { background: var(--chip); border-color: var(--accent); }
  .seg .faint, .index .faint { margin-left: 5px; }
  .key { display: flex; flex-wrap: wrap; gap: 4px 14px; align-items: center; color: var(--muted); }
  .key span { display: inline-flex; align-items: center; gap: 6px; }
  .key i { width: 18px; background: var(--mark); border-radius: 3px; }
  .key .s { height: 4.5px; } .key .mo { height: 3px; } .key .l { height: 1.5px; opacity: 0.8; }
  .body { display: grid; grid-template-columns: minmax(0, 1fr); gap: 20px; }
  @media (min-width: 1240px) { .body { grid-template-columns: minmax(0, 1fr) 292px; gap: 24px; } }
  aside { min-width: 0; background: var(--panel); border: 1px solid var(--border); border-radius: 8px; padding: 14px 16px; align-self: start; scroll-margin: 70px; }
  aside h2 { font-size: 1.1rem; margin: 0 0 4px; }
  aside ul { list-style: none; margin: 0; padding: 0; }
  @media (min-width: 640px) and (max-width: 1239px) { aside ul { display: grid; grid-template-columns: 1fr 1fr; column-gap: 28px; } }
  aside li { padding: 9px 0; border-top: 1px solid var(--border); }
  aside li p { margin: 2px 0; color: var(--muted); overflow-wrap: anywhere; }
  aside .row { gap: 8px; }
  .notes { margin-top: 14px; }
  .notes p { margin: 0 0 8px; max-width: 110ch; }
  .hide { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
  .hide > span { flex: 0 1 auto; }
  .facts { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 0; margin: 0; border-block: 1px solid var(--border); padding: 12px 0; }
  .facts dt { color: var(--muted); font-size: 0.87rem; } .facts dd { margin: 0; line-height: 1.25; }
  .index { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 330px), 1fr)); column-gap: 28px; }
  .index button { display: flex; gap: 12px; align-items: flex-start; text-align: left; background: none; border: 0; border-top: 1px solid var(--border); border-radius: 0; padding: 12px 4px; }
  .index button :global(svg) { color: var(--accent); margin-top: 1px; }
  .index button:hover { background: var(--panel); }
  .index strong { font-stretch: 108%; }
  .wide { overflow-x: auto; } /* five columns don't fit a phone: scroll the table, not the page */
  summary { cursor: pointer; color: var(--accent); }
  .annstats { gap: 18px; margin-bottom: 8px; }
  .sr { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }
</style>
