/**
 * Das Design aus dem Produkt - welche Gestaltung die App trägt (Core 1.3.12, `docs/roadmap/v1-3-12/design-pakete.md`).
 *
 * Ein Design-Paket ist ein Ordner mit `design.json` und Bausteinen: `app.css`, `ui/<name>/`, `Hint.svelte` …
 * Das Produkt nennt sein Design in `product.json` (`"design": "<name>"`); gesucht wird es erst in
 * `products/<produkt>/designs/<name>/`, dann in `core/designs/<name>/`. Ein Design baut auf einem anderen auf
 * (`"extends"`, ohne Angabe `standard`) und liefert nur, was anders aussehen soll - die **Kette** endet immer bei
 * `core/designs/standard/`.
 *
 * Core und Module importieren Gestaltung über `#design/<pfad>`. Dieses Plugin löst den Pfad entlang der Kette auf:
 * bei `ui/<name>/…` gewinnt das erste Design, das den ganzen Ordner `ui/<name>/` hat (seine Dateien laden einander
 * relativ, eine einzelne ersetzte Datei würde still nicht wirken), sonst das erste, das die Datei hat.
 * `package.json` zeigt `#design/*` auf `standard` - dagegen prüfen TypeScript und `svelte-check`.
 *
 * Die alten Pfade (`#core/design/ui/…`, `#core/design/Hint.svelte` …, `#core/shell/PageShell.svelte`) gelten bis
 * Core 1.3.13 weiter und gehen denselben Weg.
 */

import { existsSync, readFileSync, statSync } from 'node:fs';
import { join, relative, resolve } from 'node:path';
import { productFolder } from './brand.mjs';

export const BASE = 'standard';
const NAME = /^[a-z0-9][a-z0-9-]*$/;

/** Einzeldateien im Wurzelordner eines Designs, die früher unter `#core/design/` lagen. */
const MOVED_FILES = ['app.css', 'Hint.svelte', 'InfoHint.svelte', 'PillButton.svelte', 'SelectionPill.svelte', 'AppTile.svelte'];

/**
 * Der Pfad im Design zu einem Import - `null`, wenn der Import kein Design meint.
 * Neben `#design/…` die alten Pfade, die bis 1.3.13 umgeleitet werden.
 *
 * @param {string} id ohne Anhang (`?inline`)
 */
export function designSubpath(id) {
  if (id.startsWith('#design/')) return id.slice('#design/'.length);
  if (id.startsWith('#core/design/ui/')) {
    const rest = id.slice('#core/design/'.length);
    return rest.startsWith('ui/sonner/') ? null : rest;
  }
  for (const file of MOVED_FILES) if (id === `#core/design/${file}`) return file;
  if (id === '#core/shell/PageShell.svelte') return 'PageShell.svelte';
  return null;
}

/** @param {string} dir */
function readManifest(dir) {
  const file = join(dir, 'design.json');
  /** @type {{ name?: unknown, label?: unknown, extends?: unknown }} */
  let manifest;
  try {
    manifest = JSON.parse(readFileSync(file, 'utf8'));
  } catch (error) {
    throw new Error(`Design: ${file} fehlt oder ist kein gültiges JSON (${/** @type {Error} */ (error).message})`);
  }
  const name = dir.split(/[\\/]/).pop();
  if (manifest.name !== name) throw new Error(`Design: "name" in ${file} muss "${name}" sein`);
  if (manifest.extends !== undefined && (typeof manifest.extends !== 'string' || !NAME.test(manifest.extends))) {
    throw new Error(`Design: "extends" in ${file} muss der Name eines Designs sein`);
  }
  return manifest;
}

/**
 * Der Ordner eines Designs - erst im Produkt, dann im Core.
 *
 * @param {string} root
 * @param {string} product
 * @param {string} name
 */
function findDesign(root, product, name) {
  if (!NAME.test(name)) throw new Error(`Design: "${name}" ist kein gültiger Name (a-z, 0-9, -)`);
  const candidates = [product ? resolve(root, 'products', product, 'designs', name) : '', resolve(root, 'core', 'designs', name)];
  for (const dir of candidates) if (dir && existsSync(join(dir, 'design.json'))) return dir;
  throw new Error(`Design: "${name}" gibt es weder in products/${product || '…'}/designs/ noch in core/designs/`);
}

