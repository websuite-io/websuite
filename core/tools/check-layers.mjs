#!/usr/bin/env node
/**
 * Die Abhängigkeitsregeln des White Papers, für das Frontend geprüft.
 *
 *   - Der Core (`core/`) importiert nie aus `modules/` oder `src/`.
 *   - Ein Modul importiert aus dem Core und aus sich selbst - und aus einem
 *     anderen Modul nur dessen `public/`, und nur, wenn es in `depends_on`
 *     seiner `module.json` steht. Aus seinen Erweiterungen importiert es nie.
 *   - Eine Erweiterung (`modules/<modul>/extensions/<name>/`) importiert aus dem Core,
 *     aus sich selbst und aus der `public/`-Schnittstelle ihres Moduls, der Module,
 *     von denen dieses abhängt, und der Module aus ihrem eigenen `depends_on`.
 *   - `src/` ist die Hülle des Produkts und darf alles.
 *   - Core und Module heißen `#core/…` und `#modules/…` (Subpath-Imports in `package.json`,
 *     mit Dateiendung). Die alten Aliase `$core`/`$modules` hat SvelteKit 3 abgekündigt.
 *   - Gestaltung kommt nur über `#design/…` (Design-Pakete, Core 1.3.12): niemand nennt ein Design
 *     (`core/designs/<name>/`, `products/<p>/designs/<name>/`) über seinen Pfad, und die alten Pfade
 *     (`#core/design/ui/…`, `#core/shell/PageShell.svelte` …) sind nur noch Umleitungen für fremde Module.
 *     Ein Design importiert aus sich selbst, über `#design/…`, aus npm und aus `DESIGN_MAY_USE` - nicht
 *     aus `$app/…`, Modulen oder dem übrigen Core. Die Teile zu Lizenz und Edition (`PROTECTED`) laden
 *     nichts aus `#design/…`, damit kein Design sie ersetzt.
 *   - Ein npm-Paket benutzt ein Modul nur, wenn es in `npm_dependencies` seiner
 *     `module.json` steht, eine Erweiterung auch, wenn es in ihrer `extension.json` steht - der Installer prüft an
 *     dieser Liste, ob der Core alles hat, was ein Paket braucht. Ausgenommen
 *     ist, was jede Svelte-Datei ohnehin braucht (`IMPLICIT_PACKAGES`).
 *
 * Keine Ausnahmeliste: eine Regel mit Ausnahmen wird zu einer Liste, die
 * wächst. Was hier scheitert, wird im Code behoben, nicht hier eingetragen.
 *
 * Das Gegenstück für Python ist `core/backend/registry/test_layers.py`.
 */
