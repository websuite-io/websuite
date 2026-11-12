#!/usr/bin/env node
/**
 * Muster, die in modulstack.app nicht vorkommen - geprüft bei jedem `npm run check`.
 *
 * Kein Ersatz für ein Review, sondern eine Leitplanke: was hier anschlägt, ist fast immer eine
 * Lücke oder der Anfang einer (`docs/konzept/sicherheit.md`, „Regeln beim Entwerfen“).
 *
 *   Browser:  `{@html}`, `innerHTML`/`outerHTML`/`insertAdjacentHTML`, `document.write`, `eval`,
 *             `new Function` - Svelte escaped Text; HTML aus Daten wäre XSS.
 *   Python:   `shell=True`, `.raw(`/`.extra(`, f-Strings in `cursor.execute`, `verify=False`,
 *             `mark_safe`, `pickle.load`, `yaml.load`, `eval`/`exec`, `csrf_exempt`.
 *
 * Ausnahmen stehen in `ALLOWED` - je Datei und Muster, mit Grund. Anders als bei den Schichten
 * (`check-layers.mjs`) geht es ohne nicht: drei Endpunkte für Maschinen brauchen `csrf_exempt`.
 * Eine neue Ausnahme ist eine Entscheidung im Review, kein Handgriff, um den Check grün zu machen.
 */
import { readFileSync, readdirSync, statSync, existsSync } from 'node:fs';
import { dirname, join, relative, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..', '..');

const BROWSER = [
  [/\{@html\b/, '{@html} - HTML aus Daten wäre XSS; Text mit {…} ausgeben'],
  [/\.(innerHTML|outerHTML)\s*=|insertAdjacentHTML\(/, 'HTML per DOM setzen - XSS; textContent oder Svelte'],
  [/document\.write\(/, 'document.write'],
  [/(^|[^.\w])eval\(/, 'eval'],
  [/new Function\(/, 'new Function - wie eval']
];

const PYTHON = [
  [/shell\s*=\s*True/, 'subprocess mit shell=True - Befehle als Liste übergeben'],
  [/\.(raw|extra)\(/, 'rohe SQL über das ORM - Querysets/Parameter nehmen'],
  [/cursor\.execute\(\s*f["']/, 'f-String in SQL - Parameter nehmen'],
  [/verify\s*=\s*False/, 'TLS-Prüfung aus'],
  [/mark_safe\(/, 'mark_safe - HTML aus Daten'],
  [/pickle\.loads?\(/, 'pickle aus fremden Daten führt Code aus'],
  [/yaml\.load\((?![^)]*SafeLoader)/, 'yaml.load ohne SafeLoader - yaml.safe_load'],
  [/(^|[^.\w])(eval|exec)\(/, 'eval/exec'],
  [/csrf_exempt/, 'csrf_exempt - nur für Endpunkte ohne Sitzung (Maschinen)']
];

/** Datei (relativ) -> Muster-Beschreibungen, die dort erlaubt sind, mit Grund. */
const ALLOWED = {
  'core/extensions/mcp/backend/server.py': {
    'csrf_exempt - nur für Endpunkte ohne Sitzung (Maschinen)': 'MCP: nur mit Bearer-Schlüssel, nie mit Sitzung'
  },
  'core/extensions/mcp/backend/oauth.py': {
    'csrf_exempt - nur für Endpunkte ohne Sitzung (Maschinen)':
      'OAuth-Registrierung und -Token (RFC 7591/6749): Maschine zu Maschine, PKCE; die Freigabe selbst hat csrf_protect'
  }
};

function* walk(dir) {
  if (!existsSync(dir)) return;
  for (const name of readdirSync(dir)) {
    if (name === 'node_modules' || name.startsWith('.') || name === 'migrations' || name === '__pycache__') continue;
    const path = join(dir, name);
    if (statSync(path).isDirectory()) yield* walk(path);
    else yield path;
  }
}

const problems = [];
let files = 0;
// Die Designs der Produkte (`products/<p>/designs/`, Core 1.3.12) laufen wie der Core in der Seite.
const productDesigns = existsSync(join(ROOT, 'products'))
  ? readdirSync(join(ROOT, 'products')).map((p) => join('products', p, 'designs')).filter((d) => existsSync(join(ROOT, d)))
  : [];
for (const top of ['core', 'modules', 'src', ...productDesigns]) {
  for (const path of walk(join(ROOT, top))) {
    const rel = relative(ROOT, path);
    const isTest = /(^|\/)test_[^/]*\.py$|\.test\.ts$|\/tests\//.test(rel);
    let rules = null;
    if (/\.(svelte|ts|js)$/.test(rel)) rules = BROWSER;
    else if (rel.endsWith('.py')) rules = PYTHON;
    if (!rules || isTest || rel === 'core/tools/check-security.mjs') continue;
    files += 1;
    const lines = readFileSync(path, 'utf8').split('\n');
    lines.forEach((line, index) => {
      const code = rel.endsWith('.py') ? line.replace(/#.*$/, '') : line.replace(/\/\/.*$/, '');
      for (const [pattern, why] of rules) {
        if (pattern.test(code) && !ALLOWED[rel]?.[why]) problems.push(`${rel}:${index + 1}  ${why}\n    ${line.trim()}`);
      }
    });
  }
}

if (problems.length) {
  console.error(`Sicherheitsmuster gefunden (${problems.length}) - beheben oder im Review als Ausnahme begründen:\n`);
  console.error(problems.join('\n'));
  process.exit(1);
}
console.log(`Sicherheitsmuster: keine (${files} Dateien geprüft).`);
