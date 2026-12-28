<script lang="ts">
  // Health: medically actionable genes first (with the reassurance of what was checked), then single-gene findings,
  // computer predictions, disagreements and risk factors. Each list is a graded ClaimList.
  import type { Manifest } from '../lib/data';
  import type { SectionDef } from '../lib/sections';
  import { query, useRelease, type Row } from '../lib/db';
  import { go } from '../lib/router.svelte';
  import Card from '../components/Card.svelte';
  import PageHead from '../components/PageHead.svelte';
  import ClaimList from '../components/ClaimList.svelte';
  import PgsList from '../components/PgsList.svelte';
  import Repeats from '../components/Repeats.svelte';
  import HlaList from '../components/HlaList.svelte';
  import CnvScan from '../components/CnvScan.svelte';
  import Explain from '../components/Explain.svelte';
  import Term from '../components/Term.svelte';
  import { isHidden } from '../lib/reveal.svelte';
  import NotHere from '../components/NotHere.svelte';
  import { hasPart } from '../lib/parts';
  import Icon from '../components/Icon.svelte';
  import type { IconName } from '../lib/icons';

  let { m, def, sex }: { m: Manifest; def: SectionDef; sex?: string } = $props();

  let genes = $state<Row[]>([]);
  let acmgClaims = $state<Row[]>([]);
  let pick = $state<Row | null>(null);
  let counts = $state<Record<string, number>>({});
  const hasAcmg = $derived(!!m.tables.acmg_genes);

  $effect(() => {
    (async () => {
      await useRelease(m);
      if (m.tables.acmg_genes) genes = (await query('SELECT * FROM acmg_genes ORDER BY category, gene')).rows;
      const c = await query(`SELECT * FROM claims WHERE acmg_sf IS NOT NULL AND category IN ('pathogenic', 'likely_pathogenic')`).catch(() => ({ rows: [] as Row[] }));
      acmgClaims = c.rows;
      const g = await query(`SELECT "group" AS g, count(*) AS n FROM claims WHERE section = 'health' GROUP BY 1`).catch(() => ({ rows: [] as Row[] }));
      counts = Object.fromEntries(g.rows.map((r) => [r.g, r.n]));
    })();
  });

  const reportable = $derived(acmgClaims.filter((c) => c.acmg_reportable));
  const byCat = $derived(Object.entries(genes.reduce((a: Record<string, Row[]>, g) => ((a[g.category] ??= []).push(g), a), {})));
  const meanCallable = $derived(genes.length ? genes.reduce((s, g) => s + (g.callable_fraction ?? 0), 0) / genes.length : 0);
  const CAT_ICON: Record<string, IconName> = { Cancer: 'ribbon', Cardiovascular: 'heart', 'Inborn error of metabolism': 'flask', Miscellaneous: 'puzzle' };
  // The gene list names every gene that was checked, so a gene with a hidden finding must look like all the others, and
  // while anything is hidden no gene may be called clear.
  const open = $derived(acmgClaims.filter((c) => !isHidden(c.sensitive, `claims:${c.claim_id}`)));
  const nHidden = $derived(acmgClaims.length - open.length);
  const flagged = (g: string) => open.find((c) => c.gene === g && c.acmg_reportable) ?? open.find((c) => c.gene === g);
  // What the page holds, counted, each a way down to its part.
  const jump = (id: string) => document.getElementById(id)?.scrollIntoView({ behavior: 'smooth' });
  const ledger = $derived([
    ['actionable', genes.length, 'actionable genes checked'],
    ['single', (counts.monogenic ?? 0) + (counts.compound ?? 0), 'single-gene finding(s)'],
    ['predicted', counts.predicted ?? 0, 'computer prediction(s)'],
    ['disagree', counts.uncertain ?? 0, 'where labs disagree'],
    ['risk', counts.risk ?? 0, 'risk factor(s)'],
  ] as [string, number, string][]);
</script>

