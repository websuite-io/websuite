/**
 * Ein Modul als Paket packen: `npm run pack -- <name>` → `dist/<name>-<version>.zip`.
 *
 * Das Paket ist der Inhalt von `modules/<name>/` - `module.json` an der Wurzel,
 * daneben `backend/`, `frontend/`, `routes/` und was das Modul sonst
 * mitbringt. Installiert wird es unter Einstellungen → Module; geprüft wird es
 * dort von `core/backend/installer/manifest.py`.
 *
 * Die Erweiterungen des Moduls (`extensions/`) kommen mit: Funktionen sind Erweiterungen, und
 * wer das Modul installiert, schaltet sie in dessen Einstellungen (`docs/konzept/erweiterungen.md`).
 *
 * Nicht hinein kommt, was beim Bauen oder Ausführen entsteht: `__pycache__`,
 * `*.pyc`, `node_modules`, versteckte Dateien.
 */
import { createHash } from 'node:crypto';
import { existsSync, mkdirSync, readdirSync, readFileSync, statSync, writeFileSync } from 'node:fs';
import { dirname, join, relative, resolve, sep } from 'node:path';
import { fileURLToPath } from 'node:url';
import JSZip from 'jszip';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..', '..');
const SKIP_DIRS = new Set(['__pycache__', 'node_modules']);

/**
 * @param {string} dir
 * @param {boolean} [top] - der Modulordner selbst: dort bleibt `server/` draussen
 * @returns {Generator<string>}
 */
function* files(dir, top = false) {
  for (const name of readdirSync(dir).sort()) {
    if (name.startsWith('.') || SKIP_DIRS.has(name)) continue;
    // Fremdcode im Modul läuft als eigener Dienst mit eigenem Paket - er gehört
    // nicht in das Paket, das der Installer von modulstack.app einspielt.
    if (top && name === 'server') continue;
    const path = join(dir, name);
    if (statSync(path).isDirectory()) yield* files(path);
    else if (!name.endsWith('.pyc')) yield path;
  }
}

/**
 * Die Dateien eines Ordners, wie sie ins Paket kommen - als Pfade im Paket (`backend/apps.py`).
 *
 * @param {string} folder
 * @returns {{ inside: string, path: string }[]}
 */
export function packageFiles(folder) {
  return [...files(folder, true)].map((path) => ({ inside: relative(folder, path).split(sep).join('/'), path }));
}

/**
 * Die Inhaltsliste eines Pakets: je Datei `<sha256>  <pfad>`, sortiert nach den Bytes des Pfads.
 * Gleich für jedes Archiv mit denselben Dateien - dieselbe Rechnung macht der Store
 * (`modules/store/backend/sources.py`, `content_manifest`); signiert wird diese Liste.
 *
 * @param {{ inside: string, content: Buffer }[]} entries
 * @returns {Buffer}
 */
export function contentManifest(entries) {
  const sorted = [...entries].sort((a, b) => Buffer.compare(Buffer.from(a.inside), Buffer.from(b.inside)));
  return Buffer.from(sorted.map((e) => `${createHash('sha256').update(e.content).digest('hex')}  ${e.inside}\n`).join(''));
}

/**
 * Einen Ordner packen - ein Modul (`module.json`) oder eine Erweiterung (`extension.json`).
 *
 * `manifest`: Felder, die im Paket anders stehen als im Ordner. Der Ordner bleibt, wie er ist.
 *
 * @param {string} folder
 * @param {string} out - Pfad der ZIP-Datei
 * @param {{ manifest?: Record<string, unknown> }} [options]
 * @returns {Promise<{ files: number, content: Buffer, manifest: Buffer, data: Record<string, any> }>}
 */
export async function packFolder(folder, out, options = {}) {
  const manifestName = existsSync(join(folder, 'module.json')) ? 'module.json' : 'extension.json';
  const manifest = join(folder, manifestName);
  if (!existsSync(manifest)) throw new Error(`${manifest} fehlt.`);
  const data = { ...JSON.parse(readFileSync(manifest, 'utf8')), ...(options.manifest ?? {}) };
  const zip = new JSZip();
  /** @type {{ inside: string, content: Buffer }[]} */
  const entries = [];
  for (const { inside, path } of packageFiles(folder)) {
    const content = options.manifest && inside === manifestName ? Buffer.from(JSON.stringify(data, null, 2) + '\n') : readFileSync(path);
    // Feste Zeit und keine Ordnereinträge (JSZip gäbe ihnen die Uhrzeit des
    // Packens): dasselbe Modul ergibt dasselbe Paket, mit derselben SHA-256.
    zip.file(inside, content, { date: new Date('2000-01-01T00:00:00Z'), createFolders: false });
    entries.push({ inside, content });
  }
  mkdirSync(dirname(out), { recursive: true });
  const content = await zip.generateAsync({ type: 'nodebuffer', compression: 'DEFLATE' });
  writeFileSync(out, content);
  return { files: entries.length, content, manifest: contentManifest(entries), data };
}

/**
 * Ein Modul (`crm`) oder eine Erweiterung (`dashboard/zitat`) unter `modules/` packen.
 *
 * @param {string} name
 * @param {string} [root]
 * @param {{ manifest?: Record<string, unknown> }} [options]
 * @returns {Promise<{ path: string, files: number }>}
 */
export async function packModule(name, root = ROOT, options = {}) {
  const [module, extension] = name.split('/');
  const folder = extension
    ? join(root, 'modules', module, 'extensions', extension)
    : join(root, 'modules', module);
  const manifest = join(folder, extension ? 'extension.json' : 'module.json');
  if (!existsSync(manifest)) throw new Error(`${relative(root, manifest)} fehlt.`);
  const { version } = { ...JSON.parse(readFileSync(manifest, 'utf8')), ...(options.manifest ?? {}) };
  const fileName = extension ? `${module}.${extension}` : module;
  const out = join(root, 'dist', `${fileName}-${version}.zip`);
  const { files: count } = await packFolder(folder, out, options);
  return { path: relative(root, out), files: count };
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const name = process.argv[2];
  if (!name) {
    console.error('Aufruf: npm run pack -- <modul>   oder   npm run pack -- <modul>/<erweiterung>');
    process.exit(1);
  }
  try {
    const { path, files: count } = await packModule(name);
    console.log(`${path} (${count} Dateien)`);
  } catch (error) {
    console.error(error instanceof Error ? error.message : error);
    process.exit(1);
  }
}
