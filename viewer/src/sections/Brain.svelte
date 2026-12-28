<script lang="ts">
  // Brain & mind: neurological and psychiatric polygenic scores (with the caveats they need) and rare
  // protein-changing variants in genes SFARI links to brain development.
  import type { Manifest } from '../lib/data';
  import type { SectionDef } from '../lib/sections';
  import { query, useRelease, type Row } from '../lib/db';
  import { go } from '../lib/router.svelte';
  import { OVERALL_PILL, COPIES_WORD, copyState, consequenceLabel, aaShort, pct, parseSources } from '../lib/evidence';
  import { isHidden, revealOne, sensitiveVariants, variantKey } from '../lib/reveal.svelte';
  import Icon from '../components/Icon.svelte';
  import Locus from '../components/Locus.svelte';
  import SensitiveNote from '../components/SensitiveNote.svelte';
  import Card from '../components/Card.svelte';
  import PageHead from '../components/PageHead.svelte';
  import Explain from '../components/Explain.svelte';
  import Term from '../components/Term.svelte';
  import PgsList from '../components/PgsList.svelte';
  import NotHere from '../components/NotHere.svelte';
  import { hasPart } from '../lib/parts';

  let { m, def, sex }: { m: Manifest; def: SectionDef; sex?: string } = $props();
  let brain = $state<Row[]>([]);
  let loaded = $state(false);
  let showAll = $state(false);
  let open = $state<string | null>(null);
  // Some of these are the same variants as findings Health hides until revealed: they stay unnamed here too.
  let secret = $state<Record<string, string>>({});

  $effect(() => {
    (async () => {
      await useRelease(m);
      if (m.tables.brain_variants) secret = await sensitiveVariants(m);
      if (m.tables.brain_variants) brain = (await query(`SELECT * FROM brain_variants WHERE gene IS NOT NULL
        ORDER BY flagged DESC, sfari_score NULLS LAST, gene`)).rows;
      loaded = true;
    })();
  });
  // SFARI Gene's own scoring categories.
  const SFARI: Record<string, string> = { '1': 'high confidence', '2': 'strong candidate', '3': 'suggestive evidence' };
  const flagged = $derived(brain.filter((b) => b.flagged));
  const key = variantKey;
  const hidden = (b: Row) => !!secret[key(b)] && isHidden(true, secret[key(b)]);
  const nSecret = $derived(brain.filter((b) => secret[key(b)]).length);
  const masked = $derived(brain.filter(hidden));
  const shown = $derived((showAll ? brain : flagged).filter((b) => !hidden(b)));
  const toggle = (b: Row) => (open = open === key(b) ? null : key(b));
</script>

