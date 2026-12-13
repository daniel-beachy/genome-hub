<script lang="ts">
  // Read-backed phasing (ADR-031): for two heterozygous changes in one gene, whether reads put them on the same
  // chromosome copy, on different copies, or can't link them. Method output only; no grade changes.
  import type { Manifest } from '../lib/data';
  import { query, useRelease, type Row } from '../lib/db';

  let { m, sections }: { m: Manifest; sections: string[] } = $props();
  let rows = $state<Row[]>([]);
  let loaded = $state(false);

  $effect(() => {
    (async () => {
      await useRelease(m);
      if (m.tables.phasing) {
        const list = sections.map((s) => `'${s}'`).join(',');
        rows = (await query(`SELECT * FROM phasing WHERE section IN (${list}) ORDER BY gene, a_pos, b_pos`)).rows;
      }
      loaded = true;
    })();
  });

  const REL: Record<string, [string, string, string]> = {
    same_copy: ['Same copy', 'partial', 'Reads that cover both changes show them together on one copy of the gene (“in cis”).'],
    different_copies: ['Different copies', 'warn', 'Reads show one change on each copy of the gene (“in trans”).'],
    not_linked: ['Not linked', '', 'No chain of reads connects the two changes, so which copy each sits on can’t be told from short reads.'],
  };
  // Linked pairs first, one card each; a gene's unlinked pairs fold into one card, so they don't bury the answers.
  let linked = $derived(rows.filter((r) => r.relation !== 'not_linked'));
  let unlinked = $derived(
    Object.entries(
      rows.filter((r) => r.relation === 'not_linked').reduce((acc: Record<string, Row[]>, r) => {
        (acc[r.gene] ??= []).push(r);
        return acc;
      }, {}),
    ),
  );
  const kb = (d: number) => (d >= 1000 ? `${(d / 1000).toFixed(d >= 10000 ? 0 : 1)} kb` : `${d} letters`);
</script>

{#if loaded && rows.length}
  <div class="pairs">
    {#each linked as r (r.gene + r.a_pos + r.b_pos)}
      {@const rel = REL[r.relation] ?? [r.relation, '', '']}
      <div class="pair">
        <div class="head"><strong>{r.gene}</strong>
          <span class="mono small">{r.a_label}</span> <span class="faint">+</span> <span class="mono small">{r.b_label}</span>
          <span class="faint small">{kb(r.distance)} apart</span>
          <span class="pill {rel[1]}">{rel[0]}</span></div>
        <p class="small">{rel[2]}</p>
      </div>
    {/each}
    {#each unlinked as [gene, rs] (gene)}
      <div class="pair">
        <div class="head"><strong>{gene}</strong>
          <span class="faint small">{rs.length} {rs.length === 1 ? 'pair' : 'pairs'}</span>
          <span class="pill">Not linked</span></div>
        <p class="small">{REL.not_linked[2]}</p>
        <p class="small faint">{#each rs as r, i (r.a_pos + '-' + r.b_pos)}{i ? ' · ' : ''}<span class="mono">{r.a_label}</span> + <span class="mono">{r.b_label}</span> ({kb(r.distance)}){/each}</p>
      </div>
    {/each}
  </div>
  <p class="small faint">Read by WhatsHap from your aligned reads. Why it matters: <a href="#/learn">primer, “Phasing”</a>. Short reads link changes up to a few hundred letters apart, longer through chains of other differences in between.</p>
{:else if loaded && m.tables.phasing}
  <p class="muted small">No gene here has two of your changes, so there is nothing to phase.</p>
{:else if loaded}
  <p class="muted small">Not checked in this release (needs the aligned reads and <code>pixi install -e phase</code>).</p>
{/if}

<style>
  .pairs { display: grid; gap: 8px; }
  .pair { border: 1px solid var(--border); border-radius: 10px; padding: 8px 12px; background: var(--panel-2, var(--panel)); }
  .head { display: flex; gap: 8px; align-items: baseline; flex-wrap: wrap; }
  .head .pill { margin-left: auto; }
  p { margin: 4px 0; }
</style>
