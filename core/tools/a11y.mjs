#!/usr/bin/env node
/**
 * Barrierefreiheit prüfen (Core 1.3.8) - `npm run a11y -- <adresse>`.
 *
 * Ruft die wichtigsten Seiten gegen einen laufenden Server auf (Playwright, Chromium) und prüft sie
 * mit axe-core, je in hell und dunkel und bei 390 und 1280 px. Beides sind nur Werkzeuge für
 * Entwicklung und CI (`devDependencies`, fest gepinnt), nichts davon kommt ins Produkt.
 *
 * Welche Seiten: `core/tools/a11y-pages.json` für den Core, dazu `a11y_pages` in der `module.json`
 * jedes eingeschalteten Moduls. Ein Eintrag ist ein Pfad (`/crm/organisationen`) oder
 * `{ "path": …, "name": …, "click": "<css>" }` - `click` öffnet vorher etwas (einen Dialog).
 * `{tabelle}` im Pfad wird die Kennung der ersten Zeile dieser Tabelle (`/crm/organisation/{crm_organizations}`).
 *
 * Anmeldung: `--user`/`--password` oder `A11Y_USER`/`A11Y_PASSWORD` (ein Konto mit Adminrecht sieht
 * alle Seiten). Endet mit Fehlercode 1, wenn es schwere Funde gibt (critical, serious).
 *
 * **Portal** (Kunden-Portal 0.6): ist das Konto ein Portal-Zugang, gelten nur `a11y_portal_pages` seines
 * Moduls; `{portal_ticket}` im Pfad wird das erste Anliegen aus `/api/portal/tickets`
 * (`npm run a11y -- http://localhost:5173 --user kunde-demo --password …`).
 *
 * Optionen: `--nur <modul|core>`, `--themen hell,dunkel`, `--breiten 390,1280`, `--json`,
 * `--alle` (auch moderate und minor in der Liste).
 */
import { existsSync, readFileSync, readdirSync } from 'node:fs';
import { createRequire } from 'node:module';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..', '..');

export const IMPACTS = ['critical', 'serious', 'moderate', 'minor'];
/** @type {Record<string, 'light' | 'dark'>} */
const THEMES = { hell: 'light', dunkel: 'dark' };

/**
 * @typedef {{ module: string, path: string, name: string, click: string }} Page
 * @typedef {{ target?: string | string[], summary?: string }} AxeNode
 * @typedef {{ id: string, impact?: string | null, help: string, helpUrl: string, nodes?: AxeNode[] }} Violation
 * @typedef {{ page: Page, theme: string, width: number, violations?: Violation[] }} Run
 * @typedef {{ id: string, impact: string, help: string, helpUrl: string, nodes: number, where: { page: string, at: string[] }[], targets: string[] }} Rule
 * @typedef {{ rules: Rule[], byImpact: Record<string, number>, severe: number }} Summary
 */

/** @param {string[]} argv */
export function parseArgs(argv) {
  const out = { base: '', user: process.env.A11Y_USER ?? '', password: process.env.A11Y_PASSWORD ?? '',
    only: '', themes: ['hell', 'dunkel'], widths: [390, 1280], json: false, all: false };
  for (let i = 0; i < argv.length; i++) {
    const arg = argv[i];
    const value = () => {
      if (i + 1 >= argv.length) throw new Error(`${arg} braucht einen Wert`);
      return argv[++i];
    };
    if (arg === '--user') out.user = value();
    else if (arg === '--password') out.password = value();
    else if (arg === '--nur') out.only = value();
    else if (arg === '--themen') out.themes = value().split(',').map((t) => t.trim()).filter(Boolean);
    else if (arg === '--breiten') out.widths = value().split(',').map((w) => parseInt(w, 10)).filter((w) => w > 0);
    else if (arg === '--json') out.json = true;
    else if (arg === '--alle') out.all = true;
    else if (arg.startsWith('--')) throw new Error(`Unbekannte Option ${arg}`);
    else out.base = arg.replace(/\/+$/, '');
  }
  if (!/^https?:\/\/[^/]+$/.test(out.base)) throw new Error('Aufruf: npm run a11y -- http://localhost:5173 [--user … --password …]');
  for (const t of out.themes) if (!THEMES[t]) throw new Error(`Unbekanntes Thema ${t} (hell, dunkel)`);
  return out;
}

/** Einträge vereinheitlichen: `{module, path, name, click}`. */
export function normalizePages(/** @type {string} */ module, /** @type {(string | Partial<Page>)[] | undefined} */ entries) {
  return (entries ?? []).map((entry) => {
    const page = typeof entry === 'string' ? { path: entry } : { ...entry };
    if (typeof page.path !== 'string' || !page.path.startsWith('/')) throw new Error(`${module}: Seite ohne Pfad (${JSON.stringify(entry)})`);
    return { module, path: page.path, name: page.name ?? page.path, click: page.click ?? '' };
  });
}

