<script lang="ts">
  import Icon from './Icon.svelte';
  // Sync (ADR-030 addendum): while the drive with the raw data is plugged in, offer to run `wgs refresh` (newer
  // knowledge, re-run, publish) and show its progress. Only the Mac app's launcher answers /api/sync.
  let st = $state<any>(null);
  let hidden = $state(false);
  let error = $state('');
  async function poll() {
    try {
      const r = await fetch('./api/sync', { cache: 'no-store' });
      if (r.status === 404) return; // a web host, not the launcher: nothing to ask again
      st = r.ok ? await r.json() : null;
    } catch { st = null; }
    setTimeout(poll, st?.running ? 3000 : 15000);
  }
  poll();
  const newer = $derived((st?.check?.sources ?? []).filter((s: any) => s.state === 'newer' && s.matters).map((s: any) => s.title.split(' (')[0]));
  const show = $derived(st?.available && !hidden && (st.running || st.exit != null || st.drive));
  async function start() {
    error = '';
    const r = await fetch('./api/sync', { method: 'POST', headers: { 'X-Genome-Hub': 'sync' } });
    if (!r.ok) error = (await r.text()).trim();
    st = { ...st, running: r.ok, exit: null, lines: [] };
    setTimeout(poll, 1000);
  }
  const time = (s?: string) => (s ? new Date(s).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' }) : '');
</script>

{#if show}
  <div class="sync" role="status">
    {#if st.running}
      <span class="spin" aria-hidden="true">⟳</span>
      <div class="body">
        <strong>Syncing your genome with the latest knowledge</strong> <span class="muted small">started {time(st.started)}; about 20 minutes, and the drive must stay plugged in.</span>
        {#if st.lines?.length}<div class="mono small line">{st.lines.at(-1)}</div>{/if}
        {#if st.lines?.length > 1}<details class="small"><summary>Progress</summary><pre>{st.lines.join('\n')}</pre></details>{/if}
      </div>
    {:else if st.exit === 0}
      <Icon name="ok" />
      <div class="body"><strong>Sync finished</strong> <span class="muted small">at {time(st.finished)}.</span> {st.lines?.at(-1) ?? ''}</div>
      <button class="primary" onclick={() => { location.hash = '#/changes'; location.reload(); }}>See what changed</button>
    {:else if st.exit != null}
      <Icon name="warn" />
      <div class="body"><strong>Sync stopped with an error.</strong> <span class="muted small">Nothing was published. The full log is in Genome Hub's logs folder (refresh.log).</span>
        {#if st.lines?.length}<pre class="small">{st.lines.slice(-6).join('\n')}</pre>{/if}</div>
      {#if st.drive}<button onclick={start}>Try again</button>{/if}
    {:else}
      <Icon name="drive" />
      <div class="body">
        <strong>Drive connected.</strong>
        {#if newer.length}<span class="small">Newer knowledge since your results: {newer.join(', ')}.</span>
        {:else}<span class="small muted">You can sync your results with the latest knowledge.</span>{/if}
        {#if error}<div class="small warn">{error}</div>{/if}
      </div>
      <button class="primary" onclick={start} title="Runs `wgs refresh`: downloads newer knowledge, re-runs what it feeds and publishes a new release">Sync now</button>
      <button class="icon" title="Hide until next time" onclick={() => (hidden = true)}>✕</button>
    {/if}
  </div>
{/if}

<style>
  .sync { display: flex; align-items: flex-start; gap: 12px; margin: 0 0 16px; padding: 10px 14px; border-radius: 8px;
    background: color-mix(in srgb, var(--accent) 10%, var(--panel)); border: 1px solid color-mix(in srgb, var(--accent) 35%, transparent); }
  .body { flex: 1; min-width: 0; display: flex; flex-wrap: wrap; gap: 4px 8px; align-items: baseline; }
  .line { width: 100%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; color: var(--muted); }
  details { width: 100%; }
  pre { width: 100%; max-height: 220px; overflow: auto; white-space: pre-wrap; margin: 6px 0 0; }
  .warn { color: var(--warn); width: 100%; }
  .spin { display: inline-block; animation: spin 1.2s linear infinite; }
  @keyframes spin { to { transform: rotate(360deg); } }
  button.primary { background: var(--accent); color: var(--on-accent); border: 0; border-radius: 8px; padding: 6px 12px; font-weight: 600; cursor: pointer; white-space: nowrap; }
</style>
