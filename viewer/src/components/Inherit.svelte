<script lang="ts">
  // How a recessive condition is passed on: two carrier parents, each with one altered copy (marked), and the four
  // equally likely children. Drawn as pairs of chromosomes, like the rest of the site.
  type Pair = { x: number; y: number; copies: ('N' | 'c')[]; title: string; sub: string; from?: [number, number] };
  const PARENTS: Pair[] = [
    { x: 130, y: 30, copies: ['N', 'c'], title: 'Parent 1 (carrier)', sub: '' },
    { x: 330, y: 30, copies: ['N', 'c'], title: 'Parent 2 (carrier)', sub: '' },
  ];
  // which copy each child gets: [from parent 1, from parent 2]
  const CHILDREN: Pair[] = ([[0, 0], [1, 0], [0, 1], [1, 1]] as [number, number][]).map((f, i) => {
    const copies = f.map((j, p) => PARENTS[p].copies[j]);
    const n = copies.filter((c) => c === 'c').length;
    return { x: 57 + i * 115, y: 168, copies, title: ['Unaffected', 'Carrier', 'Affected'][n], sub: '1 in 4', from: f };
  });
  const W = 13, H = 62, GAP = 7;
  const cx = (p: Pair, i: number) => p.x - W - GAP / 2 + i * (W + GAP);
</script>

<svg viewBox="0 0 460 290" role="img" aria-label="Two carrier parents, each with one altered copy: of four equally likely children, one gets two working copies, two are carriers and one gets two altered copies and is affected">
  {#each CHILDREN as c}
    {#each c.from! as f, p}
      <path class="line" class:alt={PARENTS[p].copies[f] === 'c'} d={`M${cx(PARENTS[p], f) + W / 2},${30 + H + 20} C${cx(PARENTS[p], f) + W / 2},${140} ${cx(c, p) + W / 2},${130} ${cx(c, p) + W / 2},${c.y - 4}`} />
    {/each}
  {/each}
  {#each [...PARENTS, ...CHILDREN] as p, k}
    {#each p.copies as a, i}
      {@const x = cx(p, i)}
      <rect class="arm" {x} y={p.y} width={W} height={H * 0.38} rx={W / 2} />
      <rect class="arm long" {x} y={p.y + H * 0.38} width={W} height={H * 0.62} rx={W / 2} />
      <rect class="band" {x} y={p.y + H * 0.13} width={W} height="6" /><rect class="band" {x} y={p.y + H * 0.8} width={W} height="5" />
      {#if a === 'c'}<rect class="mark" x={x - 3} y={p.y + H * 0.56} width={W + 6} height="5" rx="2.5" />{/if}
      <text class="al" x={x + W / 2} y={p.y + H + 14} text-anchor="middle">{a}</text>
    {/each}
    <text class="title" x={p.x} y={k < 2 ? 16 : p.y + H + 34} text-anchor="middle">{p.title}</text>
    {#if p.sub}<text class="sub" x={p.x} y={p.y + H + 50} text-anchor="middle">{p.sub}</text>{/if}
  {/each}
</svg>

<style>
  svg { width: 100%; height: auto; display: block; }
  .arm { fill: var(--stain-1); } .band { fill: var(--stain-3); }
  .mark { fill: var(--mark); stroke: var(--panel); stroke-width: 1; }
  .line { fill: none; stroke: var(--border); stroke-width: 1.25; }
  .line.alt { stroke: var(--mark); opacity: 0.55; }
  text { fill: var(--text); font-size: 13px; }
  .title { font-weight: 640; }
  .al { font-size: 13px; fill: var(--muted); }
  .sub { fill: var(--muted); font-size: 12.5px; }
</style>
