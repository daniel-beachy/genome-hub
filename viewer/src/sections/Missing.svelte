<script lang="ts">
  // Everything this release has no results for, page by page, with what it would show and what it needs (lib/parts.ts).
  import type { Manifest } from '../lib/data';
  import { SECTION_DEFS } from '../lib/sections';
  import { hasPage, missingParts, missingTitle } from '../lib/parts';
  import { sectionFor } from '../lib/learn';
  import { go } from '../lib/router.svelte';
  import Icon from '../components/Icon.svelte';

  let { m, qc, status = [], focus = '' }: { m: Manifest; qc?: any; status?: any[]; focus?: string } = $props();
  const whole = $derived(SECTION_DEFS.filter((s) => !hasPage(s.id, m)));
  const partial = $derived(SECTION_DEFS.map((s) => ({ s, parts: missingParts(s.id, m, qc) })).filter((x) => x.parts.length));
  const asked = $derived(SECTION_DEFS.find((s) => s.id === focus));
  // What `wgs doctor` said about the input files behind a page ("+ extra | - missing kind (why)").
  const files = (id?: string) => {
    const st = status.find((x) => x.id === id);
    return m.truth_set || !st ? '' : [st.detail, st.note].filter(Boolean).join(' · ');
  };
</script>

<div class="wrap">
  <h1>{missingTitle(m)}</h1>
  {#if asked}<p class="lead"><strong>{asked.title}</strong> has no results here. Below is what it would show.</p>{/if}
  <p class="lead">{#if m.truth_set}The demo is built from a published list of {m.sample}’s variants, without the sequencing reads they came from, so anything
    read straight from the reads is left out. So are the steps that take hours. With a full set of files, all of this is filled in.{:else}These results
    need files or steps this release didn’t have. Everything else is in the menu.{/if}</p>

  {#if !whole.length && !partial.length}<p>Nothing is missing: this release has results for every page.</p>{/if}

  {#each whole as s (s.id)}
    <section class:asked={s.id === focus}>
      <h2><Icon name={s.icon} /> {s.title} <span class="faint small">the whole page</span></h2>
      <p>{s.blurb}</p>
      {#if s.evidence}<p class="small muted">Worked out from: {s.evidence}</p>{/if}
      {#if files(s.module)}<p class="small faint">Your files: {files(s.module)}</p>{/if}
      {#if s.learn && sectionFor(s.learn)}<button class="link small" onclick={() => go('learn', sectionFor(s.learn!)!)}>Read the background <Icon name="right" /></button>{/if}
    </section>
  {/each}
  {#each partial as { s, parts } (s.id)}
    <section>
      <h2><Icon name={s.icon} /> {s.title} <button class="link small" onclick={() => go(s.id)}>Open what it has <Icon name="right" /></button></h2>
      <dl>{#each parts as p (p.id)}<div><dt>{p.title}</dt><dd>{p.shows} <span class="faint">Needs {p.needs}.</span></dd></div>{/each}</dl>
      {#if files(s.module)}<p class="small faint">Your files: {files(s.module)}</p>{/if}
    </section>
  {/each}
</div>

<style>
  .wrap { max-width: 860px; }
  .lead { margin-bottom: 10px; }
  section { border-top: 1px solid var(--border); padding: 16px 0 8px; margin-top: 14px; }
  section.asked { border-top: 3px solid var(--mark); }
  h2 { font-size: 1.12rem; display: flex; flex-wrap: wrap; gap: 4px 9px; align-items: baseline; }
  h2 .small { font-stretch: 100%; font-weight: 400; }
  dl { margin: 0; display: grid; gap: 10px; }
  dl > div { display: grid; grid-template-columns: 220px minmax(0, 1fr); gap: 2px 20px; }
  dt { font-weight: 600; } dd { margin: 0; color: var(--muted); }
  @media (max-width: 640px) { dl > div { grid-template-columns: 1fr; } }
</style>
