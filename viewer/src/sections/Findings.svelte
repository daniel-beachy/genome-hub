<script lang="ts">
  // Claude's findings (ADR-026 addendum): an AI-written, ranked list of what matters in this genome, plus a dated
  // log. It lives beside the releases (findings.json), checked by `wgs findings` against the newest release; this
  // page only renders text segments and citation chips (never raw HTML).
  import type { SectionDef } from '../lib/sections';
  import { go } from '../lib/router.svelte';
  import { OVERALL_PILL } from '../lib/evidence';
  import Card from '../components/Card.svelte';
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
        {#if c?.found}{c.title}{#if c.overall} <span class="pill {OVERALL_PILL[c.overall]}">{c.overall}</span>{/if}{:else}⚠ {s.ref}{/if}</button>
    {:else}{s.v}{/if}
  {/each}
{/snippet}

<div class="page">
  <Card title={def.title} subtitle={`Written by ${doc.author}${doc.written ? `, last reviewed ${doc.written}` : ''}; checked against release ${doc.checked_against}.`}>
    {#snippet aside()}<span class="pill opinion" title="Not produced by a rule: an AI's reading of the results">Opinion</span>{/snippet}
    <p class="note">An AI's ranked reading of your results: what may affect your life, what is good to know, and what
      is unusual about you, good and bad. Every point cites the results it rests on (the chips, with each result's
      current grade); trust the result and its grade over the wording here. Nothing here is a diagnosis.</p>
    <p class="small muted">It stays current two ways. After every pipeline run the citations are re-checked
      automatically, and a chip turns amber if the result under it changed. When that happens, or when new research
      comes out, a Claude session reviews the list, edits it and adds a line to the log at the bottom.</p>
    {#if doc.stale}
      <p class="small warnbox">⚠ {changed || 'Some'} cited result{changed === 1 ? ' has' : 's have'} changed since this was written (amber chips). Treat those points as out of date until the list is reviewed.</p>
    {/if}
    {#if doc.problems?.length}
      <details class="small warnbox"><summary>⚠ {doc.problems.length} problem{doc.problems.length > 1 ? 's' : ''} found when checking the citations</summary>
        <ul>{#each doc.problems as p}<li>{p}</li>{/each}</ul></details>
    {/if}
  </Card>

  {#each groups as g}
    <Card title={g.title}>
      <div class="take" class:log={g.log}>
        {#each g.blocks as b}
          {#if b.type === 'ul'}<ul>{#each b.items as it}<li>{@render segs(it)}</li>{/each}</ul>
          {:else}<p>{@render segs(b.segments)}</p>{/if}
        {/each}
      </div>
    </Card>
  {/each}
</div>

<style>
  .opinion { color: var(--accent-2); background: color-mix(in srgb, var(--accent-2) 14%, transparent); }
  .note { margin: 0 0 10px; color: var(--muted); border-left: 3px solid var(--accent-2); padding-left: 10px; }
  .warnbox { background: color-mix(in srgb, var(--warn) 9%, transparent); border: 1px solid color-mix(in srgb, var(--warn) 35%, transparent); border-radius: 10px; padding: 8px 12px; }
  .warnbox ul { margin: 6px 0 0; padding-left: 18px; }
  .take { max-width: 80ch; }
  .take h4 { margin: 14px 0 4px; }
  .take p, .take li { line-height: 1.6; }
  .take ul { padding-left: 20px; }
  .cite { display: inline; padding: 0 6px; margin: 0 1px; border-radius: 8px; font-size: 0.85em; line-height: 1.5;
    background: var(--chip); border: 1px solid var(--border); color: var(--text); white-space: normal; }
  .cite:hover { border-color: var(--accent); }
  .cite .pill { font-size: 0.72rem; padding: 0 6px; }
  .cite.changed { border-color: var(--warn); }
  .cite.missing { color: var(--warn); }
  .page { display: grid; gap: 16px; }
  .note { font-size: 0.95rem; }
  .take.log { color: var(--muted); font-size: 0.9rem; }
  .take li + li { margin-top: 6px; }
</style>
