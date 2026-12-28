<script lang="ts">
  import { reveal, sensitiveVariants, variantKey } from '../lib/reveal.svelte';
  // "What changed": each release stores a diff against the one before it (src/wgs/diff.py).
  // This shows why your results moved: a knowledge source updated, the evidence model changed, or your data did.
  import type { Index, Manifest, ReleaseEntry } from '../lib/data';
  import { loadManifest, loadDoc } from '../lib/data';
  import { dateTime, int } from '../lib/format';
  import { go } from '../lib/router.svelte';
  import { CLASS_LABEL, OVERALL_PILL } from '../lib/evidence';
  import type { SectionDef } from '../lib/sections';
  import Card from '../components/Card.svelte';
  import PageHead from '../components/PageHead.svelte';
  import SensitiveNote from '../components/SensitiveNote.svelte';
  import Icon from '../components/Icon.svelte';
  import Explain from '../components/Explain.svelte';
  import Term from '../components/Term.svelte';

  let { m, def, index }: { m: Manifest; def: SectionDef; index: Index } = $props();

  const releases = $derived(index.releases.filter((r) => r.sample === m.sample));
  let pickedId = $state('');
  const picked = $derived(releases.find((r) => r.id === (pickedId || m.id)) ?? releases[0]);

  const load = $derived(picked ? loadManifest(picked).then(async (mm) => ({ mm, ch: await loadDoc<any>(mm, 'changes'), k: await loadDoc<any>(mm, 'knowledge'),
    // without the list of hidden findings no variant may be named, so a failure here must not pass as "none"
    secret: await sensitiveVariants(mm).catch(() => null) })) : Promise.resolve(null));

  const FIELD: Record<string, string> = {
    category: 'ClinVar classification', clinvar_stars: 'ClinVar review stars', evidence_level: 'Evidence grade',
    call_level: 'Call confidence', overall: 'Overall grade', gene_validity: 'Gene–disease validity (ClinGen)', section: 'Dashboard section',
  };
  const SECTION: Record<string, string> = { health: 'Health', carrier: 'Carrier', pgx: 'Medicines', traits: 'Traits' };
  const cls = (c: string | null) => (c ? CLASS_LABEL[c] ?? c : 'not in ClinVar');
  const fmt = (f: string, v: any) => (v == null ? 'none' : f === 'clinvar_stars' ? `${v}★` : f === 'category' ? cls(v) : f === 'section' ? SECTION[v] ?? v : String(v));
  const where = (r: any) => r.rsid ?? `${r.chrom}:${r.pos}`;
  const masked = (r: any) => r.sensitive && !reveal.on;
  // The reclassified variants carry no flag of their own: hide those behind a sensitive finding, in this release or gone from it.
  function secretVariants(ch: any, secret: Record<string, string> | null) {
    const said = [...ch.claims.added, ...ch.claims.removed, ...ch.claims.changed].filter((r: any) => r.sensitive);
    const keys = new Set([...Object.keys(secret ?? {}), ...said.map((r: any) => String(r.claim_id).split(':')[1])]);
    const rsids = new Set(said.map((r: any) => r.rsid).filter(Boolean));
    return (r: any) => !secret || keys.has(variantKey(r)) || (r.rsid && rsids.has(r.rsid));
  }
  const jump = (id: string) => document.getElementById(id)?.scrollIntoView({ block: 'start' });
  let showReworded = $state(false);

  // Why a change happened (diff.why): the knowledge sources it rests on that moved, or the grading rules; neither
  // means the analysis itself changed.
  function because(r: any, ch: any, k: any): string {
    if (!r.why) return '';
    if (!r.why.length) return 'the analysis itself changed (code or settings), not the knowledge it uses';
    return r.why.map((w: string) => w === 'evidence_model'
      ? `grading rules v${ch.evidence_model?.[0] ?? '?'} → v${ch.evidence_model?.[1]}`
      : `${k?.sources?.[w]?.title ?? w} ${ch.knowledge?.[w]?.[0] ?? 'new'} → ${ch.knowledge?.[w]?.[1] ?? 'removed'}`).join('; ');
  }
  const RES_FIELD: Record<string, string> = {
    diplotype: 'Type (diplotype)', phenotype: 'Effect', activity_score: 'Activity score', percentile: 'Percentile',
    agreement: 'Studies agree?', overall: 'Overall grade', share: 'Share of your DNA', detected: 'Detected',
    haplogroup: 'Haplogroup', status: 'Result',
  };
  const resFmt = (f: string, v: any) => v == null ? 'none' : f === 'percentile' ? `${Math.round(v)}th`
    : f === 'share' ? `${(v * 100).toFixed(1)}%` : f === 'detected' ? (v ? 'yes' : 'no') : String(v).replaceAll('_', ' ');

  // Word-level diff (LCS) so a wording update highlights only the words that changed.
  function wordDiff(a: string, b: string): { t: string; k: 'same' | 'del' | 'add' }[] {
    const x = (a ?? '').split(/(\s+)/), y = (b ?? '').split(/(\s+)/);
    const L = Array.from({ length: x.length + 1 }, () => new Uint16Array(y.length + 1));
    for (let i = x.length - 1; i >= 0; i--)
      for (let j = y.length - 1; j >= 0; j--) L[i][j] = x[i] === y[j] ? L[i + 1][j + 1] + 1 : Math.max(L[i + 1][j], L[i][j + 1]);
    const out: { t: string; k: 'same' | 'del' | 'add' }[] = [];
    const push = (t: string, k: 'same' | 'del' | 'add') => (out.at(-1)?.k === k ? (out.at(-1)!.t += t) : out.push({ t, k }));
    let i = 0, j = 0;
    while (i < x.length && j < y.length) {
      if (x[i] === y[j]) { push(x[i], 'same'); i++; j++; }
      else if (L[i + 1][j] >= L[i][j + 1]) push(x[i++], 'del');
      else push(y[j++], 'add');
    }
    while (i < x.length) push(x[i++], 'del');
    while (j < y.length) push(y[j++], 'add');
    return out;
  }
