import { existsSync, readdirSync, readFileSync, statSync } from 'node:fs';
import { dirname, join, relative, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import { designChain, resolveDesignFile } from '../../tools/design.mjs';
import { ACCENTS } from './accent.ts';
import { COLORS } from './designTokens.ts';

/**
 * Der Vertrag der Design-Pakete (Core 1.3.12, `docs/roadmap/v1-3-12/design-pakete.md`) - für jedes Design unter
 * `core/designs/` und `products/<p>/designs/`, ohne Plugin, über das Dateisystem:
 *
 * - `design.json` ist gültig, die Kette endet bei `standard` ohne Kreis;
 * - jeder Baustein ist auch einer in `standard`, ein ersetzter Ordner `ui/<name>/` hat alle Dateien;
 * - eine ersetzte `index.ts` exportiert dieselben Namen;
 * - die geltende `app.css` setzt jedes Token von `standard` in `:root` und `.dark` und hat die Akzentblöcke;
 * - kein `#design/…` in CSS - Vites CSS-Auflösung kennt das Plugin nicht und fiele still auf `standard` zurück.
 */

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..', '..', '..');
const STANDARD = join(ROOT, 'core', 'designs', 'standard');

/** Was nicht zum Vertrag gehört: Beschreibung, Tests, private Hilfsdateien. */
const notContract = (name: string) => name === 'design.json' || name === '_intern' || name.endsWith('.test.ts') || name.endsWith('.browser.mjs');

function files(dir: string): string[] {
  return readdirSync(dir)
    .filter((n) => !notContract(n))
    .flatMap((n) => (statSync(join(dir, n)).isDirectory() ? files(join(dir, n)).map((f) => `${n}/${f}`) : [n]));
}

/** Alle Designs: `{ dir, product, name }`. */
function designs() {
  const found: { dir: string; product: string; name: string }[] = [];
  for (const name of readdirSync(join(ROOT, 'core', 'designs'))) {
    if (existsSync(join(ROOT, 'core', 'designs', name, 'design.json'))) found.push({ dir: join(ROOT, 'core', 'designs', name), product: '', name });
  }
  for (const product of existsSync(join(ROOT, 'products')) ? readdirSync(join(ROOT, 'products')) : []) {
    const base = join(ROOT, 'products', product, 'designs');
    if (!existsSync(base)) continue;
    for (const name of readdirSync(base)) found.push({ dir: join(base, name), product, name });
  }
  return found;
}

/** Die Namen, die eine `index.ts` exportiert - `export { a, b as c }`, `export const x`, `export type T`. */
function exportNames(text: string): string[] {
  const names = new Set<string>();
  for (const block of text.matchAll(/export\s+(?:type\s+)?\{([^}]*)\}/g)) {
    for (const part of block[1].split(',')) {
      const item = part.replace(/\/\/.*$/gm, '').trim();
      if (!item) continue;
      const alias = item.match(/\bas\s+([\w$]+)$/);
      names.add(alias ? alias[1] : item.replace(/^type\s+/, ''));
    }
  }
  for (const m of text.matchAll(/export\s+(?:declare\s+)?(?:const|let|function|class|type|interface|enum)\s+([\w$]+)/g)) names.add(m[1]);
  if (/export\s+default\b/.test(text)) names.add('default');
  return [...names].sort();
}

/** `app.css` mit allen relativ geladenen Dateien - was am Ende gilt. */
function effectiveCss(file: string, seen = new Set<string>()): string {
  if (seen.has(file)) return '';
  seen.add(file);
  const text = readFileSync(file, 'utf8');
  return text.replace(/@import\s+['"](\.{1,2}\/[^'"]+)['"][^;]*;/g, (_, path) => effectiveCss(resolve(dirname(file), path), seen));
}

