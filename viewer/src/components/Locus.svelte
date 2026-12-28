<script lang="ts">
  // One chromosome lying on its side, to scale against chromosome 1, with this result's place marked: a small
  // cutting from the map on the Overview.
  import { CHROMOSOMES, bandAt } from '../lib/cytobands';
  let { chrom, pos }: { chrom: string; pos: number } = $props();
  const name = $derived(String(chrom).replace(/^chr/, ''));
  const c = $derived(CHROMOSOMES.find((x) => x.name === name));
  const W = 150, H = 9;
  const k = W / CHROMOSOMES[0].length;
  const uid = $props.id();
</script>

{#if c}
  <span class="locus" title={`Where it is: chromosome ${name}, band ${bandAt(name, pos)}. The bands are the same for everyone.`}>
    <svg width={c.length * k + 4} height={H + 6} aria-hidden="true">
      <clipPath id="lc-{uid}"><rect x="2" y="3" width={c.cen * k} height={H} rx={Math.min(H / 2, (c.cen * k) / 2)} /><rect x={2 + c.cen * k} y="3" width={(c.length - c.cen) * k} height={H} rx={H / 2} /></clipPath>
      <g clip-path="url(#lc-{uid})">{#each c.bands as b}<rect class="b{b.stain}" x={2 + b.start * k} y="3" width={(b.end - b.start) * k + 0.3} height={H} />{/each}</g>
      <rect class="mark" x={2 + pos * k - 1.5} y="0" width="3" height={H + 6} rx="1.5" />
    </svg>
    <span class="faint narrow">{name}{bandAt(name, pos)}</span>
  </span>
{/if}

<style>
  .locus { display: inline-flex; align-items: center; gap: 7px; font-size: 0.82rem; }
  svg { display: block; flex: none; }
  .bn { fill: var(--stain-0); } .b1 { fill: var(--stain-1); } .b2 { fill: var(--stain-2); } .b3 { fill: var(--stain-3); } .b4 { fill: var(--stain-4); }
  .bc { fill: var(--stain-2); } .bv { fill: var(--stain-1); } .bs { fill: var(--stain-0); opacity: 0.6; }
  .mark { fill: var(--mark); stroke: var(--panel); stroke-width: 0.75; }
</style>