<div class="grid">
  <PageHead {def}>Variants with documented links to disease, sorted from “a clinician would act on this” to “interesting but weak”. Every finding shows how strong the science is, how sure we are of your genotype, and who says so.</PageHead>

  <Explain title="How to read this page (start here)" learn="From variant to meaning">
    <p>Almost everyone who looks at their genome finds a few “pathogenic” entries. That is normal: each of us carries a handful of disease variants, mostly as <Term t="Carrier" label="carriers" /> of recessive conditions or with <Term t="Penetrance" label="low penetrance" />. A finding here is a <em>prompt to learn and maybe ask a clinician</em>, not a diagnosis.</p>
    <ol>
      <li><strong>Actionable genes</strong> — the 84 genes where professional guidelines say a finding should be reported because something can be done about it.</li>
      <li><strong>Single-gene findings</strong> — variants labs have classified as (likely) pathogenic.</li>
      <li><strong>Computer predictions</strong> — rare variants no lab has classified, that prediction tools flag. Always Limited.</li>
      <li><strong>Labs disagree</strong> — at least one lab says pathogenic, others don’t.</li>
      <li><strong>Risk factors</strong> — common variants that nudge risk up or down a little.</li>
    </ol>
    <p>Findings about serious conditions are hidden until you click. The pills read: <strong>Evidence</strong> (how good the science is) · <strong>Your call</strong> (how sure we are of your genotype) · <strong>Overall</strong> (the weaker of the two).</p>
  </Explain>

  {#if Object.keys(counts).length}
    <div class="ledger" role="group" aria-label="On this page">
      {#each ledger as [id, n, what]}{#if id !== 'actionable' || hasAcmg}<button onclick={() => jump(id)}><b>{n}</b>{what.replace('(s)', n === 1 ? '' : 's')}</button>{/if}{/each}
    </div>
  {/if}

  {#if hasAcmg}
    <Card id="actionable" title="Medically actionable genes" subtitle={`ACMG secondary-findings list ${m.knowledge?.versions?.acmg_sf ?? ''}: genes where a pathogenic variant changes medical care`}>
      <div class="verdict" class:look={reportable.length > 0}>
        <Icon name={reportable.length ? 'warn' : 'ok'} size="2rem" />
        {#if reportable.length === 0}
          <div>
            <p class="big"><strong>No reportable findings in {genes.length} actionable genes.</strong></p>
            <p class="small muted">A clinical lab applying the <Term t="ACMG SF" /> rules to your variants would report nothing here. On average {(meanCallable * 100).toFixed(1)}% of each gene region was confidently readable in your data.
              {#if acmgClaims.length}{acmgClaims.length} variant{acmgClaims.length > 1 ? 's' : ''} in these genes {acmgClaims.length > 1 ? 'are' : 'is'} listed in ClinVar but {acmgClaims.length > 1 ? "don't" : "doesn't"} meet the reporting rule (e.g. one copy of a recessive variant).{/if}</p>
          </div>
        {:else}
          <div>
            <p class="big"><strong>{reportable.length} finding{reportable.length > 1 ? 's' : ''} a clinical lab would report.</strong></p>
            <p class="small muted">See “Single-gene findings” below (click to reveal). These are worth confirming with a clinical test and discussing with a doctor or genetic counsellor — many are manageable with screening.</p>
          </div>
        {/if}
      </div>
      {#if nHidden}<p class="small muted"><Icon name="lock" /> The list below names every gene that was checked. It doesn’t show which {nHidden === 1 ? 'one has the hidden finding' : `ones have the ${nHidden} hidden findings`} until you reveal {nHidden === 1 ? 'it' : 'them'}.</p>{/if}
      <div class="cats" data-gene-list>
        {#each byCat as [cat, gs]}
          <div class="cat">
            <h4 class="small">{#if CAT_ICON[cat]}<Icon name={CAT_ICON[cat]} />{/if} {cat} <span class="faint">{gs.length}</span></h4>
            <div class="chips">
              {#each gs as g}
                {@const f = flagged(g.gene)}
                <button class="gene" class:flag={f?.acmg_reportable} class:note={f && !f.acmg_reportable} class:low={g.callable_fraction < 0.9}
                  aria-pressed={pick?.gene === g.gene} onclick={() => (pick = pick?.gene === g.gene ? null : g)}
                  title={`${g.conditions} · ${(g.callable_fraction * 100).toFixed(0)}% callable`}>{g.gene}</button>
              {/each}
            </div>
          </div>
        {/each}
      </div>
      {#if pick}
        <div class="pick small" data-gene-list>
          <strong>{pick.gene}</strong> — {pick.conditions}. <span class="faint">Inheritance: {pick.inheritance}. Reported when: {pick.report}.</span><br />
          Readable in your data: <strong>{(pick.callable_fraction * 100).toFixed(1)}%</strong> of the {(pick.gene_bp / 1000).toFixed(0)} kb gene region.
          {#if flagged(pick.gene)}You have a ClinVar-listed variant here — see the lists below.{:else if nHidden}{nHidden} finding{nHidden === 1 ? '' : 's'} in these {genes.length} genes {nHidden === 1 ? 'is' : 'are'} hidden, so this doesn’t say whether one is here.{:else}No pathogenic or likely pathogenic variant found.{/if}
          <button class="link" onclick={() => go('variants', pick!.gene)}>Browse your variants in {pick.gene} <Icon name="right" /></button>
        </div>
      {/if}
      <p class="legend small faint"><span><i class="gene">GENE</i> {nHidden ? 'nothing shown' : 'nothing found'}</span> <span><i class="gene note">GENE</i> listed variant, not reportable</span> <span><i class="gene flag">GENE</i> reportable</span> <span><i class="gene low">GENE</i> under 90% readable</span> <span>Click a gene for details.</span></p>
      <CnvScan {m} />
      <Explain title="What “no findings” does and doesn’t mean">
        <p>It means none of your small variants (single-letter changes and short insertions/deletions) in these genes is classified pathogenic in ClinVar in a way that meets the reporting rule, {#if hasPart('cnv', m)}and the deletion/duplication scan above found nothing both its methods agree on. {:else}and nothing more: missing or doubled stretches of a gene were not looked for in this release. {/if}{#if hasPart('repeats', m)}Repeat expansions are checked separately below.{:else}Repeat expansions were not checked either.{/if} It does <em>not</em> rule out: {#if hasPart('cnv', m)}copy-number changes in exons the scan couldn’t judge,{:else}copy-number changes,{/if} rearrangements short reads can’t see (inversions, balanced translocations), variants in the few percent of each gene that couldn’t be read confidently, or variants not yet classified. A family history of one of these conditions matters more than this result — tell your doctor about it either way.</p>
      </Explain>
    </Card>
  {/if}

  <Card id="single" title="Single-gene findings" subtitle="Variants labs have classified as pathogenic or likely pathogenic for a condition">
    <ClaimList {m} section="health" groups={['monogenic', 'compound']} empty="No pathogenic or likely pathogenic variants outside your carrier results." />
    <Explain title="Why “pathogenic” rarely means “you will get it”" learn="Monogenic vs polygenic">
      <p>“Pathogenic” describes the variant, not you. Whether it matters depends on <Term t="Inheritance" label="inheritance" /> (one copy is usually harmless for recessive conditions), <Term t="Penetrance" label="penetrance" /> (many dominant variants affect only a minority of carriers), and the rest of your genome and life. Each card shows which applies.</p>
    </Explain>
  </Card>

  <Card id="predicted" title="Computer predictions" subtitle="Rare variants nobody has classified yet, flagged by prediction tools. Always Limited evidence.">
    <ClaimList {m} section="health" groups={['predicted']} empty="No rare, unclassified variants that the prediction tools agree are damaging in disease genes." />
    <Explain title="How the predictions work, and why they’re capped" learn="How this project grades">
      <p><Term t="AlphaMissense" /> (Google DeepMind) and <Term t="REVEL" /> score how likely a protein change is to be harmful; <Term t="LOEUF" /> says whether a gene tolerates broken copies. A variant only appears here if it is rare (under 0.1% in every population), sits in a known disease gene, and the tools agree (or REVEL alone reaches the ClinGen “strong” threshold). Even then it is a hypothesis: these tools are roughly 90% accurate on known variants, so across millions of variants they still raise false alarms. Recessive-gene predictions appear under Carrier.</p>
    </Explain>
  </Card>

  <Card id="disagree" title="Labs disagree" subtitle="At least one lab says pathogenic, others say uncertain or benign">
    <ClaimList {m} section="health" groups={['uncertain']} empty="No conflicting classifications with a pathogenic vote." />
  </Card>

  <Card id="risk" title="Risk factors" subtitle="Common variants with small, documented effects on risk">
    <ClaimList {m} section="health" groups={['risk']} limit={12} empty="No risk-factor variants found." />
    <Explain title="Small effects add up" learn="Risk numbers">
      <p>Each risk factor shifts risk only a little, and most common diseases depend on thousands of variants plus lifestyle. <Term t="Polygenic risk score" label="Polygenic scores" />{hasPart('health_scores', m) ? ' below' : ', not in this release,'} combine many variants into one percentile — a much better summary than any single entry here.</p>
    </Explain>
  </Card>

  {#if hasPart('repeats', m)}
  <Card title="Repeat expansions" subtitle="Short stretches of DNA that repeat (CAG CAG CAG…) and cause disease when they grow past a threshold, such as Huntington’s disease or myotonic dystrophy. A standard VCF can’t size them, so they are re-read from your reads.">
    <Repeats {m} />
  </Card>
  {/if}

  {#if hasPart('hla', m)}
  <Card title="Immune-system (HLA) types" subtitle="Your HLA genes shape how the immune system recognises threats. A few versions are among the strongest genetic links known for some conditions, in both directions.">
    <HlaList {m} />
  </Card>
  {/if}

  {#if hasPart('health_scores', m)}
  <Card title="Polygenic risk scores" subtitle="Your percentile for common diseases and health measures, against the 1000 Genomes reference people most similar to you. Click a score for details.">
    <PgsList {m} section="health" {sex} empty="Polygenic scores were not computed for this release." />
    <p class="small faint">A percentile is a tendency, not a forecast: lifestyle, family history and chance usually matter as much or more. Brain-related scores are on the <button class="link" onclick={() => go('brain')}>Brain &amp; mind</button> page.</p>
  </Card>
  {/if}

  <NotHere {m} page="health" />
  {#if Object.keys(counts).length}
    <p class="small faint">This release: {Object.entries(counts).map(([g, n]) => `${n} ${g}`).join(' · ')}. Carrier results are on the <button class="link" onclick={() => go('carrier')}>Carrier</button> page.</p>
  {/if}
</div>

<style>
  .cats { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 220px), 1fr)); gap: 14px 28px; margin-top: 14px; }
  .cat h4 { margin: 0 0 6px; font-stretch: 100%; font-weight: 600; display: flex; gap: 7px; align-items: center; color: var(--muted); }
  .cat h4 :global(svg) { color: var(--accent); }
  .chips { display: flex; flex-wrap: wrap; gap: 4px; }
  .gene { font: 600 0.82rem/1.2 'Archivo Variable', ui-sans-serif, system-ui, sans-serif; font-stretch: 82%; padding: 4px 7px; border-radius: 4px; border: 1px solid transparent; background: var(--panel-2); color: var(--text); }
  button.gene:hover { border-color: var(--accent); }
  .gene.note { background: color-mix(in srgb, var(--warn) 18%, var(--panel)); border-color: color-mix(in srgb, var(--warn) 50%, transparent); }
  .gene.flag { background: color-mix(in srgb, var(--bad) 22%, var(--panel)); border-color: var(--bad); }
  .gene.low { border: 1px dashed var(--faint); }
  .gene[aria-pressed='true'] { outline: 2px solid var(--accent); }
  .pick { margin-top: 14px; padding: 10px 14px; border-left: 3px solid var(--accent); background: var(--panel-2); }
  .legend { margin-top: 14px; display: flex; flex-wrap: wrap; gap: 6px 16px; align-items: center; }
  .legend .gene { display: inline-block; font-style: normal; padding: 2px 5px; margin-right: 3px; }
</style>