/** Die eigenen Eigenschaften in einem Block auf oberster Ebene (`:root {`, `.dark {`). */
function blockProps(css: string, selector: string): Set<string> {
  const props = new Set<string>();
  const opener = new RegExp(`(^|\\n)${selector.replace(/[.[\]]/g, '\\$&')}\\s*\\{`, 'g');
  for (const match of css.matchAll(opener)) {
    let depth = 0;
    let i = (match.index ?? 0) + match[0].length - 1;
    const start = i;
    for (; i < css.length; i++) {
      if (css[i] === '{') depth++;
      else if (css[i] === '}' && --depth === 0) break;
    }
    for (const prop of css.slice(start, i).matchAll(/(--[\w-]+)\s*:/g)) props.add(prop[1]);
  }
  return props;
}

const STANDARD_CSS = effectiveCss(join(STANDARD, 'app.css'));
const STANDARD_ROOT = blockProps(STANDARD_CSS, ':root');
const STANDARD_DARK = blockProps(STANDARD_CSS, '.dark');

describe('standard', () => {
  it('setzt die Tokens, die Einstellungen → Darstellung schreibt', () => {
    for (const spec of COLORS) {
      expect(STANDARD_ROOT, spec.token).toContain(`--${spec.token}`);
      expect(STANDARD_DARK, spec.token).toContain(`--${spec.token}`);
    }
    // Die Formen (`SHAPES`: Rundung, Dichte, Schriftgröße) nicht: `--spacing` bringt Tailwind mit, die übrigen haben
    // ihren Rückfall in `designTokens.ts` (`fallback`).
  });
});

describe.each(designs().map((d) => [relative(ROOT, d.dir), d] as const))('Design %s', (_label, design) => {
  const chain = designChain(ROOT, design.product, design.name);
  const own = files(design.dir);

  it('baut auf standard auf, ohne Kreis', () => {
    expect(chain.at(-1)).toBe(STANDARD);
  });

  it('liefert nur Bausteine, die es in standard gibt', () => {
    for (const file of own) {
      const parts = file.split('/');
      if (parts.length > 1) {
        expect(parts[0], `${file}: Unterordner nur ui/<name>/ oder _intern/`).toBe('ui');
        expect(existsSync(join(STANDARD, 'ui', parts[1])), `${file}: ui/${parts[1]} gibt es in standard nicht`).toBe(true);
      } else {
        expect(existsSync(join(STANDARD, file)), `${file} gibt es in standard nicht`).toBe(true);
      }
    }
  });

  it('ersetzt einen Ordner ui/<name>/ ganz', () => {
    const units = new Set(own.filter((f) => f.startsWith('ui/')).map((f) => f.split('/')[1]));
    for (const unit of units) {
      const theirs = files(join(STANDARD, 'ui', unit));
      const mine = files(join(design.dir, 'ui', unit));
      expect(mine, `ui/${unit}`).toEqual(expect.arrayContaining(theirs));
    }
  });

  it('exportiert in jeder index.ts dieselben Namen wie standard', () => {
    for (const file of own.filter((f) => f.endsWith('index.ts'))) {
      const mine = exportNames(readFileSync(join(design.dir, file), 'utf8'));
      const theirs = exportNames(readFileSync(join(STANDARD, file), 'utf8'));
      expect(mine, file).toEqual(theirs);
    }
  });

  it('setzt in der geltenden app.css jedes Token in :root und .dark und hat die Akzente', () => {
    const file = resolveDesignFile(chain, 'app.css');
    expect(file).toBeTruthy();
    const css = effectiveCss(file!);
    const root = blockProps(css, ':root');
    const dark = blockProps(css, '.dark');
    for (const prop of STANDARD_ROOT) expect(root, prop).toContain(prop);
    for (const prop of STANDARD_DARK) expect(dark, prop).toContain(prop);
    for (const { id } of ACCENTS) {
      expect(css, id).toContain(`[data-accent='${id}']`);
      expect(css, id).toContain(`.dark[data-accent='${id}']`);
    }
  });

  it('lädt in CSS nichts über #design/…', () => {
    for (const file of own.filter((f) => f.endsWith('.css') || f.endsWith('.svelte'))) {
      const text = readFileSync(join(design.dir, file), 'utf8');
      const css = file.endsWith('.css') ? text : [...text.matchAll(/<style[^>]*>([\s\S]*?)<\/style>/g)].map((m) => m[1]).join('\n');
      expect(css, file).not.toMatch(/#design\//);
    }
  });
});
