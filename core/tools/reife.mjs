#!/usr/bin/env node
/**
 * Reife-Prüfung je Modul (Core 1.3.8) - `npm run reife -- <modul>`, `npm run reife -- --alle`.
 *
 * Prüft maschinell, was die Kriterien für 1.0 (`docs/module/weg-zu-1-0.md`) prüfbar machen:
 * `module.json`, „Aktuelle Version“ der Doku, Seite der Version mit „Neu in dieser Version“,
 * Nutzer-Hilfe, Onboarding, Sprachen, Tests (je Endpunkt), Sicherheitsvertrag, „aus heißt aus“ je Erweiterung,
 * Sicherung, Demo, Suche, Leistung und die offenen Punkte im Plan für 1.0.
 *
 * Was die Registry weiß (Router, Tabellen, Sicherung, Demo …), liefert
 * `manage.py reife_daten` - der Core kennt dabei kein Modul, er gibt aus, was sich angemeldet hat.
 * Die Bewertung (`evaluate`) ist eine reine Funktion und hat Tests in `reife.test.ts`.
 *
 * Ampel: grün erfüllt, gelb fehlt etwas, rot fehlt das Wesentliche. „Bereit für 1.0“ heißt: nichts
 * gelb, nichts rot. Gibt sich ein Modul als Release aus (`stage` fehlt oder `release`), ohne bereit
 * zu sein, ist das rot, und die Prüfung endet mit Fehlercode 1.
 *
 * Optionen: `--alle` Übersicht aller Module, `--markdown` Tabelle für die Doku, `--json`,
 * `--ohne-python` ohne `manage.py` (dann fehlen die Zeilen aus der Registry).
 */
