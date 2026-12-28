<script lang="ts">
  // Deletion/duplication scan of the ACMG genes (ADR-021): two independent signals (breakpoint reads from Delly
  // and GC-corrected exon depth) must agree before anything is reported; what couldn't be judged is listed.
  import type { Manifest } from '../lib/data';
  import { query, useRelease, type Row } from '../lib/db';
  import { OVERALL_PILL } from '../lib/evidence';
  import { isHidden } from '../lib/reveal.svelte';
  import SensitiveNote from './SensitiveNote.svelte';
  import Icon from './Icon.svelte';

  let { m }: { m: Manifest } = $props();
  let genes = $state<Row[]>([]);
  let events = $state<Row[]>([]);
  let loaded = $state(false);
  $effect(() => {
    (async () => {
      await useRelease(m);
      if (m.tables.cnv_genes) genes = (await query('SELECT * FROM cnv_genes ORDER BY gene')).rows;
      if (m.tables.cnv_events) events = (await query(`SELECT * FROM cnv_events ORDER BY CASE status WHEN 'possible_exon_deletion' THEN 0
        WHEN 'possible_exon_duplication' THEN 1 WHEN 'long_depth_signal' THEN 2 WHEN 'unconfirmed_signal' THEN 3 ELSE 4 END`)).rows;
      loaded = true;
    })();
  });
  const STATUS: Record<string, [string, string, string]> = {
    possible_exon_deletion: ['Possible deletion', 'fail', 'Both methods agree; needs a clinical test (MLPA or microarray)'],
    possible_exon_duplication: ['Possible duplication', 'partial', 'Both methods agree; meaning often uncertain'],
    long_depth_signal: ['Depth drop over many exons', 'warn', 'Seen in depth only, over enough exons to deserve a clinical look'],
    unconfirmed_signal: ['Depth signal only', 'soon', 'Seen by one method only; usually noise'],
    common: ['Common', 'pass', 'Common in gnomAD-SV: not a cause of rare disease'],
    no_exon: ['Between exons', 'pass', 'Removes no exon of the gene'],
  };
  const exons = $derived(genes.reduce((a, g) => a + (g.exons ?? 0), 0));
  const skipped = $derived(genes.reduce((a, g) => a + (g.extreme_gc_exons ?? 0) + (g.low_mappability_exons ?? 0), 0));
  const found = $derived(events.filter((e) => String(e.status).startsWith('possible') || e.status === 'long_depth_signal'));
  // A possible deletion or duplication is a sensitive finding (stages/special.py): count it, but don't name its gene.
  const serious = (e: Row) => found.includes(e);
  const shown = $derived(events.filter((e) => !isHidden(serious(e), `cnv_events:${e.event_id}`)));
  const list = (x: any) => (Array.isArray(x) ? x : x ? Array.from(x) : []);
  const gn = (e: Row) => { try { return e.gnomad ? JSON.parse(e.gnomad) : null; } catch { return null; } };
</script>

{#if loaded && genes.length}
  <div class="verdict scan" class:look={found.length > 0}>
    <Icon name={found.length ? 'warn' : 'ok'} size="2rem" />
    <div>
      <p><strong>Deletions and duplications:</strong> {genes.length} genes, {exons.toLocaleString()} exons scanned. {#if found.length}<strong>{found.length}</strong> need{found.length === 1 ? 's' : ''} a closer look (below).{:else}No deletion or duplication of any exon was found by both methods.{/if}</p>
      <p class="small faint">{skipped} exons couldn’t be judged by read depth (very GC-rich or GC-poor, or too similar to another part of the genome), so a change there would be missed. Two methods must agree: reads that span the change’s edges (Delly) and a drop in read depth after correcting for GC content. Single-genome depth is noisy, so depth alone is never reported as a finding.</p>
    </div>
  </div>
  {#if found.length}
    <SensitiveNote>{found.length} possible deletion{found.length === 1 ? '' : 's'} or duplication{found.length === 1 ? '' : 's'} in these genes {found.length === 1 ? 'is' : 'are'} hidden until you choose to look. None is a diagnosis: each needs a clinical test to confirm it.</SensitiveNote>
  {/if}
  {#if shown.length}
    <details class="small" open={found.length > 0}><summary>{shown.length} candidate{shown.length === 1 ? '' : 's'} looked at and set aside or flagged</summary>
      <table class="t"><thead><tr><th>Where</th><th>Type</th><th>Result</th><th>Evidence</th></tr></thead><tbody>
        {#each shown as e (e.event_id)}
          {@const st = STATUS[e.status] ?? [e.status, '', '']}
          {@const g = gn(e)}
          <tr><td><strong>{list(e.genes).join(', ')}</strong><div class="faint mono">{e.chrom}:{Number(e.start).toLocaleString()}–{Number(e.end).toLocaleString()} ({(e.end - e.start + 1).toLocaleString()} bp)</div></td>
            <td>{e.svtype === 'DEL' ? 'Deletion' : 'Duplication'}{list(e.exons).length ? ` · ${list(e.exons).length} exon${list(e.exons).length > 1 ? 's' : ''}` : ''}</td>
            <td><span class="pill {st[1]}">{st[0]}</span><div class="faint">{st[2]}</div></td>
            <td class="faint">{e.delly ? `Delly: ${e.pe} spanning pairs, ${e.sr} split reads` : 'No breakpoint reads'}{e.mean_ratio != null ? ` · depth ${Number(e.mean_ratio).toFixed(2)}×` : ''}{g ? ` · gnomAD-SV ${(100 * (g.popmax_af ?? g.af)).toFixed(1)}%` : ''} <span class="pill {OVERALL_PILL[e.overall]}">{e.overall}</span></td></tr>
        {/each}
      </tbody></table>
    </details>
  {/if}
{/if}

<style>
  .scan { margin-top: 18px; padding-top: 16px; border-top: 1px solid var(--border); }
  summary { cursor: pointer; color: var(--accent); }
  .t { margin-top: 6px; }
</style>
