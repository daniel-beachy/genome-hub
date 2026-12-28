<script lang="ts">
  // Medicines (pharmacogenomics): which versions of the drug-processing genes you carry, what that does to
  // each enzyme's "speed", and which published prescribing guidelines change because of it.
  // Data: pgx_genes / pgx_drugs (PharmCAT + Cyrius + T1K, built by stages/pgx.py), claims (section pgx).
  import type { Manifest } from '../lib/data';
  import type { SectionDef } from '../lib/sections';
  import { DATA } from '../lib/data';
  import { query, useRelease, type Row } from '../lib/db';
  import { go } from '../lib/router.svelte';
  import { OVERALL_PILL, CALL_PILL } from '../lib/evidence';
  import Card from '../components/Card.svelte';
  import PageHead from '../components/PageHead.svelte';
  import ClaimList from '../components/ClaimList.svelte';
  import Explain from '../components/Explain.svelte';
  import PhasePairs from '../components/PhasePairs.svelte';
  import Term from '../components/Term.svelte';
  import NotHere from '../components/NotHere.svelte';
  import { hasPart } from '../lib/parts';
  import Icon from '../components/Icon.svelte';
  import type { IconName } from '../lib/icons';

  let { m, def }: { m: Manifest; def: SectionDef } = $props();

  let genes = $state<Row[]>([]);
  let drugs = $state<Row[]>([]);
  let about = $state<Record<string, Row>>({});
  let loaded = $state(false);
  let error = $state('');
  let openGene = $state<string | null>(null);
  let openDrug = $state<string | null>(null);
  let search = $state('');

  $effect(() => {
    loaded = false;
    (async () => {
      try {
        await useRelease(m);
        genes = (await query('SELECT * FROM pgx_genes ORDER BY gene')).rows;
        drugs = (await query('SELECT * FROM pgx_drugs ORDER BY drug, matched DESC, source')).rows;
        about = {};
        if (m.tables.gene_about) {
          for (const r of (await query('SELECT * FROM gene_about WHERE gene IN (SELECT gene FROM pgx_genes)')).rows) about[r.gene] = r;
        }
      } catch (e) { error = String(e); }
      loaded = true;
    })();
  });

  // Enzyme "speed" scale for the gauge diagram.
  const SPEED = ['poor', 'intermediate', 'normal', 'rapid', 'ultrarapid'];
  const SPEED_LABEL = ['Poor', 'Intermediate', 'Normal', 'Rapid', 'Ultrarapid'];
  const SPEED_SHORT = ['Poor', 'Inter.', 'Normal', 'Rapid', 'Ultra']; // phone width: the full words overlap
  const speedIndex = (g: Row) => {
    const p = (g.phenotype ?? '').toLowerCase();
    if (p.includes('ultrarapid')) return 4;
    if (p.includes('rapid')) return 3;
    if (p.includes('intermediate') || p.includes('decreased')) return 1;
    if (p.includes('poor')) return 0;
    if (p.includes('normal')) return 2;
    return -1;
  };
  const gauged = $derived(genes.filter((g) => speedIndex(g) >= 0 && !g.gene.startsWith('HLA') && g.gene !== 'G6PD' && g.gene !== 'MT-RNR1'));
  const notable = $derived(genes.filter((g) => speedIndex(g) >= 0 && speedIndex(g) !== 2));
  const other = $derived(genes.filter((g) => !gauged.includes(g)));
  const untyped = $derived(genes.filter((g) => g.call_level === 'Not callable'));

  // Drug list: group the per-source rows by drug. The bucket is the strongest CPIC/DPWG tier, decided in the
  // pipeline from ClinPGx's curated flags (stages/pgx.py `tier`). FDA label rows are shown but never set the bucket.
  const GUIDE = new Set(['CPIC', 'DPWG']);
  const RANK = ['none', 'standard', 'note', 'change'];
  const byDrug = $derived.by(() => {
    const out = new Map<string, Row[]>();
    for (const d of drugs) (out.get(d.drug) ?? out.set(d.drug, []).get(d.drug)!).push(d);
    return [...out.entries()].map(([drug, rows]) => {
      const guideAll = rows.filter((r) => GUIDE.has(r.source));
      const guide = guideAll.filter((r) => r.matched);
      // No CPIC/DPWG guideline: an FDA label that matched you, else listed as "not for your result" (never hidden).
      const tier = guideAll.length ? guideAll.reduce((t, r) => (RANK.indexOf(r.tier) > RANK.indexOf(t) ? r.tier : t), 'none')
        : rows.some((r) => r.matched) ? 'fda' : 'none';
      const best = guide.find((r) => r.overall === 'Strong') ?? guide.find((r) => r.overall === 'Moderate') ?? guide[0];
      // CPIC and DPWG reach different conclusions for your genotype (e.g. venlafaxine: "no action" vs "avoid").
      const bySrc = new Map<string, string>();
      for (const r of guide) bySrc.set(r.source, RANK.indexOf(r.tier) > RANK.indexOf(bySrc.get(r.source) ?? 'none') ? r.tier : bySrc.get(r.source)!);
      const differ = bySrc.size > 1 && new Set(bySrc.values()).size > 1;
      return { drug, tier, differ, rows: rows.filter((r) => r.matched), guide,
        notes: rows.filter((r) => !r.matched && r.tier === 'note'), unmatched: rows.some((r) => r.matched || r.tier === 'note') ? [] : rows,
        genes: [...new Set(rows.flatMap((r) => r.genes ?? []))].sort(), overall: best?.overall ?? null };
    });
  });
  const q = $derived(search.trim().toLowerCase());
  const match = (d: { drug: string; genes: string[] }) => !q || d.drug.toLowerCase().includes(q) || d.genes.some((g) => g.toLowerCase().includes(q));
  const inTier = (t: string) => byDrug.filter((d) => d.tier === t && match(d));
  // Gene description: MedlinePlus (written for the public, expert-reviewed) first, else NCBI Gene's summary.
  const aboutGene = (g: string) => {
    const a = about[g];
    if (a?.medlineplus_text) return { name: a.name, text: a.medlineplus_text, src: 'MedlinePlus Genetics', url: a.medlineplus_url, when: a.medlineplus_reviewed ? `reviewed ${a.medlineplus_reviewed}` : '', machine: false };
    if (a?.ncbi_summary) {
      const machine = !['RefSeq', 'OMIM'].includes(a.ncbi_summary_source);
      return { name: a.name, text: a.ncbi_summary, src: `NCBI Gene (${a.ncbi_summary_source})`, url: a.ncbi_url, machine,
        when: machine ? 'machine-generated from gene annotations; can describe unrelated functions' : `written by ${a.ncbi_summary_source} curators` };
    }
    return a?.name ? { name: a.name, text: '', src: 'NCBI Gene', url: a.ncbi_url, when: '', machine: false } : null;
  };
  const firstPara = (t: string) => t.split(/\n/)[0];

  // Guideline text arrives as HTML fragments (lists, <br>, entities): turn it into plain text with bullets.
  function plain(html: string | null | undefined): string {
    if (!html) return '';
    const s = html.replace(/<li>/gi, '\n• ').replace(/<br\s*\/?>/gi, '\n').replace(/<\/(p|ul|ol)>/gi, '\n');
    const t = new DOMParser().parseFromString(s, 'text/html').body.textContent ?? '';
    return t.replace(/\n{3,}/g, '\n\n').trim();
  }
  const json = (s: string | null | undefined, d: any = null) => { try { return s ? JSON.parse(s) : d; } catch { return d; } };
  // The kinds of advice, strongest first. Folded ones say what they hold.
  interface Tier { id: string; icon: IconName; title: string; count: string; about: string; folded: boolean }
  const TIERS: Tier[] = [
    { id: 'change', icon: 'warn', title: 'Guidance differs for you', count: 'where guidance differs for you', folded: false,
      about: 'A guideline recommends a different dose or a different drug for someone with your genes.' },
    { id: 'note', icon: 'note', title: 'Worth knowing', count: 'worth knowing about', folded: false,
      about: 'No change by default, but the guideline adds advice — monitoring, what to do if the drug doesn’t work, or a dose calculator.' },
    { id: 'standard', icon: 'check', title: 'Standard guidance', count: 'with standard guidance', folded: true,
      about: 'Guidelines exist and say “use as normal” for your genotype. Reassuring, and still worth knowing.' },
    { id: 'fda', icon: 'book', title: 'Mentioned only on FDA labels', count: 'only on FDA labels', folded: true,
      about: 'The US drug label mentions one of these genes, but no CPIC or DPWG guideline exists. Weaker, and not graded.' },
    { id: 'none', icon: 'close', title: 'Guideline exists, but not for your result', count: 'not for your result', folded: true,
      about: 'A guideline or FDA label covers this drug, but only for genotypes you don’t have (for example a risk version you don’t carry, or G6PD deficiency).' },
  ];
  let unfolded = $state<Record<string, boolean>>({});
  function jump(id: string) {
    unfolded[id] = true;
    requestAnimationFrame(() => document.getElementById(`advice-${id}`)?.scrollIntoView({ behavior: 'smooth' }));
  }
  const toGene = (g: string) => { openGene = g; requestAnimationFrame(() => document.getElementById(`gene-${g}`)?.scrollIntoView({ behavior: 'smooth', block: 'center' })); };
  const reportUrl = $derived(m.documents.pgx_report ? DATA + m.documents.pgx_report.path : null);
  // CPIC population codes, spelled out.
  const POP: Record<string, string> = { CVI: 'heart/vascular use', NVI: 'stroke/brain-vessel use', ACS: 'after a heart attack', PCI: 'after a stent', 'non-ACS': 'not after a heart attack', 'non-PCI': 'no stent' };
  const popLabel = (p: string) => p.split(/\s+/).map((w) => POP[w] ?? w).join(', ');
  const geneRow = (g: string) => genes.find((x) => x.gene === g);
  // Compact diplotype for the gauge: long allele names collapse to their bracketed short name ("…(HapB3)" -> "HapB3").
  const shortDip = (d: string | null) =>
    !d || d.length <= 14 ? (d ?? '') : d.split('/').map((a) => /\(([^()]+)\)\s*$/.exec(a)?.[1] ?? (a.length > 12 ? a.slice(0, 11) + '…' : a)).join('/');