/** Die Tabellen in `{…}` eines Pfads. */
export function placeholders(/** @type {string} */ path) {
  return [...path.matchAll(/\{([a-z0-9_]+)\}/g)].map((m) => m[1]);
}

/** `{tabelle}` durch Kennungen ersetzen - `null`, wenn eine fehlt (dann wird die Seite übersprungen). */
export function fillPath(/** @type {string} */ path, /** @type {Record<string, unknown>} */ ids) {
  let missing = false;
  const filled = path.replace(/\{([a-z0-9_]+)\}/g, (_, /** @type {string} */ table) => {
    if (ids[table] == null) missing = true;
    return encodeURIComponent(String(ids[table] ?? ''));
  });
  return missing ? null : filled;
}

/**
 * Funde zusammenfassen: je Regel die Schwere, wie oft, auf welchen Seiten (mit Thema und Breite).
 * `runs`: `[{page, theme, width, violations: [{id, impact, help, helpUrl, nodes: [{target}]}]}]`.
 *
 * @param {Run[]} runs
 * @returns {Summary}
 */
export function summarize(runs) {
  /** @type {Map<string, { id: string, impact: string, help: string, helpUrl: string, nodes: number, where: Map<string, Set<string>>, targets: Set<string> }>} */
  const rules = new Map();
  for (const run of runs) {
    for (const v of run.violations ?? []) {
      const rule = rules.get(v.id) ?? { id: v.id, impact: v.impact ?? 'minor', help: v.help, helpUrl: v.helpUrl, nodes: 0, where: new Map(), targets: new Set() };
      rule.nodes += v.nodes?.length ?? 0;
      const key = run.page.name;
      const at = rule.where.get(key) ?? new Set();
      at.add(`${run.theme} ${run.width}`);
      rule.where.set(key, at);
      for (const node of (v.nodes ?? []).slice(0, 3)) rule.targets.add(/** @type {string[]} */ ([]).concat(node.target ?? []).join(' '));
      rules.set(v.id, rule);
    }
  }
  const list = [...rules.values()].map((r) => ({ ...r, where: [...r.where].map(([page, set]) => ({ page, at: [...set].sort() })), targets: [...r.targets].slice(0, 5) }));
  list.sort((a, b) => IMPACTS.indexOf(a.impact) - IMPACTS.indexOf(b.impact) || b.nodes - a.nodes);
  const byImpact = Object.fromEntries(IMPACTS.map((i) => [i, list.filter((r) => r.impact === i).reduce((n, r) => n + r.nodes, 0)]));
  return { rules: list, byImpact, severe: byImpact.critical + byImpact.serious };
}

/**
 * @param {Summary} summary
 * @param {{ all?: boolean, pages?: number, runs?: number }} [options]
 */
export function format(summary, { all = false, pages = 0, runs = 0 } = {}) {
  const lines = [`${pages} Seiten, ${runs} Prüfungen - ` + IMPACTS.map((i) => `${i} ${summary.byImpact[i]}`).join(', '), ''];
  const shown = summary.rules.filter((r) => all || r.impact === 'critical' || r.impact === 'serious');
  if (!shown.length) lines.push(all ? 'Keine Funde.' : 'Keine schweren Funde (critical, serious).');
  for (const r of shown) {
    lines.push(`[${r.impact}] ${r.id} - ${r.help} (${r.nodes} Stellen)`);
    for (const w of r.where.slice(0, 6)) lines.push(`    ${w.page}  (${w.at.join(', ')})`);
    if (r.where.length > 6) lines.push(`    … und ${r.where.length - 6} weitere Seiten`);
    for (const t of r.targets) lines.push(`    → ${t}`);
  }
  if (!all) {
    const rest = summary.rules.filter((r) => r.impact !== 'critical' && r.impact !== 'serious');
    if (rest.length) lines.push('', `Dazu ${rest.length} leichtere Regeln (--alle zeigt sie): ${rest.map((r) => r.id).join(', ')}`);
  }
  return lines.join('\n');
}

// --- Laufen gegen einen Server ------------------------------------------------------------------

export function collectPages(/** @type {string} */ portal = '') {
  if (portal) {
    const file = join(ROOT, 'modules', portal, 'module.json');
    return existsSync(file) ? normalizePages(portal, JSON.parse(readFileSync(file, 'utf8')).a11y_portal_pages) : [];
  }
  const pages = normalizePages('core', JSON.parse(readFileSync(join(ROOT, 'core/tools/a11y-pages.json'), 'utf8')).pages);
  // Ohne `modules/` (die Kopie des Core) prüft es nur die Seiten des Core.
  const modules = join(ROOT, 'modules');
  for (const name of existsSync(modules) ? readdirSync(modules).sort() : []) {
    const file = join(ROOT, 'modules', name, 'module.json');
    if (!existsSync(file)) continue;
    const manifest = JSON.parse(readFileSync(file, 'utf8'));
    pages.push(...normalizePages(name, manifest.a11y_pages));
  }
  return pages;
}

