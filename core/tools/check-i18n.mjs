#!/usr/bin/env node
/**
 * Sprachen vollständig prüfen (Core 1.3.8) - Teil von `npm run check`.
 *
 * Zwei Prüfungen über `core/` und `modules/`:
 *
 * 1. **Gleiche Schlüssel in Deutsch und Englisch.** Jede Datei `messages.ts` (und `i18n/messages/*.ts`)
 *    mit `export const de = {…}` und `export const en = {…}` muss in beiden dieselben Schlüssel haben.
 *    Meist erzwingt das schon der Typ `Record<keyof typeof de, string>`; hier auch ohne ihn.
 * 2. **Keine festen deutschen Texte im Markup.** In `.svelte`-Dateien zählt als fester Text: ein
 *    Textknoten oder ein Attribut für Menschen (`title`, `placeholder`, `aria-label`, `alt`, `label`)
 *    mit einem deutschen Zeichen (ä ö ü ß) oder einem Wort aus der Liste unten - außerhalb von `{…}`.
 *    Kommentare, `<script>` und `<style>` zählen nicht.
 *
 * Was (noch) nicht übersetzt ist, steht mit Grund in `core/tools/i18n-exceptions.json`
 * (`{"datei": "grund"}`); eine Datei dort wird übersprungen. Mit `--list` zeigt die Prüfung alle Funde,
 * ohne zu scheitern.
 */
import { readFileSync, readdirSync, statSync, existsSync } from 'node:fs';
import { join, relative } from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = fileURLToPath(new URL('../..', import.meta.url));
const LIST = process.argv.includes('--list');
const only = process.argv.filter((a) => !a.startsWith('--')).slice(2);
const exceptionsFile = join(ROOT, 'core/tools/i18n-exceptions.json');
const exceptions = existsSync(exceptionsFile) ? JSON.parse(readFileSync(exceptionsFile, 'utf8')) : {};

/** Häufige deutsche Wörter ohne Umlaut - ein englischer Satz enthält sie praktisch nie. */
const GERMAN_WORDS =
  /\b(und|oder|nicht|kein|keine|noch|wird|werden|der|die|das|den|dem|ist|sind|mit|für|zum|zur|bitte|Abschnitt|Abschnitte|Skript|Skripte|Fassung|Antwort|Speichern|Abbrechen|Löschen|Schließen|Bearbeiten|Neu|Neue|Neues|Version|Fortschritt|Einstellungen|Hinzufügen|Weiter|Zurück|Fertig|Fehler|Hilfe|Suche|Suchen|Alle|Ohne|Titel|Datei|Laden|Übernehmen)\b/;
const UMLAUT = /[äöüÄÖÜß]/;
const HUMAN_ATTRS = /\b(title|placeholder|aria-label|alt|label)="([^"{}]*)"/g;

function walk(dir, out = []) {
  // `modules/` fehlt in der Kopie des Core.
  if (!existsSync(dir)) return out;
  for (const name of readdirSync(dir)) {
    if (name === 'node_modules' || name.startsWith('.') || name === '__pycache__') continue;
    const path = join(dir, name);
    const stat = statSync(path);
    if (stat.isDirectory()) walk(path, out);
    else out.push(path);
  }
  return out;
}

// Mit den Designs der Produkte (`products/<p>/designs/`, Core 1.3.12) - auch dort jeder Text über `t()`.
const productDesigns = readdirSync(join(ROOT, 'products'))
  .map((p) => join(ROOT, 'products', p, 'designs'))
  .filter((d) => existsSync(d));
const files = [...walk(join(ROOT, 'core')), ...walk(join(ROOT, 'modules')), ...productDesigns.flatMap((d) => walk(d))].filter(
  (f) => !only.length || only.some((o) => relative(ROOT, f).startsWith(o))
);
const problems = [];

