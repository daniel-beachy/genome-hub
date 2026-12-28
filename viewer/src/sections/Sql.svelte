<script lang="ts">
  import type { Manifest } from '../lib/data';
  import { query, useRelease, type Row } from '../lib/db';
  import type { SectionDef } from '../lib/sections';
  import { int } from '../lib/format';
  import PageHead from '../components/PageHead.svelte';
  import Icon from '../components/Icon.svelte';
  import Explain from '../components/Explain.svelte';

  let { m, def }: { m: Manifest; def: SectionDef } = $props();
  const EXAMPLES: [string, string][] = [
    ['Variants per chromosome', "SELECT chrom, count(*) AS variants, count(*) FILTER (WHERE zygosity = 'hom') AS hom\nFROM variants WHERE filter = 'PASS'\nGROUP BY chrom, chrom_order ORDER BY chrom_order"],
    ['Lactase persistence (rs4988235)', "SELECT * FROM variants WHERE rsid = 'rs4988235'"],
    ['Largest deletions', "SELECT chrom, pos, length(ref) - length(alt) AS deleted_letters, zygosity, gq\nFROM variants WHERE filter = 'PASS' AND vtype = 'DEL'\nORDER BY deleted_letters DESC LIMIT 20"],
    ['Low-coverage stretches on chr1', "SELECT chrom, start, \"end\", \"end\" - start AS bp, state\nFROM callable WHERE chrom = '1' AND state <> 'CALLABLE'\nORDER BY bp DESC LIMIT 20"],
    ['Tables and columns', "SELECT table_name, column_name, data_type FROM information_schema.columns ORDER BY table_name, ordinal_position"],
  ];
  let sql = $state(EXAMPLES[0][1]);
  let rows = $state<Row[]>([]);
  let cols = $state<string[]>([]);
  let ms = $state(0);
  let total = $state(0);
  let error = $state('');
  let busy = $state(false);

  async function run() {
    busy = true; error = '';
    try {
      await useRelease(m);
      const r = await query(sql.trim().replace(/;$/, ''));
      total = r.rows.length; rows = r.rows.slice(0, 1000); cols = r.columns; ms = r.ms;
    } catch (e) { error = String(e).replace(/^Error: /, ''); rows = []; cols = []; total = 0; }
    busy = false;
  }
  const numeric = $derived(new Set(cols.filter((c) => rows.some((r) => typeof r[c] === 'number') && rows.every((r) => r[c] == null || typeof r[c] === 'number'))));
  const show = (v: any) => (v == null ? '' : typeof v === 'number' && !Number.isInteger(v) ? v.toFixed(4) : String(v));
</script>

<div class="grid">
  <PageHead {def}>Ask your own questions. The whole release is queryable here with DuckDB, running entirely in your browser — nothing leaves this computer.</PageHead>
  <Explain title="New to SQL?">
    <p>SQL is a language for asking questions of tables: <code>SELECT</code> the columns you want <code>FROM</code> a table, keep rows <code>WHERE</code> a condition holds, and <code>GROUP BY</code> / <code>ORDER BY</code> to summarise and sort. Start from an example below and change one thing at a time.</p>
  </Explain>
  <div class="bench">
    <section aria-label="Your question">
      <h2>Start from an example</h2>
      <div class="row examples">{#each EXAMPLES as [label, q]}<button class="small" onclick={() => { sql = q; run(); }}>{label}</button>{/each}</div>
      <textarea bind:value={sql} rows="8" spellcheck="false" aria-label="SQL query" onkeydown={(e) => { if ((e.metaKey || e.ctrlKey) && e.key === 'Enter') run(); }}></textarea>
      <div class="row"><button class="primary" onclick={run} disabled={busy}>{busy ? 'Running…' : 'Run'}</button><span class="faint small">⌘/Ctrl + Enter{rows.length ? ` · ${total > rows.length ? `first ${int(rows.length)} of ${int(total)}` : int(total)} row${total === 1 ? '' : 's'} · ${ms.toFixed(0)} ms` : ''}</span></div>
    </section>
    <section aria-label="Tables">
      <h2>Tables in this release</h2>
      <p class="small muted">Pick one to see its first rows.</p>
      <div class="tables">{#each Object.keys(m.tables).sort() as t}<button class="mono" onclick={() => { sql = `SELECT * FROM ${t} LIMIT 20`; run(); }}>{t}</button>{/each}</div>
    </section>
  </div>
  {#if error}<pre class="err" role="alert"><Icon name="warn" /> {error}</pre>{/if}
  {#if cols.length}
    <!-- svelte-ignore a11y_no_noninteractive_tabindex (so the keyboard can scroll it) -->
    <div class="out" tabindex="0" role="region" aria-label="Result">
      <table class="small mono">
        <thead><tr>{#each cols as c}<th class:num={numeric.has(c)}>{c}</th>{/each}</tr></thead>
        <tbody>{#each rows as r}<tr>{#each cols as c}<td class:num={numeric.has(c)}>{show(r[c])}</td>{/each}</tr>{:else}<tr><td colspan={cols.length} class="muted">No rows match.</td></tr>{/each}</tbody>
      </table>
    </div>
  {/if}
</div>

<style>
  .bench { display: grid; grid-template-columns: minmax(0, 1fr) 320px; gap: 8px 36px; align-items: start; }
  h2 { font-size: 1.08rem; margin: 6px 0 8px; }
  .bench p { margin: 0 0 8px; }
  textarea { width: 100%; font: 0.9rem/1.5 ui-monospace, Menlo, Consolas, monospace; background: var(--panel); color: var(--text); border: 1px solid var(--border); border-radius: 8px; padding: 12px 14px; margin: 12px 0 10px; resize: vertical; }
  .tables { display: flex; flex-wrap: wrap; gap: 5px; }
  .tables button { font-size: 0.78rem; padding: 3px 8px; border-color: transparent; }
  .tables button:hover { border-color: var(--accent); }
  .out { overflow: auto; max-height: 560px; border: 1px solid var(--border); border-radius: 8px; background: var(--panel); }
  .out table { display: table; max-width: none; overflow: visible; }
  .out th { position: sticky; top: 0; background: var(--panel-2); }
  .out td { max-width: 60ch; overflow-wrap: anywhere; }
  .out tr:last-child td { border-bottom: 0; }
  .err { color: var(--bad); white-space: pre-wrap; overflow-wrap: anywhere; background: var(--code); padding: 10px 14px; border-radius: 8px; margin: 0; }
  @media (max-width: 1000px) { .bench { grid-template-columns: minmax(0, 1fr); } }
</style>