import { readFileSync, readdirSync, statSync, existsSync } from 'node:fs';
import { dirname, join, relative, resolve, sep } from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..', '..');
const CODE = /\.(ts|js|svelte)$/;
const SPEC = /(?:\bfrom\s*|\bimport\s*\(\s*|\bimport\s+|vi\.mock\(\s*)(['"])([^'"]+)\1/g;

function* walk(dir) {
  if (!existsSync(dir)) return;
  for (const name of readdirSync(dir)) {
    if (name === 'node_modules' || name.startsWith('.')) continue;
    const path = join(dir, name);
    // Fremdcode im Modul (`modules/<name>/server/`) läuft als eigener Dienst,
    // nicht in modulstack.app - für ihn gelten die Schichtregeln nicht.
    if (name === 'server' && dirname(dirname(path)) === join(ROOT, 'modules')) continue;
    if (statSync(path).isDirectory()) yield* walk(path);
    else if (CODE.test(name)) yield path;
  }
}

function manifest(module) {
  const file = join(ROOT, 'modules', module, 'module.json');
  if (!existsSync(file)) return {};
  return JSON.parse(readFileSync(file, 'utf8'));
}

function dependsOn(module) {
  return manifest(module).depends_on ?? [];
}

function extensionManifest(module, extension) {
  const file = join(ROOT, 'modules', module, 'extensions', extension, 'extension.json');
  return existsSync(file) ? JSON.parse(readFileSync(file, 'utf8')) : {};
}

/** Die weiteren Module einer Erweiterung (`depends_on` in ihrer `extension.json`). */
function extensionDependsOn(module, extension) {
  return extensionManifest(module, extension).depends_on ?? [];
}

/** Welche npm-Pakete diese Datei nutzen darf: die ihres Moduls, bei einer Erweiterung auch ihre eigenen. */
function allowedPackages(from) {
  const own = from.extension ? (extensionManifest(from.module, from.extension).npm_dependencies ?? []) : [];
  return [...(manifest(from.module).npm_dependencies ?? []), ...own];
}

/** Was ein Design-Paket vom Core benutzen darf - Dateien, keine Ordner (`docs/roadmap/v1-3-12/design-pakete.md`). */
const DESIGN_MAY_USE = new Set([
  'core/frontend/design/utils.ts',
  'core/frontend/design/color.ts',
  'core/frontend/design/layoutContext.ts',
  'core/frontend/i18n/i18n.svelte.ts'
]);

/** Teile zu Lizenz und Edition, die kein Design ersetzen darf - sie laden nichts aus `#design/…`. */
const PROTECTED = new Set([
  'core/frontend/shell/SetupPendingPanel.svelte',
  'core/frontend/shell/ModuleOffPanel.svelte',
  'core/frontend/shell/EditionNotice.svelte',
  'core/frontend/platform/license/LicenseSettings.svelte',
  'core/frontend/platform/license/LicenseSummary.svelte',
  'core/frontend/platform/license/protected.ts',
  'core/frontend/design/sonner/sonner.svelte',
  'core/frontend/design/sonner/index.ts'
]);

/** Die alten Pfade der Gestaltung - bis Core 1.3.13 umgeleitet (`core/tools/design.mjs`). */
const OLD_DESIGN_PATH = /^#core\/(design\/(ui\/(?!sonner\/)|app\.css$|Hint\.svelte$|InfoHint\.svelte$|PillButton\.svelte$|SelectionPill\.svelte$|AppTile\.svelte$)|shell\/PageShell\.svelte$)/;

/** Was kein Modul eigens angeben muss: Svelte selbst, SvelteKit, die Tests. */
const IMPLICIT_PACKAGES = new Set(['svelte', '@sveltejs/kit', 'vitest']);

/** `@scope/name/sub` → `@scope/name`, `name/sub` → `name`; `null` für Aliase und Node. */
const PACKAGE_SPEC = /^(@[a-z0-9][\w.-]*\/)?[a-z0-9][\w.-]*(\/[\w./-]*)?$/;

function packageOf(spec) {
  if (spec.startsWith('$') || spec.startsWith('#') || spec.startsWith('.') || spec.startsWith('node:')) return null;
  // Was nicht wie ein Paketname aussieht, ist Text, den das Muster in einem
  // Kommentar oder einer Zeichenkette gefunden hat.
  if (!PACKAGE_SPEC.test(spec)) return null;
  const parts = spec.split('/');
  return spec.startsWith('@') ? parts.slice(0, 2).join('/') : parts[0];
}

/** Wohin eine Angabe zeigt, als Pfad relativ zur Wurzel - oder `null` für Pakete. */
function target(spec, file) {
  if (spec.startsWith('#design/')) return 'core/designs/standard/' + spec.slice(8);
  if (spec.startsWith('#core/')) return 'core/frontend/' + spec.slice(6);
  if (spec.startsWith('#modules/')) return 'modules/' + spec.slice(9);
  if (spec.startsWith('.')) return relative(ROOT, resolve(dirname(file), spec)).split(sep).join('/');
  return null;
}

/** `{kind, module, extension}` für einen Pfad relativ zur Wurzel. */
function owner(path) {
  const parts = path.split('/');
  // Ein Design-Paket (`core/designs/<name>/`, `products/<p>/designs/<name>/`) - Gestaltung, kein Core-Code.
  if (parts[0] === 'core' && parts[1] === 'designs' && parts.length > 2) return { kind: 'design', design: `core/${parts[2]}` };
  if (parts[0] === 'products' && parts[2] === 'designs' && parts.length > 3) return { kind: 'design', design: `${parts[1]}/${parts[3]}` };
  // Eine Erweiterung des Core (`core/extensions/<name>/`, `core.<name>`) - kein Core-Code.
  if (parts[0] === 'core' && parts[1] === 'extensions' && parts.length > 2) return { kind: 'coreExtension', extension: parts[2] };
  if (parts[0] === 'core') return { kind: 'core' };
  if (parts[0] === 'modules' && parts[2] === 'extensions' && parts.length > 3) {
    return { kind: 'extension', module: parts[1], extension: parts[3] };
  }
  if (parts[0] === 'modules') return { kind: 'module', module: parts[1] };
  if (parts[0] === 'src') return { kind: 'src' };
  // Eine Erweiterung des Produkts (`products/<p>/extensions/<name>/`, `<p>.<name>`).
  if (parts[0] === 'products' && parts[2] === 'extensions' && parts.length > 3) {
    return { kind: 'productExtension', product: parts[1], extension: parts[3] };
  }
  if (parts[0] === 'products') return { kind: 'products' };
  return { kind: 'other' };
}

function isPublicOf(to, path, module) {
  // `#modules/x/public` ohne Schrägstrich meint den Ordner selbst - also `index.ts`.
  const base = `modules/${module}/public`;
  return to.kind === 'module' && to.module === module && (path === base || path.startsWith(`${base}/`));
}

function designViolation(from, to, path, spec, rel) {
  if (PROTECTED.has(rel) && (to.kind === 'design' || spec.startsWith('#design/'))) {
    return 'Lizenz und Edition bauen auf keinem Baustein aus #design/… auf - Klassen aus platform/license/protected.ts';
  }
  if (from.kind === 'design') {
    if (to.kind === 'design') return spec.startsWith('#design/') || to.design === from.design ? null : 'ein Design lädt ein anderes nur über #design/…';
    if (DESIGN_MAY_USE.has(path)) return null;
    return `ein Design importiert vom Core nur ${[...DESIGN_MAY_USE].join(', ')}`;
  }
  if (to.kind === 'design') return spec.startsWith('#design/') ? null : 'Gestaltung nur über #design/… - nie über den Pfad eines Designs';
  return undefined;
}

function violation(from, to, path) {
  if (from.kind === 'core') {
    if (['module', 'extension', 'src', 'products'].includes(to.kind)) {
      return 'der Core importiert nie aus Modulen, Erweiterungen oder dem Produkt';
    }
    if (to.kind === 'coreExtension') return 'der Core importiert nie aus seinen Erweiterungen - sie melden sich an (Registry)';
    return null;
  }
  if (from.kind === 'coreExtension') {
    if (to.kind === 'core' || to.kind === 'other') return null;
    if (to.kind === 'coreExtension' && to.extension === from.extension) return null;
    return 'eine Erweiterung des Core importiert nur aus dem Core und aus sich selbst';
  }
  if (from.kind === 'productExtension') {
    if (to.kind === 'core' || to.kind === 'other') return null;
    if (to.kind === 'productExtension' && to.product === from.product && to.extension === from.extension) return null;
    if (to.kind === 'module') return isPublicOf(to, path, to.module) ? null : `nur modules/${to.module}/public/ ist öffentlich`;
    return 'eine Erweiterung des Produkts importiert nur aus dem Core, aus sich selbst und aus public/ der Module';
  }
  if (to.kind === 'productExtension') return 'nur das Produkt selbst kennt seine Erweiterungen - niemand importiert aus ihnen';
  if (to.kind === 'coreExtension') return 'Module und ihre Erweiterungen importieren nie aus Erweiterungen des Core';
  if (from.kind === 'module') {
    if (to.kind === 'core' || to.kind === 'other') return null;
    if (to.kind === 'module' && to.module === from.module) return null;
    if (to.kind === 'module') {
      if (!dependsOn(from.module).includes(to.module)) {
        return `${to.module} steht nicht in depends_on von modules/${from.module}/module.json`;
      }
      return isPublicOf(to, path, to.module) ? null : `nur modules/${to.module}/public/ ist öffentlich`;
    }
    if (to.kind === 'extension') return 'ein Modul importiert nie aus Erweiterungen';
    return 'ein Modul importiert nie aus dem Produkt';
  }
  if (from.kind === 'extension') {
    if (to.kind === 'core' || to.kind === 'other') return null;
    if (to.kind === 'extension' && to.module === from.module && to.extension === from.extension) return null;
    if (to.kind === 'module') {
      const allowed = [from.module, ...dependsOn(from.module), ...extensionDependsOn(from.module, from.extension)];
      if (!allowed.includes(to.module)) {
        return `${to.module} ist weder das Modul dieser Erweiterung noch eine Abhängigkeit (depends_on von Modul oder Erweiterung)`;
      }
      return isPublicOf(to, path, to.module) ? null : `nur modules/${to.module}/public/ ist öffentlich`;
    }
    return 'eine Erweiterung importiert nie aus anderen Erweiterungen oder dem Produkt';
  }
  return null;
}

const problems = [];
let checked = 0;
for (const top of ['core', 'modules', 'products']) {
  for (const file of walk(join(ROOT, top))) {
    const rel = relative(ROOT, file).split(sep).join('/');
    const from = owner(rel);
    const text = readFileSync(file, 'utf8');
    for (const match of text.matchAll(SPEC)) {
      if (OLD_DESIGN_PATH.test(match[2])) {
        const line = text.slice(0, match.index).split('\n').length;
        problems.push(`${rel}:${line}  ${match[2]}\n    → alter Pfad - #design/… (bis 1.3.13 nur noch umgeleitet)`);
        continue;
      }
      if (from.kind === 'design' && /^(\$app|#modules)(\/|$)/.test(match[2])) {
        const line = text.slice(0, match.index).split('\n').length;
        problems.push(`${rel}:${line}  ${match[2]}\n    → ein Design importiert nie aus $app/… oder Modulen`);
        continue;
      }
      if (/^\$(core|modules)(\/|$)/.test(match[2])) {
        const line = text.slice(0, match.index).split('\n').length;
        problems.push(`${rel}:${line}  ${match[2]}\n    → veralteter Alias - #core/… bzw. #modules/… mit Dateiendung`);
        continue;
      }
      const path = target(match[2], file);
      if (!path) {
        const pkg = packageOf(match[2]);
        if (pkg && from.module && !IMPLICIT_PACKAGES.has(pkg)) {
          checked++;
          if (!allowedPackages(from).includes(pkg)) {
            const line = text.slice(0, match.index).split('\n').length;
            const where = from.extension
              ? `modules/${from.module}/module.json oder extensions/${from.extension}/extension.json`
              : `modules/${from.module}/module.json`;
            problems.push(`${rel}:${line}  ${match[2]}\n    → ${pkg} steht nicht in npm_dependencies von ${where}`);
          }
        }
        continue;
      }
      checked++;
      const to = owner(path);
      const designReason = designViolation(from, to, path, match[2], rel);
      const reason = designReason !== undefined ? designReason : violation(from, to, path);
      if (reason) {
        const line = text.slice(0, match.index).split('\n').length;
        problems.push(`${rel}:${line}  ${match[2]}\n    → ${reason}`);
      }
    }
  }
}

if (problems.length) {
  console.error(`Schichtregeln verletzt (${problems.length}):\n\n${problems.join('\n')}`);
  process.exit(1);
}
console.log(`Schichtregeln eingehalten: ${checked} Importe in core/ und modules/ geprüft.`);
