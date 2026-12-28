// Writes down everything the pages say with every finding revealed, every panel opened and every row clicked, so two
// versions of the viewer can be compared after a redesign: nothing said before should be missing after. Needs Playwright.
//
//   node viewer/scripts/page-text.mjs DATA OUT.json [--viewer DIR] [--pages health,carrier]
//   node viewer/scripts/page-text.mjs --diff BEFORE.json AFTER.json
//
// --viewer is another checkout's viewer folder (a `git worktree` of main, with node_modules linked), for the "before".
import { createRequire } from 'node:module';
import { readFileSync, writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { resolve } from 'node:path';
import { createServer } from 'vite';

const args = process.argv.slice(2);
const flag = (n, d = '') => (args.includes(n) ? args[args.indexOf(n) + 1] : d);
if (args[0] === '--diff') {
  const [a, b] = [args[1], args[2]].map((f) => JSON.parse(readFileSync(f, 'utf8')));
  let gone = 0;
  for (const id of Object.keys(a)) {
    // only words count, not arrows, emoji or capitals; text that moved into a longer run of text is still there
    const words = (t) => ` ${t.toLowerCase().replace(/[^\p{L}\p{N}%]+/gu, ' ').trim()} `;
    const all = b[id].text.map(words).join('|');
    const lost = a[id].text.filter((t) => !all.includes(words(t)));
    gone += lost.length;
    console.log(`\n== ${id}: ${a[id].text.length} pieces before, ${b[id].text.length} after, ${lost.length} gone`);
    for (const t of lost) console.log(`  - ${t}`);
    const g = (x) => JSON.stringify(x[id].grades);
    console.log(g(a) === g(b) ? `  grades the same: ${g(a)}` : `  GRADES before ${g(a)}\n         after  ${g(b)}`);
  }
  process.exit(gone ? 1 : 0);
}
process.env.WGS_RELEASES = resolve(args[0]);
const root = resolve(flag('--viewer', fileURLToPath(new URL('..', import.meta.url))));
const { chromium } = createRequire(import.meta.url)('playwright');
const server = await createServer({ root, configFile: `${root}/vite.config.ts`, server: { port: 0, host: '127.0.0.1', fs: { strict: false } }, logLevel: 'silent' });
await server.listen();
const base = `http://127.0.0.1:${server.httpServer.address().port}/`;
const browser = await chromium.launch();
const out = {};
await Promise.all(flag('--pages', 'highlights,pgx,health,carrier').split(',').map(async (id) => {
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  await ctx.addInitScript(() => {
    localStorage.setItem('reveal-sensitive', '1');
    // links inside a page may change the address, but the page must stay put
    addEventListener('hashchange', (e) => e.stopImmediatePropagation());
  });
  const page = await ctx.newPage();
  await page.goto(`${base}#/${id}`);
  await page.waitForFunction(() => { const t = document.querySelector('main')?.innerText ?? ''; return t.length > 60 && !/Loading/.test(t); }, null, { timeout: 45000 });
  await page.waitForTimeout(800);
  out[id] = await page.evaluate(async () => {
    const main = document.querySelector('main');
    const seen = new Set();
    const tidy = (s) => s.replace(/\s+/g, ' ').trim();
    const read = () => {
      const w = document.createTreeWalker(main, NodeFilter.SHOW_TEXT);
      for (let n = w.nextNode(); n; n = w.nextNode()) if (tidy(n.data).length > 1 && !n.parentElement.closest('style')) seen.add(tidy(n.data));
      for (const e of main.querySelectorAll('[title]')) seen.add(tidy(e.title));
    };
    const wait = () => new Promise((r) => setTimeout(r, 0));
    const grades = {};
    const done = new WeakSet();
    read();
    // first whatever makes lists longer, then every row and button once
    for (const b of [...main.querySelectorAll('button')]) if (/^\s*(show all|browse \d+ more|[▸▾]|standard guidance|mentioned only|guideline exists)/i.test(b.textContent)) { b.click(); done.add(b); await wait(); }
    for (const l of ['Strong', 'Moderate', 'Limited', 'High', 'Medium', 'Low', 'Not callable']) grades[l] = [...main.querySelectorAll('.pill')].filter((p) => p.textContent.trim() === l && !p.closest('button.chip, .ledger')).length;
    read();
    for (let round = 0; round < 3; round++) {
      for (const e of [...main.querySelectorAll('button, tbody tr')]) {
        if (done.has(e) || !e.isConnected || /hide|fewer|theme|ask ai|copied/i.test(e.textContent.slice(0, 30))) continue;
        done.add(e);
        e.click();
        await wait();
        read();
      }
    }
    return { grades, text: [...seen].sort() };
  });
  await ctx.close();
}));
await browser.close();
await server.close();
writeFileSync(args[1], JSON.stringify(out, null, 1));
console.log(Object.entries(out).map(([k, v]) => `${k}: ${v.text.length}`).join(', '));
