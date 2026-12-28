<script lang="ts">
  // The genetics primer, rendered inside the dashboard (works offline). Mermaid diagrams load on demand.
  import { marked } from 'marked';
  import { PRIMER, SECTIONS, slug } from '../lib/learn';
  import { route, go } from '../lib/router.svelte';

  let { theme = 'dark' }: { theme?: string } = $props();
  let el: HTMLElement;
  let here = $state('');
  // the contents are a column beside the text, or a fold above it where there is no room
  let wide = $state(matchMedia('(min-width: 1101px)').matches);

  const renderer = new marked.Renderer();
  renderer.heading = ({ tokens, depth }) => {
    const text = marked.Parser.parseInline(tokens);
    return `<h${depth} id="learn-${slug(text)}">${text}</h${depth}>`;
  };
  renderer.code = ({ text, lang }) =>
    lang === 'mermaid' ? `<pre class="mermaid">${text.replace(/</g, '&lt;')}</pre>` : `<pre><code>${text.replace(/&/g, '&amp;').replace(/</g, '&lt;')}</code></pre>`;
  // In-document links like (#8-reading-the-qc-report) become dashboard routes.
  renderer.link = ({ href, tokens }) => {
    const text = marked.Parser.parseInline(tokens);
    if (href.startsWith('#')) return `<a href="#/learn/${href.slice(1)}">${text}</a>`;
    if (/^https?:/.test(href)) return `<a href="${href}" target="_blank" rel="noreferrer">${text}</a>`;
    return text;
  };
  // Each table scrolls inside its own box, so a wide one keeps readable columns on a phone.
  renderer.table = function (t) { return `<div class="tw">${marked.Renderer.prototype.table.call(this, t)}</div>`; };
  const html = marked.parse(PRIMER, { renderer, async: false }) as string;

  $effect(() => {
    const target = route.rest[0];
    if (target) requestAnimationFrame(() => document.getElementById(`learn-${target}`)?.scrollIntoView({ behavior: 'smooth', block: 'start' }));
  });

  // which part is being read: the last heading above the upper part of the window
  $effect(() => {
    const heads = [...el.querySelectorAll<HTMLElement>('h2[id], h3[id]')];
    let waiting = 0;
    const look = () => { waiting = 0; here = heads.filter((h) => h.getBoundingClientRect().top < 140).at(-1)?.id.slice(6) ?? ''; };
    const onscroll = () => { waiting ||= requestAnimationFrame(look); };
    const mq = matchMedia('(min-width: 1101px)');
    const onwidth = () => (wide = mq.matches);
    addEventListener('scroll', onscroll, { passive: true });
    mq.addEventListener('change', onwidth);
    return () => { removeEventListener('scroll', onscroll); mq.removeEventListener('change', onwidth); cancelAnimationFrame(waiting); };
  });

  $effect(() => {
    const t = theme;
    const blocks = el?.querySelectorAll<HTMLElement>('pre.mermaid');
    if (!blocks?.length) return;
    import('mermaid').then(({ default: mermaid }) => {
      const css = getComputedStyle(document.documentElement);
      const c = (name: string) => css.getPropertyValue(name).trim();
      mermaid.initialize({ startOnLoad: false, theme: 'base', securityLevel: 'strict', fontFamily: 'Archivo Variable, sans-serif', themeVariables: {
        darkMode: t === 'dark', background: c('--bg'), primaryColor: c('--stain-0'), primaryTextColor: c('--text'), primaryBorderColor: c('--stain-3'),
        secondaryColor: c('--panel-2'), tertiaryColor: c('--panel-2'), lineColor: c('--faint'), textColor: c('--text'), edgeLabelBackground: c('--bg'), fontSize: '15px' } });
      blocks.forEach((b) => { b.removeAttribute('data-processed'); if (b.dataset.src) b.innerHTML = b.dataset.src; else b.dataset.src = b.innerHTML; });
      // never shrunk below two thirds: a wide one scrolls in its own box instead of turning unreadable
      mermaid.run({ nodes: Array.from(blocks) }).then(() => el.querySelectorAll<SVGElement>('pre.mermaid svg').forEach((g) => { g.style.minWidth = `${parseFloat(g.style.maxWidth) * 0.67 || 0}px`; }));
    });
  });
