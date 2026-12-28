<script lang="ts">
  // Claude's findings (ADR-026 addendum): an AI-written, ranked list of what matters in this genome, plus a dated
  // log. It lives beside the releases (findings.json), checked by `wgs findings` against the newest release; this
  // page only renders text segments and citation chips (never raw HTML).
  import type { SectionDef } from '../lib/sections';
  import { go } from '../lib/router.svelte';
  import { OVERALL_PILL } from '../lib/evidence';
  import PageHead from '../components/PageHead.svelte';
  import Icon from '../components/Icon.svelte';

  let { doc, def }: { doc: any; def: SectionDef } = $props();
  const cm = $derived(Object.fromEntries((doc.citations ?? []).map((c: any) => [c.ref, c])));
  const changed = $derived((doc.citations ?? []).filter((c: any) => c.changed).length);
  // Group the blocks under their headings: one card per heading, the log last and quieter.
  const groups = $derived.by(() => {
    const out: { title: string; blocks: any[]; log: boolean }[] = [];
    for (const b of doc.blocks ?? []) {
      if (b.type === 'h') out.push({ title: b.text, blocks: [], log: /^findings log/i.test(b.text) });
      else (out.at(-1) ?? out[out.push({ title: '', blocks: [], log: false }) - 1]).blocks.push(b);
    }
    return out;
  });
  function open(c: any) {
    if (!c?.found || !c.page) return;
    if (c.table === 'highlights') {
      go('highlights');
      setTimeout(() => document.getElementById(`hl-${c.key}`)?.scrollIntoView({ behavior: 'smooth', block: 'center' }), 400);
    } else go(c.page);
  }
</script>

{#snippet segs(list: any[])}
  {#each list as s}
    {#if s.t === 'b'}<strong>{s.v}</strong>{:else if s.t === 'i'}<em>{s.v}</em>{:else if s.t === 'a' && s.href?.startsWith('https://')}<a href={s.href} target="_blank" rel="noreferrer" title="Outside source, not part of the release">{s.v} ↗</a>{:else if s.t === 'cite'}
      {@const c = cm[s.ref]}
      <button class="cite" class:missing={!c?.found} class:changed={c?.changed} onclick={() => open(c)}
        title={c?.found ? `${c.title} — ${c.overall ?? 'not graded'}${c.changed ? ' (changed since this was written)' : ''}` : `${s.ref} is not in the newest release`}>
        {#if c?.found}{c.title}{#if c.overall} <span class="pill {OVERALL_PILL[c.overall]}">{c.overall}</span>{/if}{:else}<Icon name="warn" /> {s.ref}{/if}</button>
    {:else}{s.v}{/if}
  {/each}
{/snippet}

<div class="page">
  <PageHead {def}>
    {#snippet aside()}<span class="pill opinion" title="Not produced by a rule: an AI's reading of the results">Opinion</span>{/snippet}
    An AI's ranked reading of your results: what may affect your life, what is good to know, and what
    is unusual about you, good and bad. Every point cites the results it rests on (the chips, with each result's
    current grade); trust the result and its grade over the wording here. Nothing here is a diagnosis.
  </PageHead>
  <div class="about small muted">
    <p>Written by {doc.author}{doc.written ? `, last reviewed ${doc.written}` : ''}; checked against release {doc.checked_against}.</p>
    <p>It stays current two ways. After every pipeline run the citations are re-checked
      automatically, and a chip turns amber if the result under it changed. When that happens, or when new research
      comes out, a Claude session reviews the list, edits it and adds a line to the log at the bottom.</p>
  </div>
  {#if doc.stale}
    <p class="small warnbox"><Icon name="warn" /> {changed || 'Some'} cited result{changed === 1 ? ' has' : 's have'} changed since this was written (amber chips). Treat those points as out of date until the list is reviewed.</p>
  {/if}
  {#if doc.problems?.length}
    <details class="small warnbox"><summary><Icon name="warn" /> {doc.problems.length} problem{doc.problems.length > 1 ? 's' : ''} found when checking the citations</summary>
      <ul>{#each doc.problems as p}<li>{p}</li>{/each}</ul></details>
  {/if}

  {#each groups as g}
    <section class="part" class:log={g.log}>
      <h2>{g.title}</h2>
      <div class="take">
        {#each g.blocks as b}
          {#if b.type === 'ul'}<ul>{#each b.items as it}<li>{@render segs(it)}</li>{/each}</ul>
          {:else}<p>{@render segs(b.segments)}</p>{/if}
        {/each}
      </div>
    </section>
  {/each}
</div>

<style>
  .page { display: grid; gap: 16px; }
  .opinion { color: var(--accent-2); background: color-mix(in srgb, var(--accent-2) 14%, transparent); }
  .about p { margin: 0 0 6px; max-width: 100ch; }
  .warnbox { margin: 0; background: color-mix(in srgb, var(--warn) 9%, transparent); border-radius: 6px; padding: 10px 14px; }
  .warnbox :global(svg) { color: var(--warn); }
  .warnbox ul { margin: 6px 0 0; padding-left: 18px; }
  .part { display: grid; grid-template-columns: 200px minmax(0, 1fr); gap: 4px 28px; border-top: 1px solid var(--border); padding-top: 16px; }
  .part h2 { font-size: 1.15rem; }
  .take { max-width: 76ch; }
  .take p, .take li { line-height: 1.65; }
  .take ul { list-style: none; margin: 0 0 12px; padding: 0; }
  .take li { padding: 10px 0; border-top: 1px solid var(--border); }
  .take li:first-child { border-top: 0; padding-top: 0; }
  .log { color: var(--muted); font-size: 0.9rem; }
  .cite { display: inline; padding: 1px 7px; margin: 0 1px; border-radius: 4px; font-size: 0.85em; line-height: 1.5;
    background: var(--chip); border: 1px solid var(--border); color: var(--text); white-space: normal; text-align: left; }
  .cite:hover { border-color: var(--accent); }
  .cite .pill { font-size: 0.78rem; margin-left: 4px; }
  .cite.changed { border-color: var(--warn); }
  .cite.missing { color: var(--warn); }
  @media (max-width: 900px) { .part { grid-template-columns: minmax(0, 1fr); } }
</style>
