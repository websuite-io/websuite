#!/usr/bin/env node
/**
 * Counts the Tailwind palette colours still written by hand.
 *
 * A class like `bg-orange-50` or `dark:text-green-300` names a colour
 * directly, which means it listens to no design token: changing `--primary`
 * leaves it exactly where it was. That is why the app looks inconsistent, and
 * it is the one part of "unify the design" that can be measured rather than
 * felt.
 *
 * The design packages are exempt - `core/designs/` and `products/*/designs/` are where the
 * tokens are turned into classes, and a few literal values there are the
 * point, not the problem.
 *
 *   node core/tools/palette-audit.mjs            Summe und die schlimmsten Dateien
 *   node core/tools/palette-audit.mjs --detail   dazu jede Fundstelle
 */

import { readdirSync, readFileSync, statSync } from 'node:fs';
import { join, relative } from 'node:path';

const ROOTS = ['src/routes', 'core/frontend', 'modules'];
const EXEMPT = ['core/designs/'];

/** Tailwind's built-in palettes. Anything else is ours. */
const FAMILIES = [
  'slate', 'gray', 'zinc', 'neutral', 'stone',
  'red', 'orange', 'amber', 'yellow', 'lime', 'green', 'emerald', 'teal',
  'cyan', 'sky', 'blue', 'indigo', 'violet', 'purple', 'fuchsia', 'pink', 'rose'
];

// bg-, text-, border-, ring-, from-, to-, via-, decoration-, outline-, shadow-,
// fill-, stroke-, divide-, accent-, caret-, placeholder- plus any modifier
// prefix (dark:, hover:, group-hover:, md: …).
const PATTERN = new RegExp(
  String.raw`(?:^|[\s"'\`{(])` +
    String.raw`(?:[a-z-]+:)*` +
    String.raw`(?:bg|text|border|ring|from|to|via|decoration|outline|shadow|fill|stroke|divide|accent|caret|placeholder)-` +
    `(?:${FAMILIES.join('|')})` +
    String.raw`-\d{2,3}(?:\/\d{1,3})?`,
  'g'
);

function walk(dir, files = []) {
  for (const entry of readdirSync(dir)) {
    const path = join(dir, entry);
    if (statSync(path).isDirectory()) walk(path, files);
    else if (/\.(svelte|ts|js)$/.test(path) && !path.endsWith('.test.ts')) files.push(path);
  }
  return files;
}

const detail = process.argv.includes('--detail');
const hits = [];

for (const root of ROOTS) {
  let files;
  try {
    files = walk(root);
  } catch {
    continue; // ein Ordner, den es (noch) nicht gibt
  }

  for (const file of files) {
    const rel = relative(process.cwd(), file);
    if (EXEMPT.some((prefix) => rel.startsWith(prefix))) continue;

    const lines = readFileSync(file, 'utf8').split('\n');
    lines.forEach((line, index) => {
      for (const match of line.matchAll(PATTERN)) {
        hits.push({ file: rel, line: index + 1, klass: match[0].trim() });
      }
    });
  }
}

const perFile = new Map();
const perFamily = new Map();
for (const hit of hits) {
  perFile.set(hit.file, (perFile.get(hit.file) ?? 0) + 1);
  const family = FAMILIES.find((name) => hit.klass.includes(`-${name}-`));
  if (family) perFamily.set(family, (perFamily.get(family) ?? 0) + 1);
}

if (detail) {
  for (const hit of hits) console.log(`${hit.file}:${hit.line}  ${hit.klass}`);
  console.log('');
}

console.log(`Hartkodierte Palettenfarben: ${hits.length} in ${perFile.size} Dateien\n`);

console.log('Nach Datei:');
for (const [file, count] of [...perFile].sort((a, b) => b[1] - a[1]).slice(0, 12)) {
  console.log(`  ${String(count).padStart(4)}  ${file}`);
}

console.log('\nNach Farbfamilie:');
for (const [family, count] of [...perFamily].sort((a, b) => b[1] - a[1])) {
  console.log(`  ${String(count).padStart(4)}  ${family}`);
}

// Non-zero exit once a budget is set, so this can guard a build later.
const budget = Number(process.env.PALETTE_BUDGET ?? Number.POSITIVE_INFINITY);
if (hits.length > budget) {
  console.error(`\nÜber dem Budget von ${budget}.`);
  process.exit(1);
}
