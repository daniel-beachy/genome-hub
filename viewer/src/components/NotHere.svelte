<script lang="ts">
  // The line at the foot of a page naming the parts this release has no results for.
  import type { Manifest } from '../lib/data';
  import { missingParts, missingTitle } from '../lib/parts';
  import { go } from '../lib/router.svelte';
  import Icon from './Icon.svelte';
  let { m, page, qc }: { m: Manifest; page: string; qc?: any } = $props();
  const gone = $derived(missingParts(page, m, qc));
</script>

{#if gone.length}
  <p class="small not-here"><strong>{missingTitle(m)}:</strong> {gone.map((p) => p.title).join(', ')}.
    <button class="link" onclick={() => go('missing')}>What {gone.length === 1 ? 'it' : 'they'} would show <Icon name="right" /></button></p>
{/if}

<style>
  .not-here { margin: 0; color: var(--muted); border-top: 1px solid var(--border); padding-top: 12px; }
</style>