/** Das Design, das das Produkt nennt - ohne Angabe `standard`. @param {string} root @param {string} product */
export function productDesign(root, product) {
  if (!product) return BASE;
  const file = resolve(root, 'products', product, 'product.json');
  if (!existsSync(file)) return BASE;
  const declared = JSON.parse(readFileSync(file, 'utf8')).design;
  if (declared === undefined) return BASE;
  if (typeof declared !== 'string') throw new Error(`Produkt: "design" in products/${product}/product.json muss ein Name sein`);
  return declared;
}

/**
 * Die Ordner der Kette, das gewählte Design zuerst, `core/designs/standard` zuletzt.
 *
 * @param {string} root
 * @param {string} product Ordner unter `products/` (leer: keines)
 * @param {string} [name] das Design - ohne Angabe das des Produkts
 * @returns {string[]}
 */
export function designChain(root, product, name = productDesign(root, product)) {
  /** @type {string[]} */
  const chain = [];
  /** @type {string | undefined} */
  let current = name;
  while (current !== undefined) {
    const dir = findDesign(root, product, current);
    if (chain.includes(dir)) throw new Error(`Design: Kreis in "extends" (${[...chain, dir].map((d) => relative(root, d)).join(' → ')})`);
    chain.push(dir);
    const manifest = readManifest(dir);
    if (current === BASE) {
      if (manifest.extends !== undefined) throw new Error('Design: standard baut auf nichts auf');
      break;
    }
    current = typeof manifest.extends === 'string' ? manifest.extends : BASE;
  }
  return chain;
}

/** @param {string} path */
const isDir = (path) => existsSync(path) && statSync(path).isDirectory();

/**
 * Die Datei zu einem Pfad im Design, entlang der Kette - `null`, wenn kein Design sie hat.
 *
 * @param {string[]} chain
 * @param {string} subpath etwa `ui/button/index.ts` oder `app.css`
 */
export function resolveDesignFile(chain, subpath) {
  if (subpath.split('/').some((part) => part === '..' || part === '')) return null;
  const parts = subpath.split('/');
  if (parts[0] === 'ui' && parts.length > 2) {
    const unit = join('ui', parts[1]);
    const owner = chain.find((dir) => isDir(join(dir, unit)));
    if (!owner) return null;
    const file = join(owner, subpath);
    return existsSync(file) ? file : null;
  }
  for (const dir of chain) {
    const file = join(dir, subpath);
    if (existsSync(file) && !isDir(file)) return file;
  }
  return null;
}

/**
 * @param {{ design?: string, root?: string }} [options] `design` erzwingt ein Design (vitest: `standard`)
 * @returns {import('vite').Plugin}
 */
export function designPlugin(options = {}) {
  const root = options.root || process.cwd();
  const product = productFolder(root);
  const chain = designChain(root, product, options.design);

  return {
    name: 'modulstack-design',
    // Vor der Auflösung über `package.json` - sonst endete jeder Import bei `standard`.
    enforce: 'pre',
    resolveId(id) {
      const query = id.indexOf('?');
      const bare = query === -1 ? id : id.slice(0, query);
      const subpath = designSubpath(bare);
      if (subpath === null) return null;
      const file = resolveDesignFile(chain, subpath);
      if (!file) throw new Error(`Design: ${bare} gibt es in keinem Design der Kette (${chain.map((d) => relative(root, d)).join(', ')})`);
      return query === -1 ? file : file + id.slice(query);
    },
    configureServer(server) {
      // Welches Design gilt und worauf es aufbaut, steht beim Start fest - ändert es sich, fängt der Server neu an.
      const watched = chain.map((dir) => join(dir, 'design.json'));
      if (product) watched.push(resolve(root, 'products', product, 'product.json'));
      server.watcher.add(watched);
      const restart = (/** @type {string} */ file) => {
        if (watched.includes(file)) void server.restart();
      };
      server.watcher.on('change', restart);
      // Ein Baustein kommt in einem Design dazu oder fällt weg: dann zeigt `#design/…` woanders hin.
      const designs = chain.slice(0, -1);
      const structural = (/** @type {string} */ file) => {
        if (designs.some((dir) => file.startsWith(dir))) void server.restart();
      };
      server.watcher.on('add', structural);
      server.watcher.on('unlink', structural);
      server.watcher.on('addDir', structural);
      server.watcher.on('unlinkDir', structural);
    }
  };
}