import { execFileSync } from 'node:child_process';
import { existsSync, readFileSync, readdirSync, statSync } from 'node:fs';
import { dirname, join, relative, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..', '..');

export const GREEN = 'grün';
export const YELLOW = 'gelb';
export const RED = 'rot';

/**
 * @typedef {{ path: string, text: string, extension: string | null }} TestFile
 * @typedef {{ method: string, path: string, module?: string, public?: boolean }} Endpoint
 * @typedef {{ key: string, label: string, status: string, detail: string }} Row
 * @typedef {{ name: string, version: string, stage: string, rows: Row[], ready: boolean, claimsRelease: boolean,
 *   score: Record<string, number> }} Result
 * @typedef {{ name: string, manifest?: Record<string, any>, packages?: Set<string>, coreVersion?: string,
 *   docs?: { index?: string | null, roadmapIndex?: string | null, versionPage?: string | null, hilfe?: string | null, plan10?: string | null },
 *   moduleTs?: string | null, i18n?: { frontend?: number, server?: number }, tests?: TestFile[],
 *   counts?: { backend: number, frontend: number }, extensions?: string[], hasFrontend?: boolean, hasBackend?: boolean,
 *   registry?: Record<string, any> | null }} Input
 */

// --- Hilfen ohne Dateizugriff ---------------------------------------------------------------------

/** `1.3.1` gegen `>=1.0,<2.0` - nur die Vergleiche, die `module.json` nutzt. */
export function satisfies(/** @type {string} */ version, /** @type {string | undefined} */ range) {
  const parse = (/** @type {string} */ v) => String(v).split('.').map((n) => parseInt(n, 10) || 0);
  const cmp = (/** @type {string} */ a, /** @type {string} */ b) => {
    const x = parse(a);
    const y = parse(b);
    for (let i = 0; i < Math.max(x.length, y.length); i++) {
      const d = (x[i] ?? 0) - (y[i] ?? 0);
      if (d) return Math.sign(d);
    }
    return 0;
  };
  return String(range || '')
    .split(',')
    .map((part) => part.trim())
    .filter(Boolean)
    .every((part) => {
      const m = part.match(/^(>=|<=|==|>|<|=)?\s*([\d.]+)$/);
      if (!m) return false;
      const c = cmp(version, m[2]);
      /** @type {Record<string, boolean>} */
      const ops = { '>=': c >= 0, '<=': c <= 0, '>': c > 0, '<': c < 0, '==': c === 0, '=': c === 0, undefined: c === 0 };
      return ops[String(m[1])];
    });
}

/** `0.8.0` -> [`v0-8-0`, `v0-8`] - die Ordner, in denen die Seite einer Version liegen kann. */
export function versionFolders(/** @type {string} */ version) {
  const parts = String(version).split('.');
  const out = [`v${parts.join('-')}`];
  while (parts.length > 2 && parts[parts.length - 1] === '0') {
    parts.pop();
    out.push(`v${parts.join('-')}`);
  }
  return out;
}

/** `**Aktuelle Version:** v0.8.0 (Beta)` -> `{version: '0.8.0', stage: 'Beta'}`. */
export function currentVersion(/** @type {string | null | undefined} */ markdown) {
  const m = String(markdown || '').match(/\*\*Aktuelle Version:\*\*\s*v([\d.]+)\s*\((\w+)\)/);
  return m ? { version: m[1], stage: m[2] } : null;
}

/** Zeilen einer Tabelle, deren Status offen (○) oder halb (◐) ist. */
export function openPoints(/** @type {string | null | undefined} */ markdown) {
  const rows = String(markdown || '')
    .split('\n')
    .filter((line) => line.trim().startsWith('|') && !/^\|\s*-/.test(line.trim()));
  let open = 0;
  let half = 0;
  let done = 0;
  for (const row of rows) {
    const cells = row.split('|').map((c) => c.trim()).filter(Boolean);
    const last = cells[cells.length - 1] ?? '';
    if (last.startsWith('✅')) done++;
    else if (last.startsWith('◐')) half++;
    else if (last.startsWith('○')) open++;
  }
  return { open, half, done };
}

/** Ein Pfad mit `{id}` als Muster, das auch `f"…/{org.id}/…"` und `` `…/${id}/…` `` in Tests findet. */
export function endpointPattern(/** @type {string} */ path) {
  const escaped = path
    .split(/\{[^}]+\}/)
    .map((/** @type {string} */ part) => part.replace(/[.*+?^$()|[\]\\]/g, '\\$&'))
    // Ein Platzhalter im Test: ein Ausdruck in `{…}` (f-String) oder `${…}` als Ganzes - auch mit Anführungszeichen
    // (`f"/api/x/{vorlage['id']}"`) -, sonst ein Stück ohne `/`, Anführungszeichen und Leerraum.
    .join('(?:\\$?\\{[^}]+\\}|[^/"\'`\\s]+)');
  return new RegExp(`${escaped}(?![\\w-]|/[\\w])`);
}

/**
 * Feste Adressen in Konstanten einsetzen: `BASE = "/api/x"` und dann `f"{BASE}/y"` oder `` `${BASE}/y` ``
 * werden zu `/api/x/y`, damit die Suche nach Endpunkten sie findet.
 */
