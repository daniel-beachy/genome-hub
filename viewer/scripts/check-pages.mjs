// Opens every page of a release in a real browser and fails on anything blank: "not computed" wording, a dash standing
// alone where a value should be, NaN or undefined, an error, or sideways scrolling. Needs Playwright.
//
//   node viewer/scripts/check-pages.mjs DATA [--full] [--shots DIR] [--widths 1440,375] [--themes dark,light]
//
// DATA is a releases folder (the unpacked demo, or one from scripts/made_up_release.py). With --full, every part of
// every page must be there and nothing may be listed as missing, and the pages in HIDDEN below must name no gene with a hidden
// finding until it is revealed, and every one of them after.
import { createRequire } from 'node:module';
import { existsSync, mkdirSync, readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { resolve } from 'node:path';
import { createServer } from 'vite';

const args = process.argv.slice(2);
const flag = (n, d = '') => (args.includes(n) ? args[args.indexOf(n) + 1] : d);
const full = args.includes('--full');
const shots = flag('--shots');
const widths = flag('--widths', '1440,375').split(',').map(Number);
const themes = flag('--themes', 'dark').split(',');
process.env.WGS_RELEASES = resolve(args[0]);

const { chromium } = createRequire(import.meta.url)('playwright');
const root = fileURLToPath(new URL('..', import.meta.url));
const src = (f) => readFileSync(`${root}/src/lib/${f}`, 'utf8');
const pages = [...src('sections.ts').matchAll(/\{ id: '(\w+)', title: '([^']+)'/g)].map((x) => x[1]).filter((p) => p !== 'findings' || existsSync(resolve(args[0], 'findings.json')));
const parts = [...src('parts.ts').matchAll(/\{ id: '\w+', page: '(\w+)', title: '([^']+)'/g)].map((x) => [x[1], x[2]]);
// Parts whose heading on the page is worded differently.
const HEADING = { 'How the genome compares': 'How your genome compares', 'Coverage': 'Coverage: how many',
  'Read counts at variants': 'Allele balance', 'Findings re-counted from the reads': 'Re-counted from the raw reads',
  'A second opinion': 'A second opinion on your genome', 'Polygenic scores for traits': 'Polygenic scores',
  'Polygenic scores for brain and mind': 'Polygenic scores' };

const BLANK = /not computed|no results in this release|not checked in this release|not typed in this release|no .{3,60} in this release/i;
const BROKEN = /\bNaN\b|\bundefined\b|\[object /;
if (shots) mkdirSync(shots, { recursive: true });
const server = await createServer({ root, configFile: `${root}/vite.config.ts`, server: { port: 0, host: '127.0.0.1' }, logLevel: 'error' });
await server.listen();
const base = `http://127.0.0.1:${server.httpServer.address().port}/`;
const browser = await chromium.launch();
const problems = [];
const jobs = [];
for (const width of widths) for (const theme of themes) for (const id of [...pages, 'missing']) jobs.push({ width, theme, id });

async function open({ width, theme, id }) {
  const ctx = await browser.newContext({ viewport: { width, height: width < 500 ? 812 : 900 } });
  await ctx.addInitScript((t) => localStorage.setItem('theme', t), theme);
  const page = await ctx.newPage();
  const bad = (what) => problems.push(`${id} @${width} ${theme}: ${what}`);
  page.on('pageerror', (e) => bad(`error: ${e.message}`));
  await page.goto(`${base}#/${id}`);
  await page.waitForFunction(() => {
    const t = document.querySelector('main')?.innerText ?? '';
    return t.length > 60 && !/Loading|Counting…/.test(t);
  }, null, { timeout: 45000 }).catch(() => bad('still loading after 45 s'));
  await page.waitForTimeout(500);
  const got = await page.evaluate(() => {
    const dashes = [];
    const walk = document.createTreeWalker(document.querySelector('main'), NodeFilter.SHOW_TEXT);
    for (let n = walk.nextNode(); n; n = walk.nextNode()) {
      if (!/^[\s—–-]+$/.test(n.data) || !n.data.trim()) continue;
      if (n.parentElement.textContent.trim() === n.data.trim()) dashes.push(n.parentElement.parentElement.textContent.trim().slice(0, 80));
    }
    const nav = [...document.querySelectorAll('nav a')].map((a) => a.textContent.trim());
    return { text: document.querySelector('main').innerText, dashes, nav, wide: document.documentElement.scrollWidth - document.documentElement.clientWidth };
  });
  // the primer explains these words, so it may use them
  const blank = id === 'learn' ? null : BLANK.exec(got.text) ?? BROKEN.exec(got.text);
  if (blank) bad(`says "${got.text.slice(Math.max(0, blank.index - 30), blank.index + 60).replace(/\s+/g, ' ')}"`);
  for (const d of got.dashes.slice(0, 3)) bad(`a dash alone in "${d}"`);
  if (got.wide > 0) bad(`scrolls sideways by ${got.wide} px`);
  if (full) {
    const gone = got.nav.find((t) => t.startsWith('Not in this'));
    if (gone) bad(`menu says "${gone}"`);
    for (const [p, title] of parts) if (p === id && !got.text.includes(HEADING[title] ?? title)) bad(`part missing: ${title}`);
  }
  if (shots) await page.screenshot({ path: `${shots}/${id}-${width}-${theme}.png`, fullPage: true });
  await ctx.close();
}
// Every made-up gene with a hidden finding, and the page that has it. Only the list of all the genes checked, and what
// it says when you pick one, may name them, and then it must say the same of each.
const HIDDEN = { health: ['FAKEACT', 'FAKECNV', 'FAKEPHASE', 'FAKEPRED', 'FAKEREP'], carrier: ['FAKECAR', 'FAKEPHASE'],
  highlights: ['FAKEACT', 'FAKECNV', 'FAKEREP', 'FAKECAR'], brain: ['FAKEPRED'], changes: ['FAKEACT', 'FAKEGONE', 'FAKEREP'],
  qc: ['FAKEACT', 'FAKELEAD'] };
async function hiding(id) {
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  const bad = (what) => problems.push(`${id}, hidden findings: ${what}`);
  await page.goto(`${base}#/${id}`);
  await page.waitForFunction(() => { const t = document.querySelector('main')?.innerText ?? ''; return t.length > 200 && !/Loading/.test(t); });
  await page.waitForTimeout(800);
  // everything in the page, tooltips and labels too, with every fold open
  const all = () => page.evaluate(async () => {
    const main = document.querySelector('main');
    for (const d of main.querySelectorAll('details')) d.open = true;
    for (const b of main.querySelectorAll('button')) if (/^\s*show all/i.test(b.textContent)) b.click();
    await new Promise((r) => setTimeout(r, 100));
    const copy = main.cloneNode(true);
    for (const e of copy.querySelectorAll('[data-gene-list]')) e.remove();
    return copy.innerHTML;
  });
  const before = await all();
  for (const g of HIDDEN[id]) if (before.includes(g)) bad(`names ${g} before it is revealed`);
  if (id === 'health') {
    const said = new Map();
    for (const b of await page.locator('[data-gene-list] button.gene').all()) {
      const gene = (await b.textContent()).trim();
      await b.click();
      const text = (await page.locator('.pick').innerText()).replaceAll(gene, 'GENE');
      said.set(gene, `${await b.getAttribute('class')} | ${text}`);
      await b.click();
    }
    if (new Set(said.values()).size !== 1) bad(`the gene list tells genes apart: ${JSON.stringify([...said])}`);
  }
  await page.getByRole('button', { name: 'Reveal all' }).first().click({ timeout: 5000 });
  await page.waitForTimeout(300);
  const after = await all();
  for (const g of HIDDEN[id]) if (!after.includes(g)) bad(`${g} is still missing after "Reveal all"`);
  if (id === 'health' && !(await page.locator('[data-gene-list] button.gene.flag').count())) bad('no gene is marked reportable after "Reveal all"');
  await page.getByRole('button', { name: 'Hide again' }).first().click();
  await page.waitForTimeout(300);
  const again = await all();
  for (const g of HIDDEN[id]) if (again.includes(g)) bad(`still names ${g} after "Hide again"`);
  await page.close();
}
if (full) await Promise.all(Object.keys(HIDDEN).map((id) => hiding(id).catch((e) => problems.push(`${id}, hidden findings: ${e.message.split('\n')[0]}`))));
await Promise.all([1, 2, 3, 4].map(async () => { while (jobs.length) await open(jobs.shift()); }));
await browser.close();
await server.close();
const n = widths.length * themes.length * (pages.length + 1);
console.log(problems.length ? `${problems.length} problem(s) in ${n} page views:\n- ${problems.sort().join('\n- ')}` : `All ${n} page views fine.`);
process.exit(problems.length ? 1 : 0);
