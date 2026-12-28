<script lang="ts">
  // The 23 pairs of chromosomes, drawn to scale and lined up at the centromere the way a lab lays out a karyotype,
  // with each graded result marked at its place. A mark on one copy spans one chromosome of the pair, a mark on both
  // spans both; the stronger its grade, the heavier the mark.
  import { CHROMOSOMES, type Chromosome } from '../lib/cytobands';
  import type { Mark } from '../lib/marks';
  import { GRADE_ORDER } from '../lib/marks';

  let { marks, selected = '', sex, hasXY, counts, onselect }: {
    marks: Mark[]; selected?: string; sex?: string; hasXY: boolean; counts: Record<string, number>; onselect: (chrom: string) => void;
  } = $props();

  let width = $state(0);
  const cols = $derived(width >= 700 ? 12 : 6);
  const cell = $derived(width / cols);
  const scale = $derived((cols === 12 ? 1.1 : 0.7) / 1e6);
  const w = $derived(cell > 84 ? 13 : cell > 60 ? 10.5 : 9);
  const gap = $derived(w > 11 ? 5 : 3.5);
  const labels = $derived(cell >= 68);
  const PAD = 4;

  const chr = (n: string) => CHROMOSOMES.find((c) => c.name === n)!;
  interface Pair { id: string; name: string; copies: Chromosome[]; ghost: boolean; note: string }
  const pairs = $derived.by<Pair[]>(() => {
    const out: Pair[] = CHROMOSOMES.slice(0, 22).map((c) => ({ id: c.name, name: c.name, copies: [c, c], ghost: false, note: '' }));
    const xx = sex === 'XX';
    out.push({ id: 'XY', name: xx ? 'X' : 'X Y', copies: xx ? [chr('X'), chr('X')] : [chr('X'), chr('Y')], ghost: !hasXY,
      note: hasXY ? '' : 'not in this release' });
    return out;
  });
  const rows = $derived(Array.from({ length: Math.ceil(pairs.length / cols) }, (_, i) => pairs.slice(i * cols, (i + 1) * cols)));
  const pairOf = (m: Mark) => (m.chrom === 'X' || m.chrom === 'Y' ? 'XY' : m.chrom);
  const byPair = $derived.by(() => {
    const o: Record<string, Mark[]> = {};
    for (const m of marks) (o[pairOf(m)] ??= []).push(m);
    return o;
  });
  const HEIGHT: Record<string, number> = { Strong: 4.5, Moderate: 3, Limited: 1.5 };
  // weakest first, so the strongest lie on top
  const painted = (l: Mark[]) => [...l].sort((a, b) => GRADE_ORDER.indexOf(b.overall) - GRADE_ORDER.indexOf(a.overall));

  /** Which copies a mark covers: [first, last] index into the pair. On the X and Y each has its own chromosome. */
  const span = (p: Pair, m: Mark): [number, number] =>
    p.id === 'XY' && p.copies[0] !== p.copies[1] ? (m.chrom === 'Y' ? [1, 1] : [0, 0]) : m.copies === 1 ? [0, 0] : [0, 1];

  /** Labels for the highlights, pushed apart so they never overlap. */
  function labelled(list: Mark[], y: (m: Mark) => number, min: number, max: number) {
    const seen = new Set<string>();
    const out = list.filter((m) => m.highlight && !seen.has(m.gene) && seen.add(m.gene)).map((m) => ({ m, at: y(m), y: y(m) }));
    out.sort((a, b) => a.y - b.y);
    for (let i = 0; i < out.length; i++) out[i].y = Math.max(out[i].y, i ? out[i - 1].y + 12 : min);
    for (let i = out.length - 1; i >= 0; i--) out[i].y = Math.min(out[i].y, i < out.length - 1 ? out[i + 1].y - 12 : max);
    return out;
  }
  const describe = (p: Pair) => {
    const n = byPair[p.id]?.length ?? 0;
    return `Chromosome ${p.name.replace(' ', ' and ')}: ${p.ghost ? 'not in this release' : n ? `${n} result${n === 1 ? '' : 's'} marked` : 'nothing marked'}`;
  };
</script>

