<script lang="ts">
  import { loadIndex, loadManifest, loadDoc, loadFindings, type Index, type Manifest } from './lib/data';
  import { route, go } from './lib/router.svelte';
  import { SECTION_DEFS, GROUPS } from './lib/sections';
  import Missing from './sections/Missing.svelte';
  import { hasPage, missingParts, missingTitle } from './lib/parts';
  import Icon from './components/Icon.svelte';
  import Overview from './sections/Overview.svelte';
  import QC from './sections/QC.svelte';
  import Variants from './sections/Variants.svelte';
  import Sql from './sections/Sql.svelte';
  import Learn from './sections/Learn.svelte';
  import Upcoming from './sections/Upcoming.svelte';
  import Changes from './sections/Changes.svelte';
  import Health from './sections/Health.svelte';
  import Carrier from './sections/Carrier.svelte';
  import Medicines from './sections/Medicines.svelte';
  import Traits from './sections/Traits.svelte';
  import Brain from './sections/Brain.svelte';
  import Ancestry from './sections/Ancestry.svelte';
  import Highlights from './sections/Highlights.svelte';
  import Findings from './sections/Findings.svelte';
  import SyncBanner from './components/SyncBanner.svelte';

  const PORTFOLIO = 'https://daniel-beachy.github.io';
  let theme = $state(localStorage.getItem('theme') ?? 'dark');
  $effect(() => { document.documentElement.dataset.theme = theme; localStorage.setItem('theme', theme); });

  let menuOpen = $state(false);
  let index = $state<Index | null>(null);
  let releaseId = $state<string>('');
  let m = $state<Manifest | null>(null);
  let error = $state('');
  let none = $state(false); // no results at all, as opposed to a file that failed to load
  let sections = $state<any[]>([]);
  let qc = $state<any>(null);
  const sex = $derived<string | undefined>(qc?.inferred_sex?.call ?? undefined);
  let findings = $state<any | null>(null);
  loadFindings().then((f) => (findings = f));
  const navDefs = $derived(SECTION_DEFS.filter((s) => (s.id !== 'findings' || findings) && (!m || hasPage(s.id, m))));
  const gaps = $derived(!!m && SECTION_DEFS.some((s) => !hasPage(s.id, m!) || missingParts(s.id, m!, qc).length));

  loadIndex().then((i) => { index = i; releaseId = i.latest ?? i.releases[0]?.id; })
    .catch((e) => { none = /^Error: 404/.test(String(e)); error = none ? `Could not find any analysis results (${e}). Run the pipeline, then reopen the dashboard.` : String(e); });

  $effect(() => {
    const entry = index?.releases.find((r) => r.id === releaseId);
    if (!entry) return;
    loadManifest(entry).then(async (mm) => {
      m = mm;
      sections = (await loadDoc(mm, 'sections')) ?? [];
      qc = await loadDoc<any>(mm, 'qc');
    }).catch((e) => (error = String(e)));
  });

  const def = $derived(SECTION_DEFS.find((s) => s.id === route.tab) ?? SECTION_DEFS[0]);
  // A page this release has no results for opens the list of what's missing, whether typed, linked or bookmarked.
  const missing = $derived(route.tab === 'missing' || (!!m && !hasPage(def.id, m)));
  const here = $derived(missing && m ? missingTitle(m) : def.title);
  $effect(() => { document.title = `${here} · Genome Hub`; });
</script>

<svelte:window onkeydown={(e) => { if (e.key === 'Escape') menuOpen = false; }} />

