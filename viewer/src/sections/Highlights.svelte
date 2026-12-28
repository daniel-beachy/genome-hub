<script lang="ts">
  // Highlights: the notable results from every section, strongest evidence first (ADR-025). The AI-written reading
  // of them is its own page, Claude's findings (ADR-026 addendum).
  import type { Manifest } from '../lib/data';
  import type { SectionDef } from '../lib/sections';
  import { SECTION_DEFS } from '../lib/sections';
  import { query, useRelease, type Row } from '../lib/db';
  import { go } from '../lib/router.svelte';
  import { isHidden, revealOne } from '../lib/reveal.svelte';
  import { loadMarks, type Mark } from '../lib/marks';
  import { OVERALL_PILL, CALL_PILL, parseSources } from '../lib/evidence';
  import Card from '../components/Card.svelte';
  import PageHead from '../components/PageHead.svelte';
  import Term from '../components/Term.svelte';
  import AbsRisk from '../components/AbsRisk.svelte';
  import Icon from '../components/Icon.svelte';
  import Locus from '../components/Locus.svelte';
  import SensitiveNote from '../components/SensitiveNote.svelte';
  import AskAI from '../components/AskAI.svelte';
  import { highlightItem } from '../lib/askai';

  let { m, def }: { m: Manifest; def: SectionDef } = $props();
  let rows = $state<Row[]>([]);
  let loaded = $state(false);
  let error = $state('');
  let level = $state('');
  let marks = $state<Record<string, Mark>>({});
  $effect(() => {
    loaded = false;
    (async () => {
      try {
        await useRelease(m);
        rows = (await query('SELECT * FROM highlights ORDER BY rank')).rows;
      } catch (e) { error = String(e); }
      loaded = true;
      // where on the chromosomes each one sits, for those that have a single place
      loadMarks(m).then((r) => { marks = Object.fromEntries(r.map((k) => [k.id, k])); }).catch(() => {});
    })();
  });

  const counts = $derived(['Strong', 'Moderate', 'Limited'].map((l) => [l, rows.filter((r) => r.overall === l).length] as const));
  const shown = $derived(rows.filter((r) => !level || r.overall === level));
  const nSensitive = $derived(rows.filter((r) => r.sensitive).length);
  const ref = (r: Row) => `${r.ref_table}:${r.ref_key}`;
  const hidden = (r: Row) => isHidden(r.sensitive, ref(r));
  // one group per grade, strongest first; within it the ones you can read, then the ones still hidden
  const groups = $derived(['Strong', 'Moderate', 'Limited', 'Not callable'].map((l) => {
    const all = shown.filter((r) => r.overall === l);
    return { level: l, open: all.filter((r) => !hidden(r)), masked: all.filter(hidden) };
  }).filter((g) => g.open.length || g.masked.length));
  const page = (id: string) => SECTION_DEFS.find((s) => s.id === id);
</script>