// 1 - Schlüssel
for (const file of files.filter((f) => /messages(\/[^/]+)?\.ts$/.test(f) && !f.endsWith('.test.ts'))) {
  const text = readFileSync(file, 'utf8');
  const block = (name) => {
    const start = text.search(new RegExp(`export const ${name}\\b[^=]*=\\s*\\{`));
    if (start < 0) return null;
    const open = text.indexOf('{', start);
    let depth = 0;
    for (let i = open; i < text.length; i++) {
      if (text[i] === '{') depth++;
      else if (text[i] === '}' && --depth === 0) return text.slice(open, i);
    }
    return null;
  };
  const de = block('de');
  const en = block('en');
  if (!de || !en) continue;
  const keys = (body) => new Set([...body.matchAll(/^\s*'([^']+)'\s*:/gm)].map((m) => m[1]));
  const kd = keys(de);
  const ke = keys(en);
  const missing = [...kd].filter((k) => !ke.has(k));
  const extra = [...ke].filter((k) => !kd.has(k));
  if (missing.length) problems.push(`${relative(ROOT, file)}: Englisch fehlt für ${missing.slice(0, 5).join(', ')}${missing.length > 5 ? ` (+${missing.length - 5})` : ''}`);
  if (extra.length) problems.push(`${relative(ROOT, file)}: nur Englisch: ${extra.slice(0, 5).join(', ')}`);
}

// 2 - feste Texte
function markupOf(source) {
  return source
    .replace(/<script[\s\S]*?<\/script>/g, (m) => m.replace(/[^\n]/g, ' '))
    .replace(/<style[\s\S]*?<\/style>/g, (m) => m.replace(/[^\n]/g, ' '))
    .replace(/<!--[\s\S]*?-->/g, (m) => m.replace(/[^\n]/g, ' '));
}

function stripBraces(text) {
  let out = '';
  let depth = 0;
  for (const ch of text) {
    if (ch === '{') depth++;
    else if (ch === '}') depth = Math.max(0, depth - 1);
    else if (depth === 0) out += ch;
  }
  return out;
}

const looksGerman = (s) => UMLAUT.test(s) || GERMAN_WORDS.test(s);

for (const file of files.filter((f) => f.endsWith('.svelte'))) {
  const rel = relative(ROOT, file);
  if (exceptions[rel] && !LIST) continue;
  const markup = markupOf(readFileSync(file, 'utf8'));
  const lines = markup.split('\n');
  lines.forEach((line, index) => {
    for (const match of line.matchAll(HUMAN_ATTRS)) {
      if (looksGerman(match[2])) problems.push(`${rel}:${index + 1}: ${match[1]}="${match[2].trim().slice(0, 60)}"`);
    }
  });
  // Textknoten: zwischen > und <, ohne Ausdrücke in {…}.
  const flat = stripBraces(markup.replace(/<[^>]*>/g, (tag) => '<' + tag.slice(1).replace(/[^\n]/g, ' ')));
  flat.split('<').forEach((chunk) => {
    // Tags sind schon zu Leerzeichen geworden - übrig bleibt der Text dahinter.
    const text = chunk.trim();
    if (text && /[A-Za-zÄÖÜäöüß]{2,}/.test(text) && looksGerman(text)) {
      const at = markup.indexOf(text.split('\n')[0].trim());
      const lineNo = at >= 0 ? markup.slice(0, at).split('\n').length : 0;
      problems.push(`${rel}:${lineNo}: Text „${text.replace(/\s+/g, ' ').slice(0, 60)}“`);
    }
  });
}

if (problems.length) {
  console.error(`Sprachen: ${problems.length} Funde - Text nach t(), Englisch ergänzen oder mit Grund in core/tools/i18n-exceptions.json:`);
  for (const p of problems) console.error(`  ${p}`);
  if (!LIST) process.exit(1);
} else {
  console.log(`Sprachen vollständig: ${files.filter((f) => f.endsWith('.svelte')).length} Oberflächen, Deutsch und Englisch gleich.`);
}
