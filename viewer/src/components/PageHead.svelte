<script lang="ts">
  // The top of a page: its name, what it is about in a sentence or two, and the way to the primer.
  import type { Snippet } from 'svelte';
  import type { SectionDef } from '../lib/sections';
  import { sectionFor } from '../lib/learn';
  import { go } from '../lib/router.svelte';
  import Icon from './Icon.svelte';
  let { def, children, aside }: { def: SectionDef; children: Snippet; aside?: Snippet } = $props();
  const target = $derived(def.learn ? sectionFor(def.learn) : undefined);
</script>

<header class="pagehead">
  <div class="row"><h1>{def.title}</h1>{@render aside?.()}<span class="spacer"></span>
    {#if target}<button onclick={() => go('learn', target)}><Icon name="book" /> Background</button>{/if}</div>
  <p class="lead">{@render children()}</p>
</header>

<style>
  h1 { margin: 0; }
  .lead { margin: 8px 0 0; max-width: 78ch; }
</style>
