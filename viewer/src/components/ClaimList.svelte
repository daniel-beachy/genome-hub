<script lang="ts">
  // Graded claims for one dashboard section, each showing what is claimed, how strong the evidence is,
  // how confident your genotype call is, and the sources behind it. Sensitive findings stay hidden until revealed.
  import { loadDoc, type Manifest } from '../lib/data';
  import { query, useRelease, sqlString, type Row } from '../lib/db';
  import { go } from '../lib/router.svelte';
  import { COPIES_WORD, copyState, OVERALL_PILL, CALL_PILL, RECOUNT, CLASS_PILL, CLASS_LABEL, stars, STAR_WORD, pct, parseSources, consequenceLabel, aaShort, ROLE, INH } from '../lib/evidence';
  import Term from './Term.svelte';
  import AskAI from './AskAI.svelte';
  import Icon from './Icon.svelte';
  import Locus from './Locus.svelte';
  import SensitiveNote from './SensitiveNote.svelte';
  import { isHidden, revealOne } from '../lib/reveal.svelte';
  import { claimItem } from '../lib/askai';

  let { m, section, intro = '', groups = [], empty = 'No graded findings for this section in this release.', filters = true, limit = 0, onrows }:
    { m: Manifest; section: string; intro?: string; groups?: string[]; empty?: string; filters?: boolean; limit?: number; onrows?: (rows: Row[]) => void } = $props();

  let rows = $state<Row[]>([]);
  let loaded = $state(false);
  let error = $state('');
  let cat = $state('');
  let level = $state('');
  let open = $state<string | null>(null);

  const RANK = "CASE overall WHEN 'Strong' THEN 0 WHEN 'Moderate' THEN 1 WHEN 'Limited' THEN 2 ELSE 3 END";
  $effect(() => {
    const sec = section;
    const gs = groups;
    loaded = false;
    (async () => {
      try {
        await useRelease(m);
        const r = await query(`SELECT * FROM claims WHERE section = ${sqlString(sec)} ORDER BY ${RANK}, clinvar_stars DESC, subject`);
        // older releases have no "group" column: keep everything
        rows = gs.length ? r.rows.filter((x) => x.group == null || gs.includes(x.group)) : r.rows;
        onrows?.(rows);
      } catch (e) { error = String(e); }
      loaded = true;
    })();
  });

  const cats = $derived([...new Set(rows.map((r) => r.category_label))]);
  const shown = $derived(rows.filter((r) => (!cat || r.category_label === cat) && (!level || r.overall === level)));
  const counts = $derived(Object.fromEntries(['Strong', 'Moderate', 'Limited', 'Not callable'].map((l) => [l, rows.filter((r) => r.overall === l).length])));
  const nSensitive = $derived(rows.filter((r) => r.sensitive).length);
  const hidden = (r: Row) => isHidden(r.sensitive, `claims:${r.claim_id}`);
  const masked = $derived(shown.filter(hidden));
  const open_ = $derived(shown.filter((r) => !hidden(r)));
  const toggle = (r: Row) => (open = open === r.claim_id ? null : r.claim_id);
  const json = (s: string | null | undefined, d: any = []) => { try { return s ? JSON.parse(s) : d; } catch { return d; } };
  let allLabs = $state(false);
  let showAll = $state(false);
  const visible = $derived(limit && !showAll ? open_.slice(0, limit) : open_);
  let sex = $state<string | null>(null);
  $effect(() => { loadDoc<any>(m, 'qc').then((q) => (sex = q?.inferred_sex?.call ?? null)).catch(() => {}); });
  const copiesWord = (r: Row) => COPIES_WORD[copyState(r, sex)];
</script>