</script>

{#snippet words(a: string, b: string)}{#each wordDiff(a, b) as seg}{#if seg.k === 'del'}<del>{seg.t}</del>{:else if seg.k === 'add'}<ins>{seg.t}</ins>{:else}{seg.t}{/if}{/each}{/snippet}

{#snippet change(word: string, r: any, ch: any, k: any)}
  <li class="ch">
    <span class="pill kind">{word}</span>
    {#if masked(r)}<div class="faint"><Icon name="lock" /> sensitive finding</div>{:else}
      <div class="body">
        <div class="top"><strong>{r.gene ?? r.subject}</strong> <span class="mono faint">{word === 'regraded' || word === 'reworded' ? where(r) : r.rsid ?? ''}</span>
          <span class="muted">{r.category_label}</span> <span class="faint">{SECTION[r.section] ?? r.section}</span></div>
        {#if word === 'new'}<div class="muted">{r.statement}</div>
        {:else if word === 'gone'}<div class="muted">No longer reported (e.g. reclassified as benign or withdrawn).</div>
        {:else if word === 'reworded'}<div class="muted">{@render words(r.fields.statement?.[0], r.fields.statement?.[1])}</div>
        {:else}
          {#each Object.entries(r.fields as Record<string, [any, any]>) as [f, [a, b]]}
            {#if f === 'statement'}<div class="muted wd">{@render words(a, b)}</div>
            {:else}<div>{FIELD[f] ?? f}: <span class="old">{fmt(f, a)}</span> <Icon name="arrow" size="0.9em" label="now" /> <strong>{fmt(f, b)}</strong></div>{/if}
          {/each}
        {/if}
        {#if r.why && word !== 'reworded'}<div class="why">Because: {because(r, ch, k)}</div>{/if}
      </div>
      {#if word !== 'gone'}<span class="now"><span class="faint">Now</span> <span class="pill {OVERALL_PILL[r.overall]}">{r.overall}</span></span>{/if}
    {/if}
  </li>
{/snippet}

<div class="grid">
  <PageHead {def}>Genomic knowledge keeps moving. Each release records exactly how your results differ from the release before it — and why.</PageHead>

  <Explain learn="Keeping results current">
    <p>Your DNA does not change, but what science knows about it does. When you run <code>wgs refresh</code>, the tool downloads the newest ClinVar, gene and population data, then re-grades every finding. A new release is created only if something actually changed, and this page shows the difference: which knowledge sources moved to a new version, which findings appeared or disappeared, and which of your variants were <strong>reclassified</strong> (for example from “uncertain” to “benign”). Each change says <em>why</em>: the source update it rests on, a change in the grading rules, or a change in the analysis itself.</p>
  </Explain>

  <div class="timeline" role="group" aria-label="Releases">
    {#each releases as r (r.id)}
      <button class="rel" class:on={picked?.id === r.id} aria-pressed={picked?.id === r.id} onclick={() => (pickedId = r.id)}>
        <span class="dot"></span>
        <span class="mono small">{r.id}{r.id === index.latest ? ' · latest' : ''}</span>
        <span class="small muted">{(r as any).summary ?? (r.previous ? '' : 'First release.')}</span>
      </button>
    {/each}
  </div>

  {#await load}
    <p class="muted">Loading…</p>
  {:then data}
    {#if data}
      {@const ch = data.ch}
      {#if !ch}
        <Card><p class="muted">This release was made before change-tracking existed, so there is nothing to compare.</p></Card>
      {:else if ch.first}
        <Card title="First release"><p class="muted">Nothing to compare against yet. The next time knowledge is refreshed (or the pipeline changes), this page will show what moved.</p></Card>
      {:else}
        {@const cc = ch.claims.counts ?? {}}
        {@const listed = ch.claims.added.length + ch.claims.removed.length + ch.claims.changed.length}
        <div class="ledger" role="group" aria-label="On this page">
          <button onclick={() => jump('why')}><b>{Object.keys(ch.knowledge).length}</b>knowledge sources updated</button>
          <button disabled={!listed} onclick={() => jump('findings')}><b>+{cc.added ?? 0}</b>new findings</button>
          <button disabled={!listed} onclick={() => jump('findings')}><b>−{cc.removed ?? 0}</b>findings no longer reported</button>
          <button disabled={!listed} onclick={() => jump('findings')}><b>{cc.regraded ?? cc.changed ?? 0}</b>findings regraded{cc.regraded != null ? ` · ${int(cc.changed - cc.regraded)} wording update${cc.changed - cc.regraded === 1 ? '' : 's'}` : ''}</button>
          <button disabled={!ch.reclassified.count} onclick={() => jump('reclassified')}><b>{int(ch.reclassified.count)}</b>ClinVar reclassifications</button>
        </div>

        <Card id="why" title="Why things moved" subtitle={`Compared with release ${ch.previous}`}>
          <table class="small">
            <thead><tr><th>Source</th><th>Before</th><th>After</th></tr></thead>
            <tbody>
              {#each Object.entries(ch.knowledge as Record<string, [string, string]>) as [src, [a, b]]}
                <tr><td>{data.k?.sources?.[src]?.title ?? src}</td><td class="mono date">{a ?? 'not used'}</td><td class="mono date">{b ?? 'removed'}</td></tr>
              {:else}<tr><td colspan="3" class="muted">No knowledge source changed version.</td></tr>{/each}
              {#if ch.evidence_model}<tr><td>Evidence model (grading rules)</td><td class="mono">v{ch.evidence_model[0] ?? '?'}</td><td class="mono">v{ch.evidence_model[1]}</td></tr>{/if}
            </tbody>
          </table>
          {#if ch.claims.note}<p class="small faint">{ch.claims.note}</p>{/if}
        </Card>

        {@const regraded = ch.claims.changed.filter((r: any) => (r.kind ?? 'regraded') === 'regraded')}
        {@const reworded = ch.claims.changed.filter((r: any) => r.kind === 'reworded')}
        {#if listed}
          {@const nSens = [...ch.claims.added, ...ch.claims.removed, ...ch.claims.changed].filter((r: any) => r.sensitive).length}
          <Card id="findings" title="Your findings" subtitle="Graded claims that were added, removed or regraded. Wording-only updates (new condition names, updated submission counts) are folded away below.">
            {#if nSens}
              <SensitiveNote>{nSens} of these changes involve{nSens === 1 ? 's' : ''} sensitive findings and {nSens === 1 ? 'is' : 'are'} masked until you choose to look. None is a diagnosis.</SensitiveNote>
            {/if}
            <ul class="rules small">
              {#each regraded as r}{@render change('regraded', r, ch, data.k)}{/each}
              {#each ch.claims.added as r}{@render change('new', r, ch, data.k)}{/each}
              {#each ch.claims.removed as r}{@render change('gone', r, ch, data.k)}{/each}
              {#if reworded.length}
                <li><button aria-expanded={showReworded} onclick={() => (showReworded = !showReworded)}>{showReworded ? 'Hide' : 'Show'} {int(cc.changed - (cc.regraded ?? 0))} wording-only update{cc.changed - (cc.regraded ?? 0) === 1 ? '' : 's'}</button>
                  <span class="faint"> — same grade, but ClinVar's text changed (e.g. a condition renamed or a new lab submission).</span></li>
                {#if showReworded}{#each reworded as r}{@render change('reworded', r, ch, data.k)}{/each}{/if}
              {/if}
            </ul>
            {#if (cc.added ?? 0) + (cc.removed ?? 0) + (cc.changed ?? 0) > listed}
              <p class="small faint">Showing the first 500 of each kind.</p>{/if}
          </Card>
        {/if}

        {#if ch.results?.count}
          <Card title="Other results" subtitle="Results that aren’t graded findings but can still move: medicine-gene types, polygenic percentiles, ancestry, haplogroups, hard-to-read genes and repeats. Small number wobbles (under 1 percentile point) aren’t counted.">
            <ul class="rules small tall">
              {#each ch.results.items as r}
                <li class="ch"><span class="pill kind">{r.kind === 'added' ? 'new' : r.kind === 'removed' ? 'gone' : 'changed'}</span>
                  {#if masked(r)}<div class="faint"><Icon name="lock" /> sensitive result</div>{:else}
                    <div class="body"><div class="top"><strong>{r.name ?? r.key}</strong> <span class="faint">{r.label}</span></div>
                      {#if r.kind === 'changed'}{#each Object.entries(r.fields as Record<string, [any, any]>) as [f, [a, b]]}<div>{RES_FIELD[f] ?? f}: <span class="old">{resFmt(f, a)}</span> <Icon name="arrow" size="0.9em" label="now" /> <strong>{resFmt(f, b)}</strong></div>{/each}{:else}<div class="muted">{r.kind === 'added' ? 'Newly reported.' : 'No longer reported.'}</div>{/if}
                      <div class="why">Because: {because(r, ch, data.k)}</div></div>{/if}</li>
              {/each}
            </ul>
          </Card>
        {/if}

        {#if ch.reclassified.count}
          {@const isSecret = secretVariants(ch, data.secret)}
          {@const first = ch.reclassified.items.slice(0, 200)}
          {@const open = first.filter((r: any) => reveal.on || !isSecret(r))}
          <Card id="reclassified" title="ClinVar reclassifications among your variants" subtitle="Every variant you carry whose ClinVar class changed — including the many benign ones that never become findings.">
            <div class="reclass">
              <table class="small">
                <thead><tr><th>Before</th><th>After</th><th class="num">Variants</th></tr></thead>
                <tbody>{#each ch.reclassified.by_change as b}<tr><td>{cls(b.old === 'not in ClinVar' ? null : b.old)}</td><td>{cls(b.new === 'not in ClinVar' ? null : b.new)}</td><td class="num">{int(b.n)}</td></tr>{/each}</tbody>
              </table>
              <div class="tall">
                {#if first.length > open.length}<p class="small muted"><Icon name="lock" /> {int(first.length - open.length)} of these {first.length - open.length === 1 ? 'variants belongs' : 'variants belong'} to a sensitive finding and {first.length - open.length === 1 ? 'is' : 'are'} not named here until you reveal {first.length - open.length === 1 ? 'it' : 'them'}.</p>{/if}
                {#if open.length}<table class="small opens">
                  <thead><tr><th>Variant</th><th>Gene</th><th>Before</th><th>After</th></tr></thead>
                  <tbody>
                    {#each open as r}
                      <tr class="r" onclick={() => go('variants', where(r))}><td><button class="link mono" onclick={(e) => { e.stopPropagation(); go('variants', where(r)); }}>{where(r)}</button></td><td class="o">{r.gene ?? ''}</td>
                        <td data-label="Before">{cls(r.old_class)} {r.old_stars != null ? `${r.old_stars}★` : ''}</td><td data-label="After">{cls(r.new_class)} {r.new_stars != null ? `${r.new_stars}★` : ''}</td></tr>
                    {/each}
                  </tbody>
                </table>{/if}
              </div>
            </div>
            {#if ch.reclassified.review_changed || ch.reclassified.detail_changed}<p class="small muted also">Also: {int(ch.reclassified.review_changed ?? 0)} variant{ch.reclassified.review_changed === 1 ? '' : 's'} kept {ch.reclassified.review_changed === 1 ? 'its' : 'their'} class but changed review status (<Term t="Review stars" label="stars" />), and {int(ch.reclassified.detail_changed ?? 0)} changed only in wording (for example “Benign” → “Benign/Likely benign”). These are not counted as reclassifications.</p>{/if}
            {#if ch.reclassified.count > 200}<p class="small faint">Showing 200 of {int(ch.reclassified.count)}, pathogenic-related first. Query the full set in the SQL tab by comparing two releases’ annotations tables.</p>{/if}
          </Card>
        {/if}
      {/if}
      <p class="small faint">Release created {dateTime(data.mm.created)} · pipeline v{data.mm.pipeline_version} · evidence model v{data.mm.knowledge?.evidence_model ?? '?'}</p>
    {/if}
  {/await}
</div>

<style>
  .timeline { display: flex; flex-direction: column; border-left: 2px solid var(--border); margin-left: 6px; }
  .rel { display: grid; grid-template-columns: 14px 240px minmax(0, 1fr); gap: 12px; align-items: baseline; text-align: left; background: none; border: 0; border-radius: 0 6px 6px 0; padding: 8px 12px 8px 0; margin-left: -7px; overflow-wrap: anywhere; }
  .rel:hover, .rel.on { background: linear-gradient(90deg, transparent 7px, var(--panel) 7px); }
  .dot { width: 12px; height: 12px; border-radius: 50%; background: var(--border); box-shadow: 0 0 0 3px var(--bg); }
  .rel.on .dot { background: var(--mark); }
  .ledger button:disabled { cursor: default; }
  .ledger button:disabled:hover { color: var(--muted); }
  /* Each change: what happened, to what, and the grade it has now. New or gone is neither good nor bad news. */
  .ch { display: grid; grid-template-columns: 76px minmax(0, 1fr) auto; gap: 4px 14px; align-items: start; }
  .kind { justify-self: start; }
  .body { max-width: 100ch; }
  .top strong { font-size: 1rem; }
  .top > span { margin-left: 4px; }
  .now { white-space: nowrap; }
  .now .pill { margin-left: 8px; }
  .old { text-decoration: line-through; color: var(--faint); }
  del { color: var(--faint); text-decoration: line-through; }
  ins { margin-left: 2px; padding: 0 1px; color: var(--text); text-decoration: underline; text-decoration-color: var(--accent); text-decoration-thickness: 2px; text-underline-offset: 3px; background: color-mix(in srgb, var(--accent) 14%, transparent); }
  .wd { margin-top: 4px; }
  .why { margin-top: 4px; font-size: 0.92em; color: var(--muted); }
  .reclass { display: grid; grid-template-columns: minmax(0, 2fr) minmax(0, 3fr); gap: 12px 32px; align-items: start; }
  .date { white-space: nowrap; }
  .tall { max-height: 460px; overflow: auto; }
  .also { margin-top: 12px; }
  @media (max-width: 700px) {
    .rel { grid-template-columns: 14px minmax(0, 1fr); }
    .rel > :last-child { grid-column: 2; }
    .ch { grid-template-columns: minmax(0, 1fr) auto; }
    .ch > .body, .ch > .faint { grid-column: 1 / -1; grid-row: 2; }
    .reclass { grid-template-columns: minmax(0, 1fr); }
  }
</style>