<a class="skip" href="#main" onclick={(e) => { e.preventDefault(); document.getElementById('main')?.focus(); }}>Skip to the page</a>
<div class="shell">
  <header>
    <div class="bar">
      <a class="brand" href="#/overview"><img src="./favicon.svg" alt="" width="26" height="26" /><span>Genome Hub</span></a>
      <span class="here narrow">{here}</span>
      <button class="menu" aria-expanded={menuOpen} aria-controls="nav" onclick={() => (menuOpen = !menuOpen)}><Icon name={menuOpen ? 'close' : 'menu'} /> Menu</button>
    </div>
    <div class="side" id="nav" class:open={menuOpen}>
      <nav aria-label="Sections">
        {#each GROUPS as [g, label]}
          <div class="group">
            {#if label}<p class="narrow">{label}</p>{/if}
            {#each navDefs.filter((s) => s.group === g) as s (s.id)}
              <a href={`#/${s.id}`} class:active={!missing && def.id === s.id} aria-current={!missing && def.id === s.id ? 'page' : undefined}
                onclick={(e) => { e.preventDefault(); menuOpen = false; go(s.id); }}><Icon name={s.icon} /> {s.title}</a>
            {/each}
          </div>
        {/each}
        {#if m && gaps}
          <div class="group">
            <a href="#/missing" class:active={missing} aria-current={missing ? 'page' : undefined}
              onclick={(e) => { e.preventDefault(); menuOpen = false; go('missing'); }}><Icon name="puzzle" /> {missingTitle(m)}</a>
          </div>
        {/if}
      </nav>
      <div class="foot small">
        <button class="theme" type="button" onclick={() => (theme = theme === 'dark' ? 'light' : 'dark')}><Icon name={theme === 'dark' ? 'sun' : 'moon'} /> {theme === 'dark' ? 'Light' : 'Dark'} theme</button>
        {#if index && index.releases.length > 1}
          <label class="muted">Release <select bind:value={releaseId}>{#each index.releases as r}<option value={r.id}>{r.id}</option>{/each}</select></label>
        {:else if m}<span class="faint" title="Each pipeline run creates a dated release">Release {m.id}</span>{/if}
        {#if m}<span class="faint">Sample {m.sample}</span>{/if}
        {#if m?.truth_set}<a href={PORTFOLIO} target="_blank" rel="noreferrer" title="More projects by Daniel Beachy">More projects <Icon name="external" /></a>{/if}
      </div>
    </div>
  </header>

  <div class="page">
  <SyncBanner />
  {#if m?.truth_set}
    <div class="demo small" role="note">
      <strong>Demo</strong>
      <span>This is <b>{m.sample}</b>, a reference genome shared openly through the Personal Genome
        Project, not the dashboard owner's genome. Its genotypes are the
        {#if m.truth_set.url}<a href={m.truth_set.url} target="_blank" rel="noreferrer">{m.truth_set.label}</a>{:else}{m.truth_set.label}{/if}
        inside its confident regions; with no raw reads, the read-based checks are left out.</span>
    </div>
  {/if}

<main id="main" tabindex="-1">
  {#if error}
    {#if !none}<div class="card"><h2>This didn’t load</h2><p>The results are there, but a file didn’t arrive. That is usually the connection.</p>
      <button class="primary" onclick={() => location.reload()}>Try again</button><p class="small faint err">{error}</p></div>
    {:else}<div class="card"><h2>No data yet</h2><p>{error}</p><p class="small muted">The dashboard looks for <code>wgs-data/releases/index.json</code> next to (or above) the launcher.</p></div>{/if}
  {:else if !m}
    <p class="muted">Loading your genome…</p>
  {:else if missing}<Missing {m} {qc} status={sections} focus={route.tab === 'missing' ? '' : def.id} />
  {:else if def.id === 'overview'}<Overview {m} index={index!} />
  {:else if def.id === 'qc'}<QC {m} {def} />
  {:else if def.id === 'changes'}<Changes {m} {def} index={index!} />
  {:else if def.id === 'variants'}<Variants {m} {def} {sex} />
  {:else if def.id === 'sql'}<Sql {m} {def} />
  {:else if def.id === 'learn'}<Learn {theme} />
  {:else if def.id === 'pgx' && m.tables.pgx_genes}<Medicines {m} {def} />
  {:else if def.id === 'health' && m.tables.claims}<Health {m} {def} {sex} />
  {:else if def.id === 'carrier' && m.tables.claims}<Carrier {m} {def} />
  {:else if def.id === 'traits' && (m.tables.trait_snps || m.tables.pgs_scores)}<Traits {m} {def} {sex} />
  {:else if def.id === 'brain' && (m.tables.brain_variants || m.tables.pgs_scores)}<Brain {m} {def} {sex} />
  {:else if def.id === 'ancestry' && (m.tables.ancestry_components || m.tables.haplogroups)}<Ancestry {m} {def} {sex} />
  {:else if def.id === 'highlights' && m.tables.highlights}<Highlights {m} {def} />
  {:else if def.id === 'findings' && findings}<Findings doc={findings} {def} />
  {:else}<Upcoming {def} {m} status={sections.find((x) => x.id === (def.module ?? def.id))} />
  {/if}
</main>

<footer class="small faint">
  <p>For learning and curiosity — not a medical test or diagnosis. Discuss anything health-related with a clinician and confirm with a clinical-grade test.
    {#if m?.truth_set}Demo built from public reference data (HG002, Genome in a Bottle).{:else}Runs entirely on this computer; your genome never leaves it.{/if} · <a href={PORTFOLIO} target="_blank" rel="noreferrer">daniel-beachy.github.io</a></p>
</footer>
  </div>
</div>

<style>
  .shell { display: grid; grid-template-columns: 216px minmax(0, 1fr); min-height: 100vh; }
  header { position: sticky; top: 0; height: 100vh; display: flex; flex-direction: column; background: var(--panel); border-right: 1px solid var(--border); z-index: 20; }
  .bar { display: flex; align-items: center; gap: 12px; padding: 18px 18px 10px; }
  .brand { display: flex; align-items: center; gap: 10px; font-weight: 680; font-stretch: 112%; font-size: 1.05rem; color: var(--text); }
  .brand:hover { text-decoration: none; }
  .menu, .here { display: none; }
  .side { display: flex; flex-direction: column; flex: 1; min-height: 0; overflow-y: auto; }
  .group { padding: 0 10px 10px; }
  .group p { margin: 8px 8px 4px; color: var(--faint); font-size: 0.85rem; }
  nav a { display: flex; gap: 10px; align-items: center; padding: 6px 8px; border-radius: 6px; color: var(--muted); }
  nav a:hover { color: var(--text); background: var(--panel-2); text-decoration: none; }
  nav a.active { color: var(--text); background: var(--chip); font-weight: 600; }
  nav a.active :global(svg) { color: var(--mark); }
  .foot { margin-top: auto; padding: 12px 18px 18px; display: flex; flex-direction: column; align-items: flex-start; gap: 6px; }
  .foot select { max-width: 100%; }
  .theme { margin-bottom: 4px; }
  .page { min-width: 0; padding: 22px 28px 0; }
  main { max-width: 1240px; margin: 0 auto; padding-bottom: 40px; outline: none; }
  footer { max-width: 1240px; margin: 0 auto; padding: 0 0 30px; }
  .demo { display: flex; gap: 10px; align-items: baseline; max-width: 1240px; margin: 0 auto 18px; padding: 8px 12px; border: 1px solid var(--border);
    border-left: 3px solid var(--mark); border-radius: 0 6px 6px 0; background: var(--panel); }
  .demo strong { flex: none; }
  .err { margin: 14px 0 0; overflow-wrap: anywhere; }
  .skip { position: absolute; left: -999px; z-index: 40; background: var(--panel); padding: 8px 12px; }
  .skip:focus { left: 8px; top: 8px; }
  @media (max-width: 900px) {
    .shell { display: block; }
    header { height: auto; max-height: 100vh; border-right: 0; border-bottom: 1px solid var(--border); }
    .bar { padding: 8px 16px; }
    .here { display: block; flex: 1; min-width: 0; color: var(--muted); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .menu { display: inline-flex; align-items: center; gap: 6px; padding: 8px 12px; }
    .side { display: none; }
    .side.open { display: flex; }
    nav { display: grid; grid-template-columns: 1fr 1fr; }
    .group:first-child { grid-column: 1 / -1; }
    nav a { padding: 10px 8px; }
    .foot { flex-direction: row; flex-wrap: wrap; align-items: center; gap: 8px 14px; border-top: 1px solid var(--border); }
    .theme { margin: 0; }
    .page { padding: 16px 16px 0; }
    .demo { display: block; }
  }
</style>