</script>

<div class="grid">
  <PageHead {def}>How your versions of the drug-processing genes change the way your body handles common medicines, and what the published prescribing guidelines say for someone with your genes.</PageHead>

  <Explain title="How to read this page (start here)" learn="Pharmacogenomics">
    <p>Most drugs are cleared or activated by a few enzymes, mainly in the liver. Your genes decide which <Term t="Star allele" label="versions" /> of those enzymes you make, and so how <em>fast</em> they work — your <Term t="Metaboliser phenotype" label="metaboliser type" />:</p>
    <ul>
      <li><strong>Poor / intermediate</strong> — the enzyme is slow. A drug it clears can build up (more side effects); a <Term t="Prodrug" label="pro-drug" /> it activates (codeine, clopidogrel) may not work.</li>
      <li><strong>Normal</strong> — what dosing labels assume.</li>
      <li><strong>Rapid / ultrarapid</strong> — the opposite: drugs are cleared too quickly, or pro-drugs over-activated.</li>
    </ul>
    <p>Expert panels (<Term t="CPIC" /> in the US, <Term t="DPWG" /> in the Netherlands) publish what a prescriber should do for each type. This page runs <Term t="PharmCAT" /> — the standard open tool, used by clinical labs — on your data and shows every guideline that matches you.</p>
    <p><strong>This is not a reason to start, stop or change a medicine on your own.</strong> It is something to show a doctor or pharmacist, ideally after confirming with a clinical pharmacogenomic test.</p>
  </Explain>

  {#if !loaded}
    <p class="muted small">Loading your medicine results…</p>
  {:else if error}
    <p class="small warn">{error}</p>
  {:else}
    <div class="ledger" role="group" aria-label="Medicines by kind of advice">
      {#each TIERS as t (t.id)}{@const n = byDrug.filter((d) => d.tier === t.id).length}
        {#if n}<button onclick={() => jump(t.id)}><b>{n}</b>{t.count}</button>{/if}{/each}
    </div>

    <Card title="Your enzyme speeds" subtitle="Each row is a gene; the mark shows how fast your version of the enzyme works compared with the typical version">
      <div class="gauge">
        <div class="ghead" aria-hidden="true"><span></span><div class="scale">{#each SPEED_LABEL as l, i}<span title={l}><span class="long">{l}</span><span class="short">{SPEED_SHORT[i]}</span></span>{/each}</div></div>
        {#each gauged as g}
          {@const i = speedIndex(g)}
          <button class="grow" class:differs={i !== 2} aria-label={`${g.gene}: ${g.phenotype}, ${g.diplotype}. Show details`} title={`${g.diplotype} · ${g.phenotype}`} onclick={() => toGene(g.gene)}>
            <span class="gname">{g.gene}</span>
            <span class="scale track"><span class="at" style:grid-column={i + 1}><i></i><span class="dip mono">{shortDip(g.diplotype)}</span></span></span>
          </button>
        {/each}
      </div>
      <p class="small muted">
        {#if notable.length}You differ from “normal” in <strong>{notable.length}</strong> gene{notable.length > 1 ? 's' : ''}: {notable.map((g) => `${g.gene} (${g.phenotype.toLowerCase()})`).join(', ')}. That is typical — almost everyone has at least one.{:else}All typed enzymes are in the normal range.{/if}
        Click a row for details.
      </p>
      <Explain title="Why “intermediate” isn’t a disease">
        <p>These are normal human variations, not illnesses. A slow enzyme only matters when you take a drug that depends on it — then the guideline might suggest a different dose or a different drug. About 95% of people have at least one gene on this page that changes some guideline.</p>
      </Explain>
    </Card>

    <Card title="Medicines" subtitle="Every published guideline that matches your genotypes">
      <div class="row search">
        <input type="search" placeholder="Search a drug or gene (e.g. codeine, CYP2C19)" bind:value={search} aria-label="Search drugs" />
        {#if q}<span class="small faint">{byDrug.filter(match).length} match</span>{/if}
      </div>

      {#each TIERS as t (t.id)}
        {@const list = inTier(t.id)}
        {#if list.length || !t.folded}
          {@const shut = t.folded && !unfolded[t.id] && !q}
          <section class="tier" id="advice-{t.id}">
            {#if t.folded}
              <h4><button class="fold" aria-expanded={!shut} onclick={() => (unfolded[t.id] = !unfolded[t.id])}><Icon name={t.icon} /> {t.title} <span class="faint">{list.length}</span> <span class="chev"><Icon name="right" /></span></button></h4>
            {:else}
              <h4><Icon name={t.icon} /> {t.title} <span class="faint">{list.length}</span></h4>
            {/if}
            <p class="small muted">{t.about}</p>
            {#if !shut}{@render drugList(list, 'No matching drugs.')}{/if}
          </section>
        {/if}
      {/each}

      <Explain title="Where the advice comes from, and how it is graded" learn="How this project grades">
        <p><strong>CPIC</strong> rates each recommendation Strong / Moderate / Optional; <strong>DPWG</strong> recommendations are graded Moderate here; FDA label text is shown but not graded. The pill on each drug is the <em>overall</em> grade — the weaker of the guideline’s strength and how sure we are of your genotype (e.g. CYP2D6 is capped at Moderate because its call is Medium confidence). Some drugs appear more than once because the guideline differs by situation (e.g. clopidogrel for heart stents vs. stroke).</p>
      </Explain>
    </Card>

    <Card title="Your genes, one by one" subtitle="Diplotype (your two versions), what it means, and how sure we are">
      <div class="genes">
        {#each genes as g (g.gene)}
          {@const open = openGene === g.gene}
          {@const det = json(g.outside_detail)}
          {@const voi = json(g.variants_of_interest, [])}
          <div class="gene" id={`gene-${g.gene}`} class:open class:untyped={g.call_level === 'Not callable'}>
            <button class="ghd" aria-expanded={open} onclick={() => (openGene = open ? null : g.gene)}>
              <span class="gsym">{g.gene}</span>
              <span class="ph">{g.phenotype} <span class="mono dip2" title={g.diplotype}>{shortDip(g.diplotype)?.replaceAll('/', '/\u200b') || 'not typed'}</span></span>
              <span class="pill {OVERALL_PILL[g.overall]}" title="Overall confidence: the weaker of evidence and call">{g.overall}</span>
            </button>
            {#if open}
              <div class="gbody small">
                {#if aboutGene(g.gene)}
                  {@const ab = aboutGene(g.gene)!}
                  {#if ab.name}<p><strong>{g.gene}</strong> = <em>{ab.name}</em></p>{/if}
                  {#if ab.machine}
                    <details><summary class="faint">Technical summary (machine-generated)</summary><p class="faint">{ab.text}</p></details>
                  {:else if ab.text}<p>{firstPara(ab.text)}</p>{/if}
                  {#if !ab.machine && firstPara(ab.text) !== ab.text}<details><summary class="faint">More about {g.gene}</summary><p class="rec">{ab.text.slice(firstPara(ab.text).length).trim()}</p></details>{/if}
                  <p class="faint">From <a href={ab.url} target="_blank" rel="noreferrer">{ab.src} ↗</a>{ab.when ? ` · ${ab.when}` : ''}</p>
                {/if}
                {#if g.allele1_function || g.allele2_function}
                  <p>{#if g.allele2}Your two copies: <span class="mono">{g.allele1}</span> — {g.allele1_function ?? 'unknown function'}; <span class="mono">{g.allele2}</span> — {g.allele2_function ?? 'unknown function'}.{:else}Your version: <span class="mono">{g.allele1}</span> — {g.allele1_function ?? 'unknown function'}.{/if}
                    {#if g.activity_score && g.activity_score !== 'n/a'}<Term t="Activity score" /> <strong>{g.activity_score}</strong> (typical = 2).{/if}</p>
                {/if}
                <div class="row">
                  <span>Evidence <span class="pill {OVERALL_PILL[g.evidence_level]}">{g.evidence_level}</span></span>
                  <span>Your call <span class="pill {CALL_PILL[g.call_level]}">{g.call_level}</span></span>
                  {#if g.call_source}<span class="faint">Called by {g.call_source}</span>{/if}
                </div>
                <ul class="reasons">
                  {#each [...(g.evidence_reasons ?? []), ...(g.call_reasons ?? [])] as r}<li>{r}</li>{/each}
                </ul>
                {#if g.positions_total}
                  <p class="faint">{g.positions_total} defining positions checked · {g.positions_variant} differ from the reference · {g.positions_missing} unreadable{#if g.missing_rsids?.length}{' '}({g.missing_rsids.slice(0, 6).join(', ')}{g.missing_rsids.length > 6 ? '…' : ''}){/if}.</p>
                {/if}
                {#if voi.length}
                  <p>Your variant positions: {#each voi as v, k}<span class="mono">{v.rsid ?? v.pos} {v.call}</span>{k < voi.length - 1 ? ' · ' : ''}{/each}</p>
                {/if}
                {#if g.gene === 'CYP2D6' && det}
                  <p class="note">Called from your reads by <Term t="Cyrius" /> (it counts gene copies and resolves the look-alike CYP2D7 pseudogene). Copies of CYP2D6 found: <strong>{det.total_cn != null ? det.total_cn - 2 : '?'}</strong> (2 is typical). {#if det.warnings?.length}Caution: {det.warnings.join('; ')}.{' '}{/if}Cyrius was validated on Illumina data; yours is DNBSEQ, so call confidence is capped at Medium.</p>
                {/if}
                {#if g.gene.startsWith('HLA') && det}
                  <p class="note">Typed from your reads by <Term t="T1K" /> against IPD-IMGT/HLA {det.imgt_hla}. PharmCAT only checks for the specific risk versions named in guidelines. Your result: {g.phenotype}.</p>
                {/if}
                {#if g.gene === 'MT-RNR1' && det}
                  <p class="note">Read from your mitochondrial variants ({(det.callable_fraction * 100).toFixed(0)}% of the gene readable). Result: {det.call}{det.function ? ` — ${det.function}` : ''}.{#if det.variants_in_gene?.length}{' '}Other variants in the gene (not linked to drug response): {det.variants_in_gene.map((v: any) => v.name).join(', ')}.{/if}</p>
                {/if}
                {#if g.messages?.length}
                  <details><summary class="faint">PharmCAT notes ({g.messages.length})</summary>{#each g.messages as msg}<p class="faint">{msg}</p>{/each}</details>
                {/if}
                {#if g.related_drugs?.length}
                  <p>Related drugs: {#each g.related_drugs.slice(0, 30) as d, k}<button class="link" onclick={() => { search = d; openDrug = d; }}>{d}</button>{k < Math.min(g.related_drugs.length, 30) - 1 ? ', ' : ''}{/each}{#if g.related_drugs.length > 30}<span class="faint">{' '}and {g.related_drugs.length - 30} more — search below.</span>{/if}</p>
                {/if}
                <button class="link" onclick={() => go('variants', g.gene)}>Browse your variants in {g.gene} <Icon name="right" /></button>
              </div>
            {/if}
          </div>
        {/each}
      </div>
      {#if untyped.length}
        <p class="small faint">Not typed: {untyped.map((g) => g.gene).join(', ')} — {m.truth_set ? 'this demo has no reads, X chromosome or mitochondrial data to type them from' : 'too many defining positions were unreadable'}.</p>
      {/if}
      <Explain title="Star alleles, diplotypes and why some genes need special tools" learn="Pharmacogenomics">
        <p>Pharmacogenes are described by named versions called <Term t="Star allele" label="star alleles" />: <span class="mono">*1</span> is usually the typical one, other numbers are specific combinations of variants. You have two copies, so your result is a pair — a <Term t="Diplotype" label="diplotype" /> such as <span class="mono">*1/*4</span>.</p>
        <p>Most genes can be read straight from your variant list. Three can’t: <strong>CYP2D6</strong> has a near-identical neighbour (CYP2D7) and is often duplicated or deleted, so it needs copy-number counting from the raw reads (<Term t="Cyrius" />); <strong>HLA</strong> genes have thousands of versions and need a dedicated typer (<Term t="T1K" />); <strong>MT-RNR1</strong> sits in mitochondrial DNA. These are passed to PharmCAT as <Term t="Outside call" label="outside calls" />.</p>
      </Explain>
    </Card>

    {#if hasPart('pgx_phase', m)}
    <Card title="Which copy each change is on" subtitle="A star allele is a set of changes on one copy. Where you have two or more changes in a medicine gene, reads that cover them show which sit together.">
      <PhasePairs {m} sections={['pgx']} />
    </Card>
    {/if}

    <div class="grid cols-2">
      <Card title="More detail" subtitle="The full PharmCAT report and the evidence behind it">
        <ul class="small">
          {#if reportUrl}<li><a href={reportUrl} target="_blank" rel="noreferrer">Open the full PharmCAT report ↗</a> — the same report a clinical lab would review, with every allele and citation.</li>{/if}
          <li>Knowledge used: PharmCAT {m.knowledge?.versions?.pharmcat ?? ''} (CPIC/DPWG/FDA via ClinPGx){#if m.knowledge?.versions?.imgt_hla}, IPD-IMGT/HLA {m.knowledge.versions.imgt_hla}{/if}. Refreshed with <span class="mono">wgs knowledge refresh</span>; changes show on <button class="link" onclick={() => go('changes')}>What changed</button>.</li>
          <li>Your data is GRCh37; PharmCAT is built for GRCh38. Only the ~1,200 positions it checks are translated, each verified against the reference — see <span class="mono">pgx_positions</span> in the SQL tab.</li>
        </ul>
      </Card>
      {#if !m.truth_set}
      <Card title="Compare with tellmeGen" subtitle="Coming at this checkpoint">
        <p class="small muted">Your tellmeGen download didn’t include their pharmacogenetics report. If you download it from your tellmeGen account and drop it in <span class="mono">WGS/05_Reports</span>, it can be compared gene by gene here.</p>
      </Card>
      {/if}
    </div>

    <Card title="Single-variant drug-response entries (ClinVar)" subtitle="Secondary: single variants ClinVar links to a drug response, many from older research studies. 0★ means a submitter gave no review criteria, so it is graded Limited — a lead, not a finding. The gene-level results above are what prescribers use.">
      <ClaimList {m} section="pgx" groups={['drug_response']} limit={10} empty="No ClinVar drug-response variants." />
    </Card>
    <NotHere {m} page="pgx" />
  {/if}
</div>

{#snippet drugList(list: any[], empty: string)}
  {#if !list.length}
    <p class="small muted">{empty}</p>
  {:else}
    <div class="drugs">
      {#each list as d (d.drug)}
        {@const open = openDrug === d.drug}
        <div class="drug" class:open>
          <button class="dhd" aria-expanded={open} onclick={() => (openDrug = open ? null : d.drug)}>
            <span class="dname">{d.drug}</span>
            <span class="faint small narrow">{d.genes.join(', ')}</span>
            <span class="spacer"></span>
            {#if d.differ}<span class="pill warn" title="The US (CPIC) and Dutch (DPWG) panels reach different conclusions for your genotype — open to compare. The bucket follows the more cautious one."><Icon name="scale" /> guidelines differ</span>{/if}
            {#if d.notes.length}<span class="pill soon" title="Has a guideline note — open for details"><Icon name="note" /> note</span>{/if}
            {#if d.overall}<span class="pill {OVERALL_PILL[d.overall]}">{d.overall}</span>{/if}
          </button>
          {#if open}
            <div class="dbody small">
              {#each d.rows as r}
                <div class="src">
                  <div class="row">
                    <span class="pill">{r.source}</span>
                    {#if r.classification && r.classification !== 'Unspecified'}<span class="faint">strength: {r.classification}</span>{/if}
                    {#if r.population && r.population !== 'general'}<span class="faint" title={r.population}>· {popLabel(r.population)}</span>{/if}
                    <span class="spacer"></span>
                    {#if r.url}<a href={r.url} target="_blank" rel="noreferrer">source ↗</a>{/if}
                  </div>
                  <p class="faint">For: {(r.phenotypes ?? []).join('; ')}</p>
                  <p class="rec">{plain(r.recommendation)}</p>
                  {#if r.implications?.length}<p class="faint">Why: {r.implications.map(plain).join(' ')}</p>{/if}
                </div>
              {/each}
              {#each d.notes as r}
                <div class="src">
                  <div class="row"><span class="pill">{r.source}</span><span class="faint">note — no single recommendation</span><span class="spacer"></span>{#if r.url}<a href={r.url} target="_blank" rel="noreferrer">source ↗</a>{/if}</div>
                  {#each r.messages as msg}<p class="rec">{plain(msg)}</p>{/each}
                </div>
              {/each}
              {#each d.unmatched as r}
                <div class="src">
                  <div class="row"><span class="pill">{r.source}</span><span class="faint">no recommendation for your genotype</span><span class="spacer"></span>{#if r.url}<a href={r.url} target="_blank" rel="noreferrer">source ↗</a>{/if}</div>
                </div>
              {/each}
              {#each d.genes as gname}
                {@const gr = geneRow(gname)}
                {#if gr}<button class="link" onclick={() => toGene(gname)}>Your {gname}: {gr.diplotype ?? 'not typed'} ({gr.phenotype}) <Icon name="right" /></button><br />{/if}
              {/each}
            </div>
          {/if}
        </div>
      {/each}
    </div>
  {/if}
{/snippet}

<style>
  /* The speed scale: five steps, the typical one shaded, a mark where this person's version sits */
  .gauge { margin-bottom: 12px; max-width: 900px; }
  .ghead, .grow { display: grid; grid-template-columns: 92px minmax(0, 1fr); align-items: center; }
  .scale { display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); }
  .ghead span { font-size: 0.8rem; color: var(--muted); text-align: center; }
  .grow { width: 100%; background: none; border: 0; border-radius: 0; padding: 0; text-align: left; }
  .gname { font-weight: 640; font-stretch: 88%; }
  .track { position: relative; height: 32px; align-items: center; background: linear-gradient(90deg, transparent 40%, var(--panel-2) 40% 60%, transparent 60%); }
  .track::before { content: ''; position: absolute; left: 10%; right: 10%; top: 50%; height: 1px; background: var(--border); }
  .grow:hover .track::before { background: var(--accent); }
  .grow:hover .gname { color: var(--accent); }
  .at { position: relative; display: flex; align-items: center; justify-content: center; }
  .at i { width: 6px; height: 20px; border-radius: 3px; background: var(--stain-3); }
  .differs .at i { background: var(--mark); }
  .dip { position: absolute; left: calc(50% + 9px); padding: 0 4px; background: var(--panel); font-size: 0.76rem; color: var(--muted); white-space: nowrap; }
  .at[style*='3'] .dip { background: var(--panel-2); }
  .differs .gname, .differs .dip { color: var(--text); }
  .short { display: none; }

  .search { margin-bottom: 4px; }
  .search input { flex: 1; min-width: 0; max-width: 520px; }
  .tier { margin-top: 20px; }
  h4 { margin: 0 0 2px; font-size: 1.05rem; }
  h4 > :global(svg), .fold > :global(svg) { color: var(--accent); margin-right: 3px; }
  h4 .faint { font-weight: 400; }
  .fold { text-align: left; background: none; border: 0; padding: 0; font: inherit; font-stretch: inherit; }
  .fold:hover { color: var(--accent); }
  .chev { display: inline-block; color: var(--faint); transition: transform 0.12s; }
  .fold[aria-expanded='true'] .chev { transform: rotate(90deg); }
  .tier > p { margin: 0 0 8px; }

  .genes, .drugs { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 420px), 1fr)); gap: 0 32px; }
  .gene, .drug { border-top: 1px solid var(--border); min-width: 0; }
  .gene.open, .drug.open { grid-column: 1 / -1; }
  .ghd { display: grid; grid-template-columns: 82px minmax(0, 1fr) auto; gap: 10px; align-items: baseline; width: 100%; background: none; border: 0; border-radius: 0; padding: 9px 2px; text-align: left; }
  .gsym { font-weight: 640; font-stretch: 88%; }
  .ghd:hover .gsym, .dhd:hover .dname { color: var(--accent); }
  .ph { font-size: 0.92rem; overflow-wrap: anywhere; }
  .dip2 { font-size: 0.8rem; color: var(--faint); margin-left: 4px; }
  .untyped .gsym, .untyped .ph { color: var(--muted); }
  .gbody, .dbody { background: var(--panel-2); border-radius: 6px; padding: 6px 16px 12px; margin-bottom: 12px; }
  .gbody p { margin: 8px 0; max-width: 100ch; }
  .gbody .row .pill { margin-left: 6px; }
  .reasons { margin: 6px 0; padding-left: 18px; color: var(--muted); }
  .note { padding: 6px 10px; border-left: 3px solid var(--accent); }
  .dhd { display: flex; flex-wrap: wrap; gap: 2px 10px; align-items: baseline; width: 100%; background: none; border: 0; border-radius: 0; padding: 9px 2px; text-align: left; }
  .dhd .pill:last-child { margin-left: auto; }
  .dname { font-weight: 600; text-transform: capitalize; }
  .src { padding: 8px 0; }
  .src + .src { border-top: 1px solid var(--border); }
  .src p { margin: 4px 0; max-width: 100ch; }
  .rec { white-space: pre-line; }
  @media (max-width: 700px) { .ghead, .grow { grid-template-columns: 76px minmax(0, 1fr); } .dip { display: none; } .dip2 { display: block; margin: 0; } .long { display: none; } .short { display: inline; } }
</style>