/**
 * @param {import('playwright-core').APIRequestContext} request
 * @param {ReturnType<typeof parseArgs>} args
 */
async function login(request, args) {
  if (!args.user || !args.password) throw new Error('Anmeldung fehlt: --user und --password oder A11Y_USER/A11Y_PASSWORD.');
  await request.get(`${args.base}/api/auth/config`);
  const state = await request.storageState();
  const csrf = state.cookies.find((c) => c.name === 'csrftoken')?.value ?? '';
  const response = await request.post(`${args.base}/api/auth/login`, {
    data: { username: args.user, password: args.password },
    headers: { 'X-CSRFToken': csrf, Referer: `${args.base}/login` }
  });
  if (!response.ok()) throw new Error(`Anmeldung gescheitert (${response.status()})`);
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  const require = createRequire(import.meta.url);
  const { chromium } = require('playwright-core');
  const axeSource = readFileSync(require.resolve('axe-core/axe.min.js'), 'utf8');

  const browser = await chromium.launch();
  /** @type {Run[]} */
  const runs = [];
  try {
    const first = await browser.newContext({ baseURL: args.base });
    await login(first.request, args);
    const storage = await first.storageState();
    const me = await (await first.request.get(`${args.base}/api/auth/me`)).json().catch(() => ({}));
    const portal = me?.portal?.module ?? '';
    /** @type {Record<string, unknown>} */
    const ids = {};
    /** @type {Page[]} */
    let pages;
    if (portal) {
      // Ein Portal-Zugang erreicht weder /api/modules noch /api/db - seine Seiten stehen im Modul.
      pages = collectPages(portal);
      const tickets = await first.request.get(`${args.base}/api/portal/tickets`);
      const found = tickets.ok() ? (await tickets.json()).tickets ?? [] : [];
      ids.portal_ticket = found[0]?.id ?? null;
    } else {
      const enabled = new Set(((await (await first.request.get(`${args.base}/api/modules/enabled`)).json()).enabled ?? []));
      pages = collectPages().filter((p) => (p.module === 'core' || enabled.has(p.module)) && (!args.only || p.module === args.only));
      for (const table of new Set(pages.flatMap((p) => placeholders(p.path)))) {
        const response = await first.request.get(`${args.base}/api/db/${table}?limit=1`);
        const rows = response.ok() ? await response.json() : [];
        ids[table] = Array.isArray(rows) && rows[0] ? rows[0].id : null;
      }
    }
    await first.close();

    let checked = 0;
    for (const theme of args.themes) {
      const context = await browser.newContext({ baseURL: args.base, storageState: storage, colorScheme: THEMES[theme], locale: 'de-DE' });
      // Hell und dunkel ausdrücklich: ein gespeichertes „system“ folgt `colorScheme`.
      await context.addInitScript((value) => localStorage.setItem('theme', value), THEMES[theme]);
      const page = await context.newPage();
      for (const entry of pages) {
        const path = fillPath(entry.path, ids);
        if (!path) {
          console.error(`übersprungen (keine Zeile): ${entry.name}`);
          continue;
        }
        checked++;
        for (const width of args.widths) {
          await page.setViewportSize({ width, height: width < 600 ? 844 : 900 });
          try {
            await page.goto(path, { waitUntil: 'networkidle', timeout: 30_000 });
            if (entry.click) {
              await page.click(entry.click, { timeout: 5000 });
              await page.waitForTimeout(400);
            }
            // Die Maus weg: nach einem `click` stünde sie sonst über einem Knopf der nächsten Seite, und axe
            // prüfte dessen Hover-Farbe statt der Seite.
            await page.mouse.move(0, 0);
            await page.waitForTimeout(300);
            if (!(await page.evaluate(() => 'axe' in window))) await page.addScriptTag({ content: axeSource });
            const result = await page.evaluate(async () =>
              // @ts-expect-error - axe kommt aus dem Skript oben
              (await window.axe.run(document, { resultTypes: ['violations'] })).violations.map((v) => ({
                id: v.id, impact: v.impact, help: v.help, helpUrl: v.helpUrl,
                nodes: v.nodes.map((/** @type {{ target: string[], failureSummary?: string }} */ n) => ({ target: n.target, summary: n.failureSummary }))
              }))
            );
            runs.push({ page: entry, theme, width, violations: result });
          } catch (error) {
            console.error(`${entry.name} (${theme} ${width}): ${String(error instanceof Error ? error.message : error).split('\n')[0]}`);
          }
        }
      }
      await context.close();
    }
    const summary = summarize(runs);
    if (args.json) console.log(JSON.stringify({ summary, runs }, null, 2));
    else console.log(format(summary, { all: args.all, pages: checked / args.themes.length, runs: runs.length }));
    if (summary.severe) process.exitCode = 1;
  } finally {
    await browser.close();
  }
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  main().catch((error) => {
    console.error(error.message);
    process.exit(2);
  });
}