<div class="grid">
  <PageHead {def}>The results most worth knowing about, gathered from every section. Nothing here is new: each card is a result another section already graded, picked by a fixed rule, with its grade unchanged.</PageHead>

  {#if !loaded}
    <p class="muted small">Loading highlights…</p>
  {:else if error}
    <p class="small warn">{error}</p>
  {:else if !rows.length}
    <p class="muted small">Nothing in this release met a highlight rule. That usually means no single-gene, carrier, medicine or strongly supported trait result stood out.</p>
  {:else}
    <section aria-label="Your highlights">
      <p class="small muted intro">{rows.length} highlights, strongest evidence first. Each one says why it is here; open its section for the full evidence.</p>
      <div class="row small chips">
        {#each counts as [l, n]}
          {#if n}<button class="chip" class:on={level === l} aria-pressed={level === l} onclick={() => (level = level === l ? '' : l)}><span class="pill {OVERALL_PILL[l]}">{l}</span> {n}</button>{/if}
        {/each}
      </div>
      {#if nSensitive}
        <SensitiveNote>{nSensitive} highlight{nSensitive > 1 ? 's' : ''} relate{nSensitive > 1 ? '' : 's'} to serious conditions and {nSensitive > 1 ? 'are' : 'is'} hidden until you choose to look. None is a diagnosis.</SensitiveNote>
      {/if}
      {#each groups as g (g.level)}
        <div class="group">
          <h2><span class="pill big {OVERALL_PILL[g.level]}">{g.level}</span></h2>
          <div class="cards">
            {#each g.open as r (r.highlight_id)}
              {@const at = marks[ref(r)]}
              <article class="hl" id={`hl-${r.highlight_id}`}>
                <div class="head small"><span class="kind">{#if page(r.section)}<Icon name={page(r.section)!.icon} />{/if} {r.kind_label}</span>
                  <span class="spacer"></span>{#if at}<Locus chrom={at.chrom} pos={at.pos} />{/if}</div>
                <h3>{r.title}</h3>
                <p class="statement">{r.statement}</p>
                <p class="small why"><span class="faint">Why it’s here:</span> {r.notable_because}</p>
                {#if r.kind === 'pgs' && r.extra}<AbsRisk a={r.extra} compact />{/if}
                <div class="grades small">
                  <span title="Overall grade: the weaker of the two grades beside it">Overall <span class="pill {OVERALL_PILL[r.overall]}">{r.overall}</span></span>
                  <span><Term t="Evidence grade" label="Evidence" /> <span class="pill {OVERALL_PILL[r.evidence_level]}">{r.evidence_level ?? 'not graded'}</span></span>
                  <span><Term t="Call confidence" label="Your call" /> <span class="pill {CALL_PILL[r.call_level]}">{r.call_level ?? 'not graded'}</span></span>
                </div>
                <div class="foot small">
                  {#if page(r.section)}<button class="link" onclick={() => go(r.section)}>Open in {page(r.section)?.title} <Icon name="right" /></button>{/if}
                  <span class="srcs">
                    {#each parseSources(r).slice(0, 3) as s}
                      {#if s.url}<a href={s.url} target="_blank" rel="noreferrer">{s.source}{s.version ? ` ${s.version}` : ''}</a>{:else}<span>{s.source}</span>{/if}
                    {/each}
                  </span>
                  <AskAI {m} item={() => highlightItem(r)} />
                </div>
              </article>
            {/each}
            {#if g.masked.length}
              <div class="masked small">
                <p><Icon name="lock" /> {g.masked.length} hidden. Reveal one at a time:</p>
                <div class="row">{#each g.masked as r (r.highlight_id)}
                  <button id={`hl-${r.highlight_id}`} onclick={() => revealOne(ref(r))}>{r.kind_label} <span class="pill {OVERALL_PILL[r.overall]}">{r.overall}</span></button>
                {/each}</div>
              </div>
            {/if}
          </div>
        </div>
      {/each}
    </section>
  {/if}

  <Card title="How highlights are picked" subtitle="Fixed rules over the graded results, so the same data always gives the same highlights.">
    <ul class="small how">
      <li><strong>Single-gene findings and carrier results</strong>: every one the Health and Carrier sections list.</li>
      <li><strong>Computer predictions</strong>: shown as hypotheses, always Limited.</li>
      <li><strong>Risk factors</strong>: only those graded at least Moderate; most common-variant risks are too small to stand out.</li>
      <li><strong>Medicine genes</strong>: any gene whose predicted effect isn’t normal, with how many medicines’ guideline advice differs.</li>
      <li><strong>HLA types</strong>: associations the HLA section marks as notable for you.</li>
      <li><strong>Polygenic scores</strong>: a featured trait where you are in the top or bottom 5% and the studies don’t disagree.</li>
      <li><strong>Traits</strong>: a well-supported single-variant trait where fewer than 1 in 4 people share your genotype.</li>
      <li><strong>Hard-to-read genes, repeats and deletions</strong>: anything those specialised scans flagged.</li>
    </ul>
    <p class="small faint">Variants of uncertain significance are left out: they are not answers yet. A highlight is never graded higher than the result it came from; a self-check enforces that.</p>
  </Card>
</div>

<style>
  .intro { margin: 0 0 10px; }
  .chips { margin: 0 0 12px; }
  .chip { display: inline-flex; gap: 6px; align-items: center; padding: 3px 10px; }
  .chip.on { border-color: var(--accent); background: color-mix(in srgb, var(--accent) 12%, transparent); }
  .group { display: grid; grid-template-columns: 128px minmax(0, 1fr); gap: 0 20px; border-top: 1px solid var(--border); padding-top: 4px; }
  .group h2 { margin: 12px 0 0; }
  .big { font-size: 1rem; }
  .cards { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 340px), 1fr)); gap: 0 32px; }
  .hl { display: flex; flex-direction: column; gap: 6px; padding: 14px 0 18px; min-width: 0; border-bottom: 1px solid var(--border); margin-bottom: -1px; }
  .head { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
  .kind { display: inline-flex; gap: 6px; align-items: center; color: var(--muted); }
  .kind :global(svg) { color: var(--accent); }
  h3 { margin: 0; font-size: 1.2rem; overflow-wrap: anywhere; }
  .statement { margin: 0; overflow-wrap: anywhere; }
  .why { margin: 0; }
  .grades { display: flex; gap: 4px 16px; flex-wrap: wrap; }
  .grades .pill { margin-left: 6px; }
  .foot { display: flex; gap: 6px 14px; align-items: center; flex-wrap: wrap; margin-top: auto; padding-top: 4px; }
  .srcs { display: flex; gap: 8px; flex-wrap: wrap; flex: 1 1 auto; min-width: 0; }
  .srcs a, .srcs span { overflow-wrap: anywhere; color: var(--muted); }
  .masked { grid-column: 1 / -1; padding: 14px 0 18px; }
  .masked p { margin: 0 0 8px; color: var(--muted); }
  .masked button { display: inline-flex; gap: 8px; align-items: center; padding: 4px 10px; }
  .how { padding-left: 18px; margin: 0 0 8px; }
  .how li { margin-bottom: 4px; }
  @media (max-width: 900px) { .group { grid-template-columns: minmax(0, 1fr); } }
</style>