<div class="kg" bind:clientWidth={width}>
  {#if width}
    {#each rows as row}
      {@const up = Math.max(...row.flatMap((p) => p.copies.map((c) => c.cen)))}
      {@const down = Math.max(...row.flatMap((p) => p.copies.map((c) => c.length - c.cen)))}
      {@const h = (up + down) * scale + PAD * 2}
      <div class="line" style:grid-template-columns="repeat({cols}, minmax(0, 1fr))">
        {#each row as p (p.id)}
          {@const list = byPair[p.id] ?? []}
          {@const x0 = labels ? 4 : (cell - w * 2 - gap) / 2}
          {@const yOf = (m: Mark) => PAD + (up - (m.chrom === 'Y' ? p.copies[1] : p.copies[0]).cen + m.pos) * scale}
          <button class="pair" class:on={selected === p.id} class:ghost={p.ghost} disabled={p.ghost} aria-pressed={selected === p.id}
            aria-label={describe(p)} title={`${describe(p)}${counts[p.id] ? `\n${counts[p.id].toLocaleString('en-US')} differences from the reference` : ''}`}
            onclick={() => onselect(p.id)}>
            <svg width={cell} height={h} aria-hidden="true">
              {#each p.copies as c, i}
                {@const x = x0 + i * (w + gap)}
                {@const top = PAD + (up - c.cen) * scale}
                {@const id = `kg-${p.id}-${i}`}
                <clipPath {id}>
                  <rect {x} y={top} width={w} height={c.cen * scale} rx={Math.min(w / 2, (c.cen * scale) / 2)} />
                  <rect {x} y={top + c.cen * scale} width={w} height={(c.length - c.cen) * scale} rx={w / 2} />
                </clipPath>
                {#if p.ghost}
                  <rect class="outline" {x} y={top} width={w} height={c.cen * scale} rx={w / 2} />
                  <rect class="outline" {x} y={top + c.cen * scale} width={w} height={(c.length - c.cen) * scale} rx={w / 2} />
                {:else}
                  <g clip-path="url(#{id})">
                    {#each c.bands as b}
                      <rect class="b{b.stain}" {x} y={top + b.start * scale} width={w} height={(b.end - b.start) * scale + 0.3} />
                    {/each}
                  </g>
                {/if}
              {/each}
              {#each painted(list) as mk (mk.id)}
                {@const [a, b] = span(p, mk)}
                {@const mh = HEIGHT[mk.overall] ?? 1}
                <rect class="mark {mk.overall}" x={x0 + a * (w + gap) - 2.5} width={(b - a) * (w + gap) + w + 5} y={yOf(mk) - mh / 2} height={mh} rx={mh / 2} />
              {/each}
              {#if labels}
                {#each labelled(list, yOf, PAD + 5, h - PAD) as l (l.m.id)}
                  {@const x = x0 + w * 2 + gap}
                  <path class="lead" d={`M${x + 2.5},${l.at}L${x + 6},${l.y}`} />
                  <text class="gene" x={x + 7.5} y={l.y + 3.5}>{l.m.gene}</text>
                {/each}
              {/if}
            </svg>
            <span class="name" style:padding-left={labels ? `${x0}px` : '0'} style:text-align={labels ? 'left' : 'center'}>{p.name}{#if p.note}<small class="narrow">{p.note}</small>{/if}</span>
          </button>
        {/each}
      </div>
    {/each}
  {/if}
</div>

<style>
  .kg { display: grid; gap: 14px; min-height: 420px; align-content: start; }
  .line { display: grid; }
  .pair { background: none; border: 0; border-radius: 6px; padding: 0 0 4px; min-width: 0; display: block; text-align: left; color: var(--muted); }
  .pair:hover:not(:disabled), .pair.on { background: var(--panel-2); color: var(--text); }
  .pair.on { box-shadow: inset 0 -2px 0 var(--mark); }
  .pair:disabled { cursor: default; }
  svg { display: block; overflow: visible; }
  .name { display: block; font-size: 0.85rem; font-weight: 600; line-height: 1.2; }
  .name small { display: block; font-weight: 400; color: var(--faint); font-size: 0.75rem; }
  .bn { fill: var(--stain-0); } .b1 { fill: var(--stain-1); } .b2 { fill: var(--stain-2); } .b3 { fill: var(--stain-3); } .b4 { fill: var(--stain-4); }
  .bc { fill: var(--stain-2); } .bv { fill: var(--stain-1); } .bs { fill: var(--stain-0); opacity: 0.6; }
  .outline { fill: none; stroke: var(--border); stroke-dasharray: 3 3; }
  .mark { fill: var(--mark); stroke: var(--panel); stroke-width: 0.75; animation: land 0.35s ease-out backwards; }
  .mark.Limited { opacity: 0.8; stroke-width: 0.4; }
  .lead { stroke: var(--mark); fill: none; }
  .gene { fill: var(--text); font-size: 11px; font-weight: 600; font-stretch: 75%; }
  @keyframes land { from { opacity: 0; } }
</style>
