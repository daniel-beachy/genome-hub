<script lang="ts">
  // Says how many findings are hidden, never which, with the button that shows or hides them everywhere.
  import type { Snippet } from 'svelte';
  import { reveal, setReveal } from '../lib/reveal.svelte';
  import Icon from './Icon.svelte';
  let { children, more }: { children: Snippet; more?: Snippet } = $props();
</script>

<div class="sensitive small">
  <Icon name={reveal.on ? 'unlock' : 'lock'} size="1.5em" />
  <div>{@render children()}{@render more?.()}</div>
  <button onclick={() => setReveal(!reveal.on)}>{reveal.on ? 'Hide again' : 'Reveal all'}</button>
</div>

<style>
  .sensitive { display: flex; gap: 12px; align-items: center; background: var(--chip); border-radius: 6px; padding: 10px 14px; margin: 0 0 12px; }
  .sensitive > :global(svg) { color: var(--accent); }
  .sensitive > div { flex: 1; min-width: 0; max-width: 100ch; }
  .sensitive > button { flex: none; }
  @media (max-width: 600px) { .sensitive { flex-wrap: wrap; } .sensitive > div { flex-basis: 70%; } }
</style>
