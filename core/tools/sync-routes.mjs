/**
 * Die Routen der Module nach `src/routes/(module)/` spiegeln.
 *
 * SvelteKit kennt genau einen Routenordner. Damit ein Modul seine Adressen
 * mitbringen kann - und ein installiertes Modul ohne Eingriff in `src/`
 * erreichbar ist -, liegen sie im Modul unter `modules/<name>/routes/` und
 * werden von hier aus kopiert:
 *
 *   modules/scripts/routes/[id]/edit/+page.svelte
 *     → src/routes/(module)/scripts/[id]/edit/+page.svelte   → /scripts/<id>/edit
 *
 * Der Pfad beginnt also immer mit dem Namen des Moduls; ein Modul kann keine
 * fremde Adresse belegen. `(module)` ist eine Routengruppe und taucht in der
 * Adresse nicht auf. Der Zielordner ist erzeugt und steht in `.gitignore` -
 * geändert wird im Modul.
 *
 * Kopiert, nicht verlinkt: Vite löst Symlinks zum echten Pfad auf, und dann
 * stimmten die Routen und die Dateien, die SvelteKit für sie hält, nicht
 * überein. Routendateien importieren deshalb nur über Aliase (`#modules/…`,
 * `#core/…`), nie relativ - geprüft wird das hier. Den Typprüfer lassen wir
 * über die Kopien laufen, nicht über die Quellen (`exclude` in `tsconfig.json`):
 * nur dort findet er die Typen, die SvelteKit für jede Route erzeugt.
 *
 * Aufgerufen vom Vite-Plugin in `vite.config.ts` (beim Start und bei jeder
 * Änderung) und vor `svelte-kit sync` in `npm run check`.
 */
import {
  existsSync,
  mkdirSync,
  readdirSync,
  readFileSync,
  rmdirSync,
  statSync,
  unlinkSync,
  writeFileSync
} from 'node:fs';
import { dirname, join, relative, resolve, sep } from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..', '..');
export const TARGET_DIR = join('src', 'routes', '(module)');

/** Adressen, die der Core selbst bedient - kein Modul darf so heissen. */
export const CORE_ROUTES = new Set(['dashboard', 'settings', 'einrichtung', 'login', 'api', 'admin', 'mcp', 'oauth', 'm', 'daten', 'dev']);

const RELATIVE_IMPORT = /(?:\bfrom\s*|\bimport\s*\(\s*|\bimport\s+)(['"])\.\.?\//;

/** @param {string} dir @returns {Generator<string>} */
function* files(dir) {
  if (!existsSync(dir)) return;
  for (const name of readdirSync(dir)) {
    if (name.startsWith('.')) continue;
    const path = join(dir, name);
    if (statSync(path).isDirectory()) yield* files(path);
    else yield path;
  }
}

/** @param {string} dir */
function emptyDirs(dir) {
  if (!existsSync(dir)) return;
  for (const name of readdirSync(dir)) {
    const path = join(dir, name);
    if (statSync(path).isDirectory()) emptyDirs(path);
  }
  if (readdirSync(dir).length === 0) rmdirSync(dir);
}

/**
 * Spiegeln. Gibt zurück, was sich geändert hat; wirft bei einer Routendatei,
 * die relativ importiert, oder einem Modul, das eine Adresse des Core belegt.
 */
export function syncRoutes(root = ROOT) {
  const target = join(root, TARGET_DIR);
  const wanted = new Map();
  /** Zielpfad → Quelldatei, um doppelte Adressen von Modul und Erweiterung zu melden. */
  const owners = new Map();
  const problems = [];

  const modulesDir = join(root, 'modules');
  for (const name of existsSync(modulesDir) ? readdirSync(modulesDir).sort() : []) {
    // Versteckte Ordner sind keine Module - etwa `.<name>.partial`, in den der
    // Installer entpackt, bevor er den Ordner an seinen Platz schiebt.
    if (name.startsWith('.')) continue;
    // Die Seiten des Moduls und die seiner Erweiterungen - alle unter /<modul>/. Eine
    // Erweiterung nennt ihre Adressen in `extension.ts` (`pages`), damit die Hülle sie sperrt,
    // solange sie aus ist (`modules.activeExtension`).
    const sources = [join(modulesDir, name, 'routes')];
    const extensions = join(modulesDir, name, 'extensions');
    for (const ext of existsSync(extensions) ? readdirSync(extensions).sort() : []) {
      if (!ext.startsWith('.')) sources.push(join(extensions, ext, 'routes'));
    }
    if (!sources.some((dir) => existsSync(dir))) continue;
    if (CORE_ROUTES.has(name)) {
      problems.push(`modules/${name}/routes: /${name} bedient der Core selbst.`);
      continue;
    }
    for (const routes of sources) {
      for (const file of files(routes)) {
        const rel = relative(routes, file);
        const text = readFileSync(file);
        const from = relative(root, file).split(sep).join('/');
        if (/\.(svelte|ts|js)$/.test(file) && RELATIVE_IMPORT.test(text.toString('utf8'))) {
          problems.push(`${from}: Routendateien importieren über #modules/… oder #core/…, nicht relativ – sie werden kopiert.`);
        }
        const to = join(target, name, rel);
        if (owners.has(to)) {
          problems.push(`${from}: dieselbe Adresse hat schon ${owners.get(to)}.`);
          continue;
        }
        owners.set(to, from);
        wanted.set(to, text);
      }
    }
  }

  if (problems.length) throw new Error(`Routen der Module:\n  ${problems.join('\n  ')}`);

  const changed = [];
  for (const [path, text] of wanted) {
    if (existsSync(path) && readFileSync(path).equals(text)) continue;
    mkdirSync(dirname(path), { recursive: true });
    writeFileSync(path, text);
    changed.push(path);
  }
  for (const path of [...files(target)]) {
    if (!wanted.has(path)) {
      unlinkSync(path);
      changed.push(path);
    }
  }
  emptyDirs(target);
  return changed.map((p) => relative(root, p).split(sep).join('/'));
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  try {
    const changed = syncRoutes();
    console.log(
      changed.length
        ? `Routen der Module: ${changed.length} Dateien aktualisiert.`
        : 'Routen der Module: aktuell.'
    );
  } catch (error) {
    console.error(error instanceof Error ? error.message : error);
    process.exit(1);
  }
}