<div class="grid">
  <PageHead {def}>{def.blurb}</PageHead>

  <Explain title="Read this first: what these scores can and cannot say" learn="Polygenic scores">
    <p>Scores for brain-related conditions and for things like educational attainment are among the most debated in genetics. They are shown because you asked to see everything, with these caveats:</p>
    <ul>
      <li><strong>They predict weakly.</strong> Even the best explain a few percent of the differences between people; most people with a high score never develop the condition.</li>
      <li><strong>Environment is tangled in.</strong> Educational-attainment and cognition scores partly capture family background and opportunity, not just biology: comparisons between siblings, which remove family background, find much smaller effects (<a href="https://doi.org/10.1038/s41588-022-01062-7" target="_blank" rel="noreferrer">Howe et al., 2022</a>).</li>
      <li><strong>They were built mostly from people of European ancestry</strong> and work less well for others.</li>
      <li><strong>They are not a diagnosis</strong> and say nothing about who you are.</li>
    </ul>
  </Explain>

  {#if hasPart('brain_scores', m)}
  <Card title="Polygenic scores" subtitle="Your percentile among the 1000 Genomes reference people most similar to you. Click a score for what it predicts and how well.">
    <PgsList {m} section="brain" {sex} />
  </Card>
  {/if}

  {#if hasPart('brain_variants', m)}
  <Card title="Rare variants in brain-development genes" subtitle={`Rare, protein-changing variants in genes the SFARI Gene database links to autism and neurodevelopment${m.knowledge?.versions?.sfari ? ` (${m.knowledge.versions.sfari})` : ''}`}>
    <Explain title="What does this mean?" learn="From variant to meaning">
      <p>Everyone carries rare variants in these genes. Only those that prediction tools flag as likely damaging are listed by default, and they are always graded <strong>Limited</strong>: no lab has classified them, and many such variants turn out harmless. Variants already classified by labs appear in <button class="link" onclick={() => go('health')}>Health</button>.</p>
    </Explain>
    {#if !loaded}<p class="muted small">Loading…</p>
    {:else if !brain.length}<p class="muted small">No rare protein-changing variants in these genes in this release.</p>
    {:else}
      <p class="small"><strong>{flagged.length}</strong> flagged by prediction tools · {brain.length - flagged.length} more rare protein-changing variant{brain.length - flagged.length === 1 ? '' : 's'} that the tools consider unlikely to matter.</p>
      {#if nSecret}
        <SensitiveNote>
          {nSecret} of these {nSecret > 1 ? 'are also findings' : 'is also a finding'} Health keeps hidden until you choose to look, so {nSecret > 1 ? 'they are' : 'it is'} not named here either. None is a diagnosis.
          {#snippet more()}
            {#if masked.length && (masked.length > 1 || masked.length < nSecret)}
              <div class="ones"><span class="muted">Or reveal one at a time:</span>
                {#each masked as b, i (key(b))}<button onclick={() => revealOne(secret[key(b)])} aria-label={`Reveal hidden variant ${i + 1}`}>{i + 1}{#if b.evidence_level} <span class="pill {OVERALL_PILL[b.evidence_level]}">{b.evidence_level}</span>{/if}</button>{/each}</div>
            {/if}
          {/snippet}
        </SensitiveNote>
      {/if}
      {#if shown.length}
        <table class="small opens">
          <thead><tr><th>Gene</th><th>Change</th><th>SFARI gene score</th><th>How rare</th><th>Evidence</th></tr></thead>
          <tbody>
            {#each shown as b (key(b))}
              <tr class="r" class:open={open === key(b)} onclick={() => toggle(b)}>
                <td><button class="opener" aria-expanded={open === key(b)} onclick={(e) => { e.stopPropagation(); toggle(b); }}><Icon name="right" size="0.95em" /><strong>{b.gene}</strong></button><div class="mono faint under">{b.rsid ?? `${b.chrom}:${b.pos}`} · {COPIES_WORD[copyState(b, sex)]}</div></td>
                <td>{consequenceLabel(b.consequence)}{b.aa_change ? ` (${aaShort(b.aa_change)})` : ''}</td>
                <td data-label="SFARI gene score">{b.sfari_score ? `${b.sfari_score} — ${SFARI[String(b.sfari_score)] ?? ''}` : 'not scored'}{b.syndromic ? ' · syndromic' : ''}</td>
                <td data-label="How rare" title="Highest frequency in any gnomAD population, else 1000 Genomes">{b.gnomad_popmax_af != null && !b.gnomad_filtered ? pct(b.gnomad_popmax_af) : b.af_1kg != null ? pct(b.af_1kg) : 'not seen in reference data'}{#if b.gnomad_filtered}<div class="small gnflag"><Term t="gnomAD flag" label="gnomAD flagged this site" />{b.gnomad_popmax_af != null ? ` (${pct(b.gnomad_popmax_af)}, not used)` : ''}</div>{/if}</td>
                <td class="o">{#if b.evidence_level}<span class="pill {OVERALL_PILL[b.evidence_level]}">{b.evidence_level}</span>{:else}<span class="faint">not flagged</span>{/if}</td>
              </tr>
              {#if open === key(b)}
                <tr class="detail"><td colspan="5"><Locus chrom={b.chrom} pos={b.pos} /><ul>
                  {#each b.evidence_reasons ?? [] as x}<li>{x}</li>{/each}
                  {#if b.revel != null}<li><Term t="REVEL" />: {b.revel.toFixed(2)}</li>{/if}
                  {#if b.am_score != null}<li><Term t="AlphaMissense" />: {b.am_score.toFixed(2)}</li>{/if}
                  {#if b.loeuf != null}<li><Term t="LOEUF" />: {b.loeuf.toFixed(2)}</li>{/if}
                  <li>SFARI: {b.category} · {b.reports} report{b.reports === 1 ? '' : 's'}</li>
                  <li>Sources: {#each parseSources(b) as s, i}{i ? ' · ' : ''}{#if s.url}<a href={s.url} target="_blank" rel="noreferrer">{s.source} {s.version ?? ''}</a>{:else}{s.source} {s.version ?? ''}{/if}{/each}</li>
                </ul></td></tr>
              {/if}
            {/each}
          </tbody>
        </table>
      {/if}
      {#if brain.length > flagged.length}<button class="link small" onclick={() => (showAll = !showAll)}>{showAll ? 'Show flagged only' : 'Show all rare protein-changing variants'} <Icon name={showAll ? 'close' : 'right'} /></button>{/if}
    {/if}
  </Card>
  {/if}
  <NotHere {m} page="brain" />
</div>

<style>
  .ones { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; margin-top: 8px; }
  .ones button { padding: 2px 9px; display: inline-flex; gap: 7px; align-items: center; background: var(--panel); }
  button.link { padding: 8px 0 0; }
  p button.link { padding: 0; }
</style>
