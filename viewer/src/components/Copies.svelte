<script lang="ts">
  // Your two copies of a chromosome, side by side, with the ones that carry the change marked. Which of the two carries
  // it isn't known from one variant, so a single mark is always on the left.
  let { n, title = '' }: { n: number; title?: string } = $props();
</script>

<svg class="copies" width="19" height="26" viewBox="0 0 19 26" role={title ? 'img' : undefined} aria-label={title || undefined} aria-hidden={title ? undefined : 'true'}>
  {#if title}<title>{title}</title>{/if}
  {#each [1, 11] as x, i}
    <rect class="arm" {x} y="0" width="7" height="10" rx="3.5" /><rect class="arm" {x} y="10" width="7" height="16" rx="3.5" />
    {#if n > i}<rect class="mark" x={x - 1} y="15" width="9" height="4" rx="2" />{/if}
  {/each}
</svg>

<style>
  .copies { display: block; flex: none; }
  .arm { fill: var(--stain-2); }
  .mark { fill: var(--mark); }
</style>