</script>

<div class="layout">
  <details class="toc" open={wide}>
    <summary class="small">On this page</summary>
    <nav aria-label="Parts of the primer">
      {#each SECTIONS as s}
        <a class:sub={s.level === 3} class:here={here === s.slug} aria-current={here === s.slug ? 'location' : undefined} href={`#/learn/${s.slug}`} onclick={(e) => { e.preventDefault(); if (!wide) (e.currentTarget.closest('details') as HTMLDetailsElement).open = false; go('learn', s.slug); }}>{s.title}</a>
      {/each}
    </nav>
  </details>
  <article class="prose" bind:this={el}>{@html html}</article>
</div>

<style>
  .layout { display: grid; grid-template-columns: minmax(0, 78ch) 250px; gap: 48px; }
  .toc { order: 2; position: sticky; top: 22px; align-self: start; max-height: calc(100vh - 44px); overflow: auto; border-left: 1px solid var(--border); font-size: 0.87rem; }
  .toc summary { color: var(--muted); font-weight: 600; padding: 2px 12px 6px; cursor: pointer; }
  .toc nav { display: flex; flex-direction: column; }
  .toc a { color: var(--muted); padding: 4px 12px; margin-left: -1px; border-left: 2px solid transparent; line-height: 1.35; }
  .toc a:hover { color: var(--text); text-decoration: none; }
  .toc a.here { color: var(--text); border-left-color: var(--mark); }
  .toc a.sub { padding-left: 24px; font-size: 0.82rem; }
  .prose { font-size: 1.02rem; line-height: 1.62; }
  .prose :global(h2) { margin-top: 2.2em; padding-top: 0.9em; border-top: 1px solid var(--border); font-size: 1.5rem; scroll-margin-top: 8px; }
  .prose :global(h3) { margin-top: 1.8em; font-size: 1.15rem; scroll-margin-top: 16px; }
  .prose :global(hr) { display: none; }
  .prose :global(p:has(> img)) { overflow-x: auto; }
  .prose :global(img) { max-width: 100%; height: auto; border-radius: 8px; }
  .prose :global(.tw) { margin: 14px 0; overflow-x: auto; }
  .prose :global(table) { font-size: 0.9rem; display: table; max-width: none; }
  .prose :global(pre) { background: var(--code); padding: 12px 14px; border-radius: 6px; overflow-x: auto; font-size: 0.82rem; line-height: 1.4; }
  .prose :global(pre code) { background: none; padding: 0; }
  .prose :global(pre.mermaid) { background: transparent; text-align: center; padding: 6px 0; }
  .prose :global(blockquote) { margin: 14px 0; padding: 8px 14px; border-left: 3px solid var(--accent); background: color-mix(in srgb, var(--accent) 6%, transparent); border-radius: 0 6px 6px 0; }
  .prose :global(blockquote p:last-child) { margin-bottom: 0; }
  .prose :global(li) { margin: 4px 0; }
  .prose :global(li::marker) { color: var(--faint); }
  @media (max-width: 700px) {
    .prose :global(img) { max-width: none; width: 660px; }
    .prose :global(table:has(th:nth-child(4))) { min-width: 680px; }
    .prose :global(td code) { overflow-wrap: anywhere; }
  }
  @media (max-width: 1100px) {
    .layout { grid-template-columns: minmax(0, 1fr); gap: 18px; }
    .toc { order: 0; position: static; max-height: none; border: 1px solid var(--border); border-radius: 6px; padding: 8px 4px; }
    .toc summary { padding: 4px 12px; }
    .toc a { padding-block: 7px; }
    .prose { max-width: 78ch; }
  }
  @media (max-width: 900px) { .prose :global(h2) { scroll-margin-top: 58px; } .prose :global(h3) { scroll-margin-top: 66px; } }
</style>
