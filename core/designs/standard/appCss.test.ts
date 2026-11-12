import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';

/**
 * Keine freistehende Klassenregel in `app.css`.
 *
 * Ungelayertes CSS schlägt `@layer utilities` - unabhängig von Spezifität und
 * Reihenfolge. Genau daran ist eine `.container { max-width: 1400px }` ausserhalb
 * jedes `@layer` lange unbemerkt vorbeigekommen: drei Seiten waren ab 1536 px
 * Fensterbreite 1400 px breit, obwohl `max-w-sm`, `max-w-3xl` und `max-w-5xl`
 * auf demselben Element standen. Der Fehler war nicht zu sehen, weil nichts
 * falsch aussah - es war nur alles zu breit.
 *
 * Deshalb wird hier geprüft, was auf oberster Ebene stehen darf. Was eine Klasse
 * gestalten will, gehört in `@layer` oder in ein `@utility`.
 */

const CSS = readFileSync(fileURLToPath(new URL('./app.css', import.meta.url)), 'utf8');

/**
 * Selektoren, die auf oberster Ebene erlaubt sind - keiner davon ist eine Klasse,
 * und keiner gestaltet etwas: sie setzen ausschliesslich Custom Properties.
 *
 * Als Muster und nicht als Zeichenketten, weil der Leser unten Anführungszeichen
 * leert, bevor er Klammern zählt - `[data-accent='blau']` kommt hier also als
 * `[data-accent='']` an.
 */
const ALLOWED_SELECTORS = [
  /^:root$/,
  /^\.dark$/,
  /^(\.dark)?\[data-accent='[a-z]*'\]$/,
  // Kräftigere Ränder, wenn im hellen Modus das Hintergrundbild durch die Flächen scheint.
  /^\.translucent:not\(\.dark\)$/
];

function istErlaubt(selector: string): boolean {
  return ALLOWED_SELECTORS.some((muster) => muster.test(selector));
}

/**
 * At-Regeln, die auf oberster Ebene stehen dürfen.
 *
 * `@media` fehlt hier mit Absicht, und das ist der eigentliche Zahn dieses
 * Tests: der ursprüngliche Fehler war eine `.container`-Regel *in* einem
 * `@media`-Block. Eine Prüfung, die nur die oberste Ebene nach Klassen
 * durchsieht, läuft daran vorbei - also wird der Block selbst abgelehnt.
 * Breitenabhängiges gehört in `@layer` oder in ein `@utility`, wo die Kaskade
 * gilt wie überall sonst.
 */
const ALLOWED_AT_RULES = ['@import', '@theme', '@layer', '@utility', '@custom-variant'];

function istErlaubteAtRegel(opener: string): boolean {
  const name = opener.split(/[\s({]/, 1)[0];
  return ALLOWED_AT_RULES.includes(name);
}

/**
 * Die Blöcke der obersten Ebene, als `{ opener, body }`.
 *
 * Ein eigener Zähler statt einer Regex: verschachtelte Klammern - `@theme inline`
 * enthält `calc()`, `@layer base` enthält Regeln - machen jede Regex hier falsch.
 * Kommentare und Zeichenketten fallen vorher weg, damit eine `{` darin nicht
 * zählt.
 */
function topLevelBlocks(css: string): { opener: string; body: string }[] {
  const clean = css
    .replace(/\/\*[\s\S]*?\*\//g, '')
    .replace(/'[^'\n]*'/g, "''")
    .replace(/"[^"\n]*"/g, '""');

  const blocks: { opener: string; body: string }[] = [];
  let depth = 0;
  let start = 0;
  let openerStart = 0;

  for (let index = 0; index < clean.length; index += 1) {
    const char = clean[index];
    if (char === '{') {
      if (depth === 0) {
        openerStart = start;
        start = index + 1;
      }
      depth += 1;
    } else if (char === '}') {
      depth -= 1;
      if (depth === 0) {
        blocks.push({
          opener: clean.slice(openerStart, start - 1).trim(),
          body: clean.slice(start, index)
        });
        start = index + 1;
      }
    } else if (depth === 0 && char === ';') {
      // `@import '…';` und andere Anweisungen ohne Körper.
      start = index + 1;
    }
  }

  return blocks;
}

describe('app.css', () => {
  const blocks = topLevelBlocks(CSS);

  it('hat überhaupt Blöcke der obersten Ebene gefunden', () => {
    // Sonst wäre jeder Test unten grün, weil er über eine leere Liste läuft.
    expect(blocks.length).toBeGreaterThan(10);
  });

  it('enthält auf oberster Ebene nur erlaubte At-Regeln und Selektoren', () => {
    const verboten = blocks
      .map((block) => block.opener)
      .filter((opener) =>
        opener.startsWith('@') ? !istErlaubteAtRegel(opener) : !istErlaubt(opener)
      );

    expect(verboten).toEqual([]);
  });

  it('gestaltet keine Klasse ausserhalb von @layer und @utility', () => {
    // Der konkrete Rückfall: eine Regel auf `.container`, `.card`, `.btn` …
    // direkt in der Datei. Die Akzent-Blöcke oben setzen nur Variablen und
    // sind deshalb namentlich erlaubt.
    const klassenregeln = blocks
      .map((block) => block.opener)
      .filter((opener) => /(^|[\s,>+~])\.[a-zA-Z]/.test(opener))
      .filter((opener) => !istErlaubt(opener));

    expect(klassenregeln).toEqual([]);
  });

  it('deckelt die Seitenbreite als @utility, nicht über .container', () => {
    expect(CSS).toContain('@utility page-shell');
    expect(CSS).not.toMatch(/^\s*\.container\s*\{/m);
  });
});

/**
 * Jede wählbare Akzentfarbe hat ihre eigene Regel - auch Blau, der Standard aus `:root`.
 * Fehlte sie, zeigte der Farbpunkt „Blau“ in Einstellungen → Darstellung die gerade gewählte
 * Farbe, weil `data-accent='blau'` am Punkt nichts setzte und er sie von `<html>` erbte.
 */
describe('Akzentfarben', () => {
  const ACCENT_TS = readFileSync(fileURLToPath(new URL('../../frontend/design/accent.ts', import.meta.url)), 'utf8');
  const ids = [...ACCENT_TS.matchAll(/\{ id: '([a-z]+)'/g)].map((m) => m[1]);

  it('liest die Liste aus accent.ts', () => {
    expect(ids).toContain('blau');
  });

  it.each(ids)('hat eine Regel für %s, hell und dunkel', (id) => {
    expect(CSS).toContain(`\n[data-accent='${id}'] {`);
    expect(CSS).toContain(`\n.dark[data-accent='${id}'] {`);
  });
});