export function expandConstants(/** @type {string} */ text) {
  /** @type {Map<string, string>} */
  const constants = new Map();
  for (const m of text.matchAll(/^\s*(?:export\s+)?(?:const\s+)?([A-Z_][A-Z0-9_]*)\s*(?::[^=]+)?=\s*(['"`])(\/[^'"`$]*)\2/gm))
    constants.set(m[1], m[3]);
  let out = text;
  for (const [name, value] of constants) {
    out = out
      .replaceAll(`\${${name}}`, value)
      .replaceAll(`{${name}}`, value)
      .replace(new RegExp(`\\b${name}\\s*\\+\\s*(['"\`])`, 'g'), `$1${value}`);
  }
  return out;
}

/** Welche Endpunkte in keinem Test vorkommen. */
export function untested(/** @type {{ path: string }[]} */ endpoints, /** @type {string[]} */ testTexts) {
  const paths = [...new Set(endpoints.map((e) => e.path))];
  const all = testTexts.map(expandConstants).join('\n');
  return paths.filter((path) => !endpointPattern(path).test(all));
}

const owner = (/** @type {unknown} */ module) => String(module || 'core').split('.')[0];

/** Testet eine Datei „aus heißt aus“ für die Erweiterung `key` (`crm.anrufe`)? */
export function offTestFor(/** @type {string} */ key, /** @type {TestFile[]} */ tests) {
  const quoted = new RegExp(`['"]${key.replace('.', '\\.')}['"]`);
  const switching = /write_state|ModuleState|with_enabled|disabled|isEnabled|enabled:\s*false|abschalt|ausschalt/i;
  const named = /aus_heisst_aus|aus heißt aus|aus heisst aus|abgeschaltet|ausgeschaltet|off_means_off/i;
  return tests.some(
    (t) => (quoted.test(t.text) && switching.test(t.text)) || (t.extension === key && named.test(t.text))
  );
}

// --- Bewertung --------------------------------------------------------------------------------------

/**
 * Bewertet ein Modul. `input`:
 * `{name, manifest, packages, coreVersion, docs: {index, roadmapIndex, versionPage, hilfe, plan10},
 *   moduleTs, i18n: {frontend, server}, tests: [{path, text, extension}], counts: {backend, frontend},
 *   extensions: [key], hasFrontend, hasBackend, registry}` - `registry` ist die Ausgabe von
 * `manage.py reife_daten` oder `null`.
 *
 * @param {Input} input
 * @returns {Result}
 */
export function evaluate(input) {
  /** @type {Row[]} */
  const rows = [];
  const add = (/** @type {string} */ key, /** @type {string} */ label, /** @type {string} */ status, /** @type {string} */ detail) =>
    rows.push({ key, label, status, detail });
  const m = input.manifest ?? {};
  /** @type {string} */
  const stage = m.stage ?? 'release';
  /** @type {Record<string, string>} */
  const stageWords = { alpha: 'Alpha', beta: 'Beta', release: 'Release' };
  const stageWord = stageWords[stage] ?? stage;

  // module.json
  const problems = [];
  if (!/^\d+\.\d+\.\d+$/.test(m.version ?? '')) problems.push('version fehlt');
  if (!m.requires_core) problems.push('requires_core fehlt');
  else if (input.coreVersion && !satisfies(input.coreVersion, m.requires_core))
    problems.push(`Core ${input.coreVersion} passt nicht zu ${m.requires_core}`);
  if (!Array.isArray(m.npm_dependencies)) problems.push('npm_dependencies fehlt');
  else {
    const unknown = m.npm_dependencies.filter((/** @type {string} */ p) => input.packages && !input.packages.has(p));
    if (unknown.length) problems.push(`nicht in package.json: ${unknown.join(', ')}`);
  }
  add('manifest', 'module.json', problems.length ? RED : GREEN,
    problems.length ? problems.join('; ') : `${m.version}, ${stageWord}, Core ${m.requires_core}`);

  // Version selbst
  const major = parseInt(String(m.version ?? '0').split('.')[0], 10) || 0;
  if (major >= 1 && stage === 'release') add('version', 'Version', GREEN, `${m.version}`);
  else add('version', 'Version', YELLOW, major >= 1 ? `${m.version}, aber ${stageWord}` : `noch ${m.version}`);

  // Aktuelle Version der Doku
  const expectedStage = stage === 'release' ? 'Release' : stageWord;
  const docProblems = [];
  for (const [label, text] of [['Modulseite', input.docs?.index], ['Roadmap', input.docs?.roadmapIndex]]) {
    if (text == null) {
      docProblems.push(`${label} fehlt`);
      continue;
    }
    const found = currentVersion(text);
    if (!found) docProblems.push(`${label} ohne „Aktuelle Version“`);
    else if (found.version !== m.version || found.stage !== expectedStage)
      docProblems.push(`${label}: v${found.version} (${found.stage}), module.json ${m.version} (${expectedStage})`);
  }
  add('docs', 'Aktuelle Version', docProblems.length ? RED : GREEN,
    docProblems.length ? docProblems.join('; ') : `v${m.version} (${expectedStage}) auf Modulseite und Roadmap`);

  // Seite der Version
  const page = input.docs?.versionPage;
  if (page == null) add('release-notes', 'Seite der Version', YELLOW, `keine Roadmap-Seite ${versionFolders(m.version)[0]}`);
  else if (!/^##\s+Neu in dieser Version/m.test(page))
    add('release-notes', 'Seite der Version', YELLOW, '„## Neu in dieser Version“ fehlt');
  else add('release-notes', 'Seite der Version', GREEN, '„Neu in dieser Version“ da');

  // Nutzer-Hilfe
  const hasHelp = /\bhelp\s*:\s*\{/.test(input.moduleTs ?? '');
  const hasPage = input.docs?.hilfe != null;
  if (!input.hasFrontend) add('help', 'Nutzer-Hilfe', hasPage ? GREEN : YELLOW, hasPage ? 'hilfe.md (ohne Oberfläche)' : 'keine hilfe.md');
  else if (hasHelp && hasPage) add('help', 'Nutzer-Hilfe', GREEN, '`help` in register(), hilfe.md');
  // Ein System-Modul (Desktop) hat keine eigenen Seiten, denen `help` eine Stelle zuordnen könnte.
  else if (m.kind === 'system' && hasPage) add('help', 'Nutzer-Hilfe', GREEN, 'hilfe.md (System-Modul ohne eigene Seiten)');
  else add('help', 'Nutzer-Hilfe', YELLOW, [!hasHelp && '`help` in register() fehlt', !hasPage && 'hilfe.md fehlt'].filter(Boolean).join(', '));

  // Onboarding (Core 1.3.8, docs/roadmap/v1-3-8/onboarding.md): mindestens ein erster Schritt in register().
  const steps = (input.moduleTs ?? '').match(/\bid:\s*'[a-z0-9_-]+\.[a-z0-9_.-]+'[^}]*\bhref:/g)?.length ?? 0;
  const hasOnboarding = /\bonboarding\s*:\s*\[/.test(input.moduleTs ?? '') && steps > 0;
  if (!input.hasFrontend || m.kind === 'system') add('onboarding', 'Onboarding', GREEN, 'ohne eigene Seiten');
  else add('onboarding', 'Onboarding', hasOnboarding ? GREEN : YELLOW,
    hasOnboarding ? `${steps} erste Schritte` : 'keine ersten Schritte (`onboarding` in register())');

  // Sprachen
  const lang = input.i18n ?? {};
  const langProblems = (lang.frontend ?? 0) + (lang.server ?? 0);
  add('i18n', 'Sprachen', langProblems ? RED : GREEN,
    langProblems ? `${lang.frontend ?? 0} Funde in der Oberfläche, ${lang.server ?? 0} Meldungen des Servers ohne Englisch` : 'Deutsch und Englisch vollständig');

  // Tests
  const counts = input.counts ?? { backend: 0, frontend: 0 };
  const testMissing = [];
  if (input.hasBackend && !counts.backend) testMissing.push('keine Backend-Tests');
  if (input.hasFrontend && !counts.frontend) testMissing.push('keine Vitest-Tests');
  add('tests', 'Tests', counts.backend + counts.frontend === 0 ? RED : testMissing.length ? YELLOW : GREEN,
    `${counts.backend} Backend, ${counts.frontend} Frontend${testMissing.length ? ` - ${testMissing.join(', ')}` : ''}`);

  const reg = input.registry;
  const mine = (/** @type {any[] | undefined} */ list) => (list ?? []).filter((x) => owner(x.module ?? x) === input.name);
  if (reg) {
    const endpoints = mine(reg.endpoints);
    if (endpoints.length) {
      const missing = untested(endpoints, (input.tests ?? []).map((t) => t.text));
      const paths = new Set(endpoints.map((e) => e.path)).size;
      const share = (paths - missing.length) / paths;
      add('endpoints', 'Endpunkte mit Test', missing.length === 0 ? GREEN : share >= 0.8 ? YELLOW : RED,
        `${paths - missing.length} von ${paths}${missing.length ? ` - ohne: ${missing.slice(0, 4).join(', ')}${missing.length > 4 ? ` (+${missing.length - 4})` : ''}` : ''}`);
    } else add('endpoints', 'Endpunkte mit Test', GREEN, 'keine eigenen Endpunkte');

    // Sicherheitsvertrag: offene Router stehen in ANONYMOUS, kein Eintrag zeigt ins Leere.
    const keys = new Set(endpoints.map((e) => `${e.method} ${e.path}`));
    const anonymous = new Set((reg.contract?.anonymous ?? []).map((/** @type {[string, string]} */ [method, path]) => `${method} ${path}`));
    const team = [...new Set((reg.contract?.team ?? []).map((/** @type {[string, string]} */ [method, path]) => `${method} ${path}`))];
    const prefixes = [...new Set(endpoints.map((e) => e.path.split('/').slice(0, 3).join('/')))];
    const everything = new Set((reg.endpoints ?? []).map((/** @type {Endpoint} */ e) => `${e.method} ${e.path}`));
    const stale = [...anonymous, ...team].filter(
      (k) => prefixes.some((p) => k.split(' ')[1] === p || k.split(' ')[1].startsWith(p + '/')) && !everything.has(k)
    );
    const openUnlisted = endpoints.filter((e) => e.public && !anonymous.has(`${e.method} ${e.path}`));
    const teamMine = team.filter((k) => keys.has(k)).length;
    const anonMine = [...anonymous].filter((k) => keys.has(k)).length;
    const contractProblems = [];
    if (openUnlisted.length) contractProblems.push(`${openUnlisted.length} offene ohne Eintrag in ANONYMOUS`);
    if (stale.length) contractProblems.push(`Eintrag ohne Endpunkt: ${stale.slice(0, 3).join(', ')}`);
    add('contract', 'Sicherheitsvertrag', contractProblems.length ? YELLOW : GREEN,
      contractProblems.length ? contractProblems.join('; ') : endpoints.length
        ? `${endpoints.length} Wege: ${anonMine} ohne Anmeldung, ${teamMine} für das Team eingetragen, Rest nur mit Recht`
        : 'keine eigenen Endpunkte');

    // Sicherung der eigenen Tabellen
    const tables = mine(reg.tables).map((t) => t.name);
    const backedUp = new Set(mine(reg.backups).flatMap((b) => b.tables));
    const notBacked = tables.filter((t) => !backedUp.has(t));
    if (!tables.length) add('backup', 'Sicherung', GREEN, 'keine eigenen Tabellen');
    else add('backup', 'Sicherung', notBacked.length === tables.length ? RED : notBacked.length ? YELLOW : GREEN,
      notBacked.length ? `${tables.length - notBacked.length} von ${tables.length} Tabellen - ohne: ${notBacked.slice(0, 4).join(', ')}${notBacked.length > 4 ? ` (+${notBacked.length - 4})` : ''}` : `alle ${tables.length} Tabellen`);

    // Demo, Suche, Leistung - nur wo das Modul Daten hat
    const demo = (reg.demo ?? []).filter((/** @type {string} */ d) => owner(d) === input.name);
    if (!tables.length) add('demo', 'Demo-Daten', GREEN, 'keine eigenen Tabellen');
    else add('demo', 'Demo-Daten', demo.length ? GREEN : YELLOW, demo.length ? demo.join(', ') : 'kein Anbieter (register_demo_data)');
    const search = (reg.search ?? []).filter((/** @type {string} */ d) => owner(d) === input.name);
    if (!tables.length) add('search', 'Suche über alle Module', GREEN, 'keine eigenen Tabellen');
    else add('search', 'Suche über alle Module', search.length ? GREEN : YELLOW, search.length ? search.join(', ') : 'kein Anbieter (register_search)');
    const load = (reg.load_checks ?? []).filter((/** @type {string} */ d) => owner(d) === input.name);
    if (!tables.length) add('load', 'Leistungstest', GREEN, 'keine eigenen Tabellen');
    else add('load', 'Leistungstest', load.length ? GREEN : YELLOW, load.length ? 'Messpunkte angemeldet (register_load_check)' : 'keine Messpunkte (register_load_check)');
  }

  // Erweiterungen
  const exts = input.extensions ?? [];
  if (!exts.length) add('extensions', 'Erweiterungen „aus heißt aus“', GREEN, 'keine Erweiterungen');
  else {
    const without = exts.filter((key) => !offTestFor(key, input.tests ?? []));
    add('extensions', 'Erweiterungen „aus heißt aus“', without.length ? YELLOW : GREEN,
      without.length ? `${exts.length - without.length} von ${exts.length} - ohne Test: ${without.join(', ')}` : `alle ${exts.length} mit Test`);
  }

  // Plan für 1.0
  if (input.docs?.plan10 == null) add('plan', 'Plan für 1.0', YELLOW, 'keine Seite roadmap/v1-0');
  else {
    const { open, half, done } = openPoints(input.docs.plan10);
    add('plan', 'Plan für 1.0', open + half ? YELLOW : GREEN,
      open + half ? `${open} offen, ${half} halb, ${done} erledigt` : `alle ${done} erledigt`);
  }

  // Urteil; die Zeile „Version“ zählt nicht - sie sagt nur, ob es 1.0 schon ist.
  const blocking = rows.filter((r) => r.key !== 'version' && r.status !== GREEN);
  const ready = blocking.length === 0;
  if (stage === 'release' && !ready)
    rows.push({ key: 'stage', label: 'stage', status: RED,
      detail: m.stage ? '„release“, aber nicht bereit' : 'ohne `stage` gilt Release - ehrlich `"stage": "beta"` setzen' });
  else rows.push({ key: 'stage', label: 'stage', status: GREEN, detail: stageWord });
  return { name: input.name, version: m.version, stage: stageWord, rows, ready,
    claimsRelease: stage === 'release',
    // Gezählt ohne die Zeile „Version“ - unter 1.0 ist sie immer gelb.
    score: Object.fromEntries([GREEN, YELLOW, RED].map((s) => [{ [GREEN]: 'green', [YELLOW]: 'yellow', [RED]: 'red' }[s],
      rows.filter((r) => r.key !== 'version' && r.status === s).length])) };
}

// --- Ausgabe ---------------------------------------------------------------------------------------

/** @type {Record<string, string>} */
const DOT = { [GREEN]: '🟢', [YELLOW]: '🟡', [RED]: '🔴' };

export function formatModule(/** @type {Result} */ result) {
  const width = Math.max(...result.rows.map((r) => r.label.length));
  const lines = [`Reife von ${result.name} (${result.version}, ${result.stage})`, ''];
  for (const r of result.rows) lines.push(`${DOT[r.status]} ${r.label.padEnd(width)}  ${r.detail}`);
  lines.push('', `Bereit für 1.0: ${result.ready ? 'ja' : 'nein'}`);
  return lines.join('\n');
}

/** Reihenfolge: bereit zuerst, dann wenige rote, dann wenige gelbe. */
export function ranked(/** @type {Result[]} */ results) {
  return [...results].sort((a, b) => Number(b.ready) - Number(a.ready) || a.score.red - b.score.red || a.score.yellow - b.score.yellow || a.name.localeCompare(b.name));
}

/**
 * @param {Result[]} results
 * @param {{ markdown?: boolean }} [options]
 */
export function formatOverview(results, { markdown = false } = {}) {
  const keys = results[0]?.rows.map((r) => r.key) ?? [];
  const labels = results[0]?.rows.map((r) => r.label) ?? [];
  const sorted = ranked(results);
  if (markdown) {
    /** @type {Record<string, string>} */
    const short = { [GREEN]: '✅', [YELLOW]: '◐', [RED]: '✗' };
    const head = `| Modul | Version | bereit | gelb | rot | ${labels.join(' | ')} |`;
    const sep = `|${' --- |'.repeat(5 + labels.length)}`;
    const body = sorted.map((r) => {
      const cells = keys.map((k) => short[r.rows.find((x) => x.key === k)?.status ?? ''] ?? '');
      return `| ${r.name} | ${r.version} (${r.stage}) | ${r.ready ? 'ja' : 'nein'} | ${r.score.yellow} | ${r.score.red} | ${cells.join(' | ')} |`;
    });
    return [head, sep, ...body].join('\n');
  }
  const lines = sorted.map((r) => {
    const dots = keys.map((k) => DOT[r.rows.find((x) => x.key === k)?.status ?? ''] ?? '  ').join('');
    return `${r.name.padEnd(16)} ${String(r.version).padEnd(7)} ${dots}  ${r.ready ? 'bereit' : `${r.score.red} rot, ${r.score.yellow} gelb`}`;
  });
  return [`Spalten: ${labels.join(', ')}`, '', ...lines, '', `Bereit für 1.0: ${sorted.filter((r) => r.ready).map((r) => r.name).join(', ') || 'keines'}`].join('\n');
}

// --- Daten sammeln ----------------------------------------------------------------------------------

/** @returns {Generator<string>} */
function* walk(/** @type {string} */ dir) {
  if (!existsSync(dir)) return;
  for (const name of readdirSync(dir)) {
    if (name === 'node_modules' || name === '__pycache__' || name.startsWith('.')) continue;
    const path = join(dir, name);
    if (statSync(path).isDirectory()) yield* walk(path);
    else yield path;
  }
}

const read = (/** @type {string} */ path) => (existsSync(path) ? readFileSync(path, 'utf8') : null);

/** `skript` -> `scripts` aus `mkdocs_hooks.py`, umgedreht. */
function docFolders() {
  const text = read(join(ROOT, 'core/tools/mkdocs_hooks.py')) ?? '';
  const m = text.match(/DOC_FOLDER_TO_MODULE\s*=\s*\{([^}]*)\}/);
  /** @type {Record<string, string>} */
  const map = {};
  for (const [, folder, module] of (m?.[1] ?? '').matchAll(/"([^"]+)":\s*"([^"]+)"/g)) map[module] = folder;
  return map;
}

export function moduleNames() {
  if (!existsSync(join(ROOT, 'modules'))) return [];
  return readdirSync(join(ROOT, 'modules'))
    .filter((n) => existsSync(join(ROOT, 'modules', n, 'module.json')))
    .sort();
}

function registryData() {
  const python = join(ROOT, '.venv/bin/python');
  if (!existsSync(python)) return null;
  try {
    const out = execFileSync(python, [join(ROOT, 'core/backend/manage.py'), 'reife_daten'], {
      cwd: ROOT, encoding: 'utf8', maxBuffer: 64 * 1024 * 1024, stdio: ['ignore', 'pipe', 'pipe']
    });
    return JSON.parse(out.slice(out.indexOf('{')));
  } catch (/** @type {any} */ error) {
    console.error(`manage.py reife_daten gescheitert - ohne Zeilen aus der Registry:\n${error.stderr ?? error.message}`);
    return null;
  }
}

function frontendI18n(/** @type {string} */ name) {
  // `check-i18n --list` scheitert nie; die Zahl steht in der Fehlerausgabe.
  const result = (() => {
    try {
      return execFileSync('node', [join(ROOT, 'core/tools/check-i18n.mjs'), `modules/${name}/`, '--list'], {
        cwd: ROOT, encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe']
      });
    } catch (/** @type {any} */ error) {
      return String(error.stdout ?? '') + String(error.stderr ?? '');
    }
  })();
  return result;
}

/**
 * @param {string} name
 * @param {{ registry: Record<string, any> | null, serverI18n?: Record<string, number> }} data
 * @returns {Input}
 */
export function gather(name, { registry, serverI18n }) {
  const dir = join(ROOT, 'modules', name);
  const manifest = JSON.parse(readFileSync(join(dir, 'module.json'), 'utf8'));
  const pkg = JSON.parse(readFileSync(join(ROOT, 'package.json'), 'utf8'));
  const packages = new Set([...Object.keys(pkg.dependencies ?? {}), ...Object.keys(pkg.devDependencies ?? {})]);
  const coreVersion = JSON.parse(readFileSync(join(ROOT, 'core/core.json'), 'utf8')).version;
  const folder = docFolders()[name] ?? name;
  const docs = join(ROOT, 'docs/module', folder);
  const versionPage = versionFolders(manifest.version).map((v) => read(join(docs, 'roadmap', v, 'index.md'))).find((t) => t != null) ?? null;

  /** @type {TestFile[]} */
  const tests = [];
  const counts = { backend: 0, frontend: 0 };
  let hasFrontend = false;
  let hasBackend = false;
  for (const path of walk(dir)) {
    const rel = relative(dir, path);
    const ext = rel.match(/^extensions\/([^/]+)\//)?.[1];
    const base = path.split('/').pop() ?? '';
    if (/\.(svelte)$/.test(base) || (base === 'module.ts')) hasFrontend = true;
    if (base === 'apps.py') hasBackend = true;
    if (/^test_.*\.py$/.test(base)) {
      const text = readFileSync(path, 'utf8');
      counts.backend += (text.match(/^\s*(async\s+)?def test_/gm) ?? []).length;
      tests.push({ path: rel, text, extension: ext ? `${name}.${ext}` : null });
    } else if (/\.test\.ts$/.test(base)) {
      const text = readFileSync(path, 'utf8');
      counts.frontend += (text.match(/\b(it|test)(\.each\([^)]*\))?\(\s*['"`]/g) ?? []).length;
      tests.push({ path: rel, text, extension: ext ? `${name}.${ext}` : null });
    }
  }
  // Tests des Produkts, die ein Modul beim Namen nennen (`products/<produkt>/tests/`).
  for (const path of walk(join(ROOT, 'products'))) {
    if (!/(^|\/)test_.*\.py$/.test(path) && !path.endsWith('.test.ts')) continue;
    const text = readFileSync(path, 'utf8');
    if (text.includes(`/api/${name}`)) tests.push({ path: relative(ROOT, path), text, extension: null });
  }
  const extensions = existsSync(join(dir, 'extensions'))
    ? readdirSync(join(dir, 'extensions')).filter((e) => existsSync(join(dir, 'extensions', e, 'extension.json'))).map((e) => `${name}.${e}`)
    : [];
  const i18nOut = frontendI18n(name);
  const frontend = Number(i18nOut.match(/Sprachen:\s*(\d+)\s*Funde/)?.[1] ?? 0);
  return {
    name, manifest, packages, coreVersion,
    docs: {
      index: read(join(docs, 'index.md')),
      roadmapIndex: read(join(docs, 'roadmap/index.md')),
      versionPage,
      hilfe: read(join(docs, 'hilfe.md')),
      plan10: read(join(docs, 'roadmap/v1-0/index.md'))
    },
    moduleTs: read(join(dir, 'frontend/module.ts')),
    i18n: { frontend, server: serverI18n?.[name] ?? 0 },
    tests, counts, extensions, hasFrontend, hasBackend,
    registry
  };
}

export function parseArgs(/** @type {string[]} */ argv) {
  const flags = new Set(argv.filter((a) => a.startsWith('--')));
  const known = new Set(['--alle', '--markdown', '--json', '--ohne-python']);
  for (const f of flags) if (!known.has(f)) throw new Error(`Unbekannte Option ${f}`);
  const names = argv.filter((a) => !a.startsWith('--'));
  if (!flags.has('--alle') && names.length === 0) throw new Error('Aufruf: npm run reife -- <modul> | --alle [--markdown] [--json]');
  return { all: flags.has('--alle'), markdown: flags.has('--markdown'), json: flags.has('--json'), python: !flags.has('--ohne-python'), names };
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  const names = args.all ? moduleNames() : args.names;
  for (const n of names) if (!existsSync(join(ROOT, 'modules', n, 'module.json'))) throw new Error(`Kein Modul ${n} (modules/${n}/module.json)`);
  const data = args.python ? registryData() : null;
  const results = names.map((n) => evaluate(gather(n, { registry: data, serverI18n: data?.server_i18n })));
  if (args.json) console.log(JSON.stringify(results, null, 2));
  else if (args.all || results.length > 1) console.log(formatOverview(results, { markdown: args.markdown }));
  else console.log(formatModule(results[0]));
  if (results.some((r) => r.claimsRelease && !r.ready)) process.exitCode = 1;
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  main().catch((error) => {
    console.error(error.message);
    process.exit(2);
  });
}
