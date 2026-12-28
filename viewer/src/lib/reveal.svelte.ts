// "Reveal sensitive findings", shared by every part of a page: one choice shows or hides them everywhere at once. It is
// remembered on this device (the owner asked to see everything), and falls back to hidden whenever browser storage is
// unavailable. A single finding opened on its own stays open until you leave the page.
import type { Manifest } from './data';
import { query, useRelease, type Row } from './db';

const KEY = 'reveal-sensitive';

function stored(): boolean {
  try { return localStorage.getItem(KEY) === '1' || sessionStorage.getItem(KEY) === '1'; } catch { return false; }
}

export const reveal = $state<{ on: boolean; ids: Record<string, true> }>({ on: stored(), ids: {} });
window.addEventListener('hashchange', () => { reveal.ids = {}; });

export function setReveal(on: boolean): void {
  reveal.on = on;
  if (!on) reveal.ids = {};
  try { localStorage.setItem(KEY, on ? '1' : '0'); sessionStorage.setItem(KEY, on ? '1' : '0'); } catch { /* ignore */ }
}

/** Findings are known by table and key, e.g. `claims:variant:…`, so the same one opens wherever the page names it. */
export const revealOne = (id: string) => { reveal.ids[id] = true; };
export const isHidden = (sensitive: unknown, id: string) => !!sensitive && !reveal.on && !reveal.ids[id];

/** The ids of every sensitive finding in the release, for parts of a page that only point at findings. */
export async function sensitiveIds(m: Manifest): Promise<Set<string>> {
  if (!m.tables.claims) return new Set();
  await useRelease(m);
  return new Set((await query('SELECT claim_id FROM claims WHERE sensitive')).rows.map((r) => `claims:${r.claim_id}`));
}

export const variantKey = (r: Row) => `${r.chrom}-${r.pos}-${r.ref}-${r.alt}`;

/** Every variant behind a sensitive finding, with that finding's id: for pages that list the same variants on their own. */
export async function sensitiveVariants(m: Manifest): Promise<Record<string, string>> {
  if (!m.tables.claims) return {};
  await useRelease(m);
  const { rows } = await query('SELECT claim_id, chrom, pos, ref, alt FROM claims WHERE sensitive AND pos IS NOT NULL');
  return Object.fromEntries(rows.map((r) => [variantKey(r), `claims:${r.claim_id}`]));
}