{#if !loaded}
  <p class="muted small">Loading findings…</p>
{:else if error}
  <p class="small warn">{error}</p>
{:else if !rows.length}
  <p class="muted small">{empty}</p>
{:else}
  {#if intro}<p class="small muted">{intro}</p>{/if}
  {#if filters}
  <div class="summary row small">
    {#each Object.entries(counts) as [l, n]}
      {#if n}<button class="chip" class:on={level === l} onclick={() => (level = level === l ? '' : l)}><span class="pill {OVERALL_PILL[l]}">{l}</span> {n}</button>{/if}
    {/each}
    <span class="spacer"></span>
    {#if cats.length > 1}
      <select bind:value={cat} aria-label="Category"><option value="">All categories ({rows.length})</option>{#each cats as c}<option value={c}>{c} ({rows.filter((r) => r.category_label === c).length})</option>{/each}</select>
    {/if}
  </div>
  {/if}
  {#if nSensitive}
    <SensitiveNote>
      {nSensitive} finding{nSensitive > 1 ? 's' : ''} here relate{nSensitive > 1 ? '' : 's'} to serious conditions and {nSensitive > 1 ? 'are' : 'is'} hidden until you choose to look. Most such findings in healthy people turn out to be carrier status, low-penetrance, or misclassified — and none is a diagnosis.
      {#snippet more()}
        {#if masked.length > 1 || (masked.length && masked.length < nSensitive)}
          <div class="ones"><span class="muted">Or reveal one at a time:</span>
            {#each masked as r, i (r.claim_id)}<button onclick={() => revealOne(`claims:${r.claim_id}`)} aria-label={`Reveal hidden finding ${i + 1}, graded ${r.overall}`}>{i + 1} <span class="pill {OVERALL_PILL[r.overall]}">{r.overall}</span></button>{/each}</div>
        {/if}
      {/snippet}
    </SensitiveNote>
  {/if}
  {#if visible.length}
    <table class="small claims">
      <thead><tr><th>Gene / variant</th><th>What the evidence says</th><th>You carry</th><th><Term t="Evidence grade" label="Evidence" /></th><th><Term t="Call confidence" label="Your call" /></th><th>Overall</th></tr></thead>
      <tbody>
        {#each visible as r (r.claim_id)}
            <tr class="claim" class:open={open === r.claim_id} onclick={() => toggle(r)}>
              <td class="g"><button class="gene" aria-expanded={open === r.claim_id} onclick={(e) => { e.stopPropagation(); toggle(r); }}><Icon name="right" size="0.95em" /><strong>{r.gene ?? r.subject}</strong></button><div class="mono faint at">{r.rsid ?? (r.chrom ? `${r.chrom}:${r.pos}` : r.subject !== r.gene ? r.subject : r.kind)}</div></td>
              <td class="w"><span class="pill {CLASS_PILL[r.category] ?? ''}">{r.category_label}</span>{#if r.category !== 'predicted'} <span class="stars" title={STAR_WORD[r.clinvar_stars]}>{stars(r.clinvar_stars)}</span>{/if}
                {#if r.acmg_sf}<span class="pill acmg" title="On the ACMG secondary-findings list: genes where a finding is medically actionable">ACMG SF</span>{/if}
                <div class="cond">{r.conditions || 'No condition named'}</div></td>
              <td class="c"><span class="mono">{r.genotype}</span><div class="faint">{copiesWord(r)}</div>
                {#if r.role && ROLE[r.role] && r.section !== 'pgx' && r.section !== 'traits'}<span class="pill {ROLE[r.role][1]}" title={r.role_reason ?? ''}>{ROLE[r.role][0]}</span>{/if}
                {#if r.alt_is_major}<span class="pill" title="The reference genome carries the rarer allele here; the listed 'variant' is what most people have. See Reference genome in the primer.">majority allele</span>{/if}</td>
              <td class="e" data-label="Evidence"><span class="pill {OVERALL_PILL[r.evidence_level]}">{r.evidence_level}</span></td>
              <td class="y" data-label="Your call"><span class="pill {CALL_PILL[r.call_level]}">{r.call_level}</span>{#if r.recount_status && RECOUNT[r.recount_status]}<span class="rc {RECOUNT[r.recount_status].pill}" title={RECOUNT[r.recount_status].title}>{RECOUNT[r.recount_status].icon} reads</span>{/if}</td>
              <td class="o" data-label="Overall"><span class="pill {OVERALL_PILL[r.overall]}">{r.overall}</span></td>
            </tr>
            {#if open === r.claim_id}
              <tr class="detail"><td colspan="6">
                <p class="statement">{r.statement}</p>
                {#if json(r.conditions_detail).length}
                  <div class="faint">The condition{json(r.conditions_detail).length > 1 ? 's' : ''}</div>
                  <div class="conds">
                    {#each json(r.conditions_detail) as c}
                      {@const cr = json(r.condition_roles).find((x: any) => x.name === c.name)}
                      <div class="condcard">
                        <div class="row"><strong>{c.name}</strong>
                          {#each c.modes ?? [] as md}{#if INH[md]}<span class="pill"><Term t={INH[md].startsWith("X-linked") ? "X-linked" : INH[md]} label={INH[md]} learn="Inheritance patterns" /></span>{/if}{/each}
                          {#if cr && ROLE[cr.role]}<span class="pill {ROLE[cr.role][1]}">for you: {ROLE[cr.role][0].toLowerCase()}</span>{/if}</div>
                        {#if c.definition}<p class="small">{c.definition.length > 320 ? c.definition.slice(0, 320) + '…' : c.definition}</p>{/if}
                        <div class="small faint">
                          {#if c.onset?.length}Typical onset: {c.onset.join(', ').toLowerCase()} · {/if}
                          {#if c.prevalence}How common: {c.prevalence} · {/if}
                          {#if c.modes_from}inheritance from {c.modes_from === 'name' ? 'the condition name' : c.modes_from}{/if}
                          {#each (c.ids ?? []).filter((x: string) => x.startsWith('MONDO:')).slice(0, 1) as id}
                            · <a href={`https://monarchinitiative.org/${id}`} target="_blank" rel="noreferrer">{id}</a>{/each}
                        </div>
                      </div>
                    {/each}
                  </div>
                  {#if r.conditions_also_listed}<p class="small faint">Also named on the ClinVar record (by fewer labs, or only in submissions listing every disease of the gene): {r.conditions_also_listed}</p>{/if}
                {/if}
                {#if r.acmg_sf || r.actionability}
                  {@const act = json(r.actionability, null)}
                  <div class="callout small">
                    {#if r.acmg_sf}<p><strong><Term t="ACMG SF" label="ACMG secondary-findings gene" /></strong> ({r.acmg_sf}). Labs that sequence genomes report P/LP variants in this gene even when not asked{r.acmg_rule && r.acmg_rule !== 'Any P/LP' ? ` — rule for this gene: ${r.acmg_rule}` : ''}.
                      {r.acmg_reportable ? 'This finding meets that rule, so a clinical lab would report it.' : 'This finding does not meet that rule, so a clinical lab would not report it as a secondary finding.'}</p>{/if}
                    {#if act}<p><strong><Term t="Actionability" label="ClinGen actionability" /></strong>: {act.score}/12 ({act.context.toLowerCase()} context) — {act.intervention?.toLowerCase()} to address {act.outcome?.toLowerCase()}. <a href={act.url} target="_blank" rel="noreferrer">Report</a></p>{/if}
                    {#if (act?.penetrance || act?.penetrance_note) && (r.role === 'affected' || r.role === 'possible') && /pathogenic/i.test(r.clinvar_significance ?? '') && !/conflict/i.test(r.clinvar_significance ?? '')}
                      {#if act.penetrance}
                        <p><strong>How often it leads to disease:</strong> ClinGen’s expert panel puts the chance of {act.penetrance.outcome?.toLowerCase() ?? 'the outcome'} for people with a disease-causing genotype in {r.gene} at <strong>{act.penetrance.text}</strong> (likelihood score {act.penetrance.code}: {act.penetrance.evidence}). <a href={act.penetrance.url} target="_blank" rel="noreferrer">ClinGen report</a></p>
                      {:else}
                        <p><strong>How often it leads to disease:</strong> not established for {r.gene} — {act.penetrance_note}. <a href={act.url} target="_blank" rel="noreferrer">ClinGen report</a></p>
                      {/if}
                    {/if}
                  </div>
                {/if}
                {#if r.am_score != null || r.revel != null || r.loeuf != null}
                  <div class="scores small">
                    <span class="faint">Computer predictions:</span>
                    {#if r.am_score != null}<span><Term t="AlphaMissense" />: <strong>{r.am_score.toFixed(2)}</strong> <span class="faint">({r.am_score > 0.564 ? 'likely pathogenic' : r.am_score < 0.34 ? 'likely benign' : 'ambiguous'})</span></span>{/if}
                    {#if r.revel != null}<span><Term t="REVEL" />: <strong>{r.revel.toFixed(2)}</strong> <span class="faint">({r.revel >= 0.932 ? 'strong' : r.revel >= 0.773 ? 'moderate' : r.revel >= 0.644 ? 'supporting' : r.revel <= 0.29 ? 'leans benign' : 'not informative'})</span></span>{/if}
                    {#if r.loeuf != null}<span><Term t="LOEUF" />: <strong>{r.loeuf.toFixed(2)}</strong> <span class="faint">({r.loeuf < 0.6 ? 'gene can’t tolerate broken copies' : 'gene tolerates broken copies'})</span></span>{/if}
                  </div>
                {/if}
                <div class="grid cols-3">
                  <div><div class="faint">Why this evidence grade</div><ul>{#each r.evidence_reasons ?? [] as x}<li>{x}</li>{/each}</ul></div>
                  <div><div class="faint">Why this call confidence</div><ul>{#each r.call_reasons ?? [] as x}<li>{x}</li>{/each}</ul></div>
                  {#if r.chrom}<div><div class="faint">About the variant</div><ul>
                    {#if r.pos}<li class="at-map"><Locus chrom={r.chrom} pos={r.pos} /></li>{/if}
                    <li>{consequenceLabel(r.consequence)}{r.aa_change ? ` (${aaShort(r.aa_change)})` : ''}{r.impact ? ` · ${r.impact.toLowerCase()} impact` : ''}{r.transcript ? ` · on ${r.refseq ?? r.transcript} (${r.transcript_basis ?? 'transcript'})` : ''}</li>
                    {#if r.inheritance}<li>Inheritance: {r.inheritance.split('/').map((x: string) => INH[x] ?? x).join(', ')}{r.inheritance_basis === 'gene' ? ' (from the gene’s known diseases)' : ''}{r.gene_validity ? ` · gene–disease link: ${r.gene_validity}` : ''}</li>{/if}
                    <li>Frequency: {r.af_1kg != null ? `${pct(r.af_1kg)} of chromosomes (1000 Genomes)` : 'not in 1000 Genomes'}{r.gnomad_popmax_af != null ? ` · up to ${pct(r.gnomad_popmax_af)} in a gnomAD population` : ''}{#if r.gnomad_filtered}{' · '}<span class="gnflag"><Term t="gnomAD flag" label="gnomAD flagged this site" /></span> (not used for the grade){/if}</li>
                  </ul></div>{/if}
                </div>
                {#if json(r.submitters).length}
                  {@const subs = json(r.submitters)}
                  <details class="labs small" bind:open={allLabs}>
                    <summary>Who says so: {subs.length}{subs.length >= 25 ? '+' : ''} lab submission{subs.length > 1 ? 's' : ''} to ClinVar
                      ({Object.entries(subs.reduce((a: any, x: any) => ((a[x.class] = (a[x.class] ?? 0) + 1), a), {})).map(([k, n]) => `${n} ${(CLASS_LABEL[k] ?? k).toLowerCase()}`).join(', ')})</summary>
                    <table><thead><tr><th>Lab</th><th>Verdict</th><th>For</th><th>Evaluated</th></tr></thead><tbody>
                      {#each subs as x}<tr><td>{x.submitter}</td><td><span class="pill {CLASS_PILL[x.class] ?? ''}">{x.significance}</span></td><td class="faint">{x.conditions.join('; ')}</td><td class="mono faint">{x.evaluated ?? 'undated'}</td></tr>{/each}
                    </tbody></table>
                  </details>
                {/if}
                <div class="row">
                  <span class="faint">Sources:</span>
                  {#each parseSources(r) as s}
                    {#if s.url}<a href={s.url} target="_blank" rel="noreferrer">{s.source} {s.version ?? ''}</a>{:else}<span>{s.source} {s.version ?? ''}</span>{/if}
                  {/each}
                  <span class="spacer"></span>
                  <AskAI {m} item={() => claimItem(r)} />
                  {#if r.chrom}<button onclick={() => go('variants', r.rsid ?? `${r.chrom}:${r.pos}`)}><Icon name="search" /> Open in variant explorer</button>{/if}
                </div>
              </td></tr>
            {/if}
        {/each}
      </tbody>
    </table>
  {/if}
  {#if visible.length < open_.length}<button class="more" onclick={() => (showAll = true)}>Show all {open_.length} (sorted strongest first)</button>{/if}
{/if}

<style>
  .more { margin-top: 8px; width: 100%; }
  .summary { margin: 6px 0 10px; }
  .chip { display: inline-flex; gap: 6px; align-items: center; padding: 3px 10px; }
  .chip.on { border-color: var(--accent); background: color-mix(in srgb, var(--accent) 12%, transparent); }
  .ones { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; margin-top: 8px; }
  .ones button { padding: 2px 9px; display: inline-flex; gap: 7px; align-items: center; background: var(--panel); }
  .claim { cursor: pointer; }
  .claim:hover { background: var(--panel-2); }
  .claim > td { padding-block: 10px; }
  .claim .g { padding-left: 2px; white-space: nowrap; }
  .gene { background: none; border: 0; padding: 0; display: inline-flex; align-items: center; gap: 4px; font-size: 1rem; white-space: normal; text-align: left; }
  .gene :global(svg) { color: var(--faint); transition: transform 0.12s; }
  .gene[aria-expanded='true'] :global(svg) { transform: rotate(90deg); color: var(--accent); }
  .at { padding-left: 1.3rem; overflow-wrap: anywhere; white-space: normal; }
  tr.open { background: var(--panel-2); }
  tr.open > td { border-bottom-color: transparent; }
  tr.detail > td { background: var(--panel-2); padding: 4px 16px 16px 1.6rem; }
  tr.detail ul { margin: 4px 0 8px; padding-left: 18px; }
  .at-map { list-style: none; margin-left: -18px; }
  .statement { font-size: 1rem; max-width: 90ch; }
  .cond { max-width: 60ch; margin-top: 2px; color: var(--muted); overflow: hidden; text-overflow: ellipsis; display: -webkit-box; -webkit-line-clamp: 2; line-clamp: 2; -webkit-box-orient: vertical; }
  .stars { color: var(--stain-4); letter-spacing: 1px; font-size: 0.8rem; }
  .warn { color: var(--warn); }
  .conds { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 300px), 1fr)); gap: 0 28px; margin: 4px 0 8px; }
  .condcard { border-top: 1px solid var(--border); padding: 8px 0; }
  .condcard p { margin: 4px 0; }
  .callout { border-left: 3px solid var(--accent); padding: 4px 10px; margin: 8px 0; background: color-mix(in srgb, var(--accent) 6%, transparent); }
  .callout p { margin: 4px 0; }
  .scores { display: flex; flex-wrap: wrap; gap: 14px; margin: 6px 0 8px; }
  .labs { margin: 6px 0 10px; }
  .labs summary { cursor: pointer; color: var(--accent); }
  .labs table { margin-top: 6px; }
  .labs td { vertical-align: top; }
  .rc { display: block; margin-top: 3px; font-size: 0.72rem; white-space: nowrap; color: var(--muted); }
  .rc.pass { color: var(--good); }
  .rc.warn, .rc.partial { color: var(--warn); }
  .rc.fail { color: var(--bad); }
  .pill.acmg { color: var(--accent); background: color-mix(in srgb, var(--accent) 14%, transparent); }
  /* On a phone each finding is a block: gene and overall grade, then what is said, then the two grades behind it */
  @media (max-width: 700px) {
    .claims, .claims > tbody { display: block; overflow: visible; }
    .claims > thead { display: none; }
    .claim { display: grid; grid-template-columns: 1fr 1fr; gap: 4px 12px; padding: 12px 0; border-bottom: 1px solid var(--border); }
    .claim > td { border: 0; padding: 0; }
    .claim .g { padding: 0; } .claim .o { order: -1; justify-self: end; } .claim .g { order: -2; }
    .claim .w, .claim .c { grid-column: 1 / -1; }
    .claim .c { display: flex; flex-wrap: wrap; gap: 4px 10px; align-items: baseline; }
    .claim .e::before, .claim .y::before { content: attr(data-label); display: block; color: var(--faint); font-size: 0.8rem; }
    tr.open { border-bottom-color: transparent; }
    tr.detail, tr.detail > td { display: block; } tr.detail > td { padding: 4px 12px 14px; }
  }
</style>
