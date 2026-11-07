/**
 * Ein Community-Paket bauen: `npm run module:package -- <ordner|name> [--katalog <pfad>] [--url <adresse>]
 * [--sign] [--changes "…"]`.
 *
 * Seit Core 1.3.9 (ein Repository) reisen die Module der WebSuite mit ihrem Release - sie werden nicht
 * einzeln veröffentlicht (`npm run module:release` und die Modul-Repositories sind entfallen). Dieses
 * Werkzeug ist für alles andere: ein Kunden- oder Community-Modul in einem eigenen Ordner oder
 * Repository. Es nimmt nichts über ein Repository an und ruft weder git noch Forgejo.
 *
 * 1. **Paket** wie `npm run pack` (`dist/<name>-<version>.zip`), mit SHA-256 und Inhaltsprüfsumme.
 * 2. Mit `--sign`: eine SSH-Signatur über die Inhaltsliste nach `<ordner>/.websuite/paket.sig`
 *    (Zweck `modulstack-paket`, Schlüssel aus `MODULSTACK_SIGNING_KEY`). Für eine Git-Quelle, die
 *    eine Signatur verlangt: die Datei committen, dann taggen - sie liegt außerhalb des Pakets und
 *    ändert die Inhaltsliste nicht.
 * 3. Mit `--katalog <pfad>`: die Version in eine `katalog.json` eintragen (`--url`, sonst liegt das
 *    Paket daneben, mit relativer Adresse); mit `--sign` auch den Katalog signieren.
 */
import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { copyFileSync, existsSync, mkdirSync, readFileSync, readdirSync, rmSync, statSync, writeFileSync } from 'node:fs';
import { basename, dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { packFolder } from './pack-module.mjs';
import { signCatalog, signingKey } from './sign-catalog.mjs';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..', '..');
/** Zweck der Signatur eines Pakets - wie `PACKAGE_NAMESPACE` im Store. */
export const PACKAGE_NAMESPACE = 'modulstack-paket';
export const SIGNATURE_PATH = '.websuite/paket.sig';

/**
 * @param {string[]} argv
 * @returns {{ target: string, katalog: string | null, url: string, sign: boolean, changes: string }}
 */
export function parseArgs(argv) {
  /** @type {{ target: string, katalog: string | null, url: string, sign: boolean, changes: string }} */
  const args = { target: '', katalog: null, url: '', sign: false, changes: '' };
  for (let i = 0; i < argv.length; i++) {
    const arg = argv[i];
    if (arg === '--sign') args.sign = true;
    else if (arg === '--katalog') args.katalog = argv[++i] ?? '';
    else if (arg === '--url') args.url = argv[++i] ?? '';
    else if (arg === '--changes') args.changes = argv[++i] ?? '';
    else if (arg === '--push' || arg === 'beta' || arg === 'alpha' || arg === 'stable') {
      throw new Error(`${arg}: Module der WebSuite werden nicht mehr einzeln veröffentlicht (Core 1.3.9) - sie kommen mit npm run release.`);
    } else if (arg.startsWith('--')) throw new Error(`Unbekannte Option: ${arg}`);
    else if (args.target) throw new Error('Nur ein Modul je Aufruf.');
    else args.target = arg;
  }
  if (!args.target) throw new Error('Aufruf: npm run module:package -- <ordner|name> [--katalog <pfad>] [--url <adresse>] [--sign] [--changes "…"]');
  if (args.katalog === '') throw new Error('--katalog braucht einen Pfad.');
  if (args.url && !args.url.startsWith('https://')) throw new Error('--url nur mit https://');
  return args;
}

/**
 * Der Ordner: ein Pfad (`../kunde_mueller`) oder ein Name unter `modules/`.
 *
 * @param {string} target
 * @param {string} [root]
 */
export function folderOf(target, root = ROOT) {
  const asPath = resolve(target);
  if (existsSync(join(asPath, 'module.json'))) return asPath;
  const inTree = join(root, 'modules', target);
  if (/^[a-z][a-z0-9_]*$/.test(target) && existsSync(join(inTree, 'module.json'))) return inTree;
  if (existsSync(join(asPath, 'extension.json'))) {
    throw new Error('Eine Erweiterung kommt mit ihrem Modul - ein eigenes Paket bekommt nur ein Modul (eigene Erweiterungen: ein Modul mit depends_on).');
  }
  throw new Error(`${target}: kein Modulordner mit module.json.`);
}

/**
 * Die Module, die ein Produkt in diesem Baum ausliefert - sie reisen mit dem Release.
 *
 * @param {string} [root]
 * @returns {Set<string>}
 */
export function shippedModules(root = ROOT) {
  const out = new Set();
  const products = join(root, 'products');
  if (!existsSync(products)) return out;
  for (const name of readdirSync(products)) {
    const file = join(products, name, 'product.json');
    if (!existsSync(file) || !statSync(file).isFile()) continue;
    for (const m of JSON.parse(readFileSync(file, 'utf8')).modules ?? []) out.add(m);
  }
  return out;
}

/**
 * `0.7.0-beta.2` → Zahlen zum Sortieren, wie `version_key` im Core: Alpha < Beta < Release.
 *
 * @param {string} version
 */
export function versionKey(version) {
  const match = version.match(/^(\d+)\.(\d+)\.(\d+)(?:-(alpha|beta)\.(\d+))?$/);
  if (!match) throw new Error(`Keine Version der Form 1.2.3 (oder 1.2.3-beta.4): ${version}`);
  const [, x, y, z, stage, n] = match;
  return [Number(x), Number(y), Number(z), ['alpha', 'beta', undefined].indexOf(stage), Number(n ?? 0)];
}

/** @param {string} a @param {string} b */
function compareVersions(a, b) {
  const pa = versionKey(a);
  const pb = versionKey(b);
  for (let i = 0; i < pa.length; i++) {
    const d = pa[i] - pb[i];
    if (d) return d;
  }
  return 0;
}

/**
 * Die Namen der Erweiterungen eines Modulordners - aus `extensions/<name>/extension.json`.
 *
 * @param {string} folder
 * @returns {string[]}
 */
export function extensionLabels(folder) {
  const dir = join(folder, 'extensions');
  if (!existsSync(dir)) return [];
  return readdirSync(dir)
    .filter((name) => existsSync(join(dir, name, 'extension.json')))
    .sort()
    .map((name) => {
      const data = JSON.parse(readFileSync(join(dir, name, 'extension.json'), 'utf8'));
      return String(data.label || data.name || name);
    });
}

/**
 * Eine Version in den Katalog eintragen; fehlt das Paket, entsteht es aus `module.json`. Dieselbe
 * Version wird ersetzt, die neueste steht oben.
 *
 * @param {any} katalog
 * @param {any} manifest - `module.json`
 * @param {{ url: string, sha256: string, changes?: string, version?: string, stage?: string, tested_core?: string }} release
 * @param {string[]} [extensions] - die Namen der Erweiterungen, die das Paket mitbringt
 */
export function upsertVersion(katalog, manifest, release, extensions) {
  const result = katalog ?? { catalog: 1, channel: 'community', packages: [] };
  if (result.catalog !== 1) throw new Error(`Unbekanntes Katalogformat: ${result.catalog}`);
  result.packages ??= [];
  let pkg = result.packages.find((/** @type {any} */ p) => p.kind === 'module' && p.name === manifest.name);
  if (!pkg) {
    pkg = { kind: 'module', name: manifest.name, label: manifest.label ?? manifest.name, summary: manifest.description ?? '', versions: [] };
    result.packages.push(pkg);
  }
  if (manifest.label_en) pkg.label_en = manifest.label_en;
  if (manifest.description_en) pkg.summary_en = manifest.description_en;
  if (extensions) pkg.extensions = extensions;
  const entry = {
    version: release.version ?? manifest.version,
    stage: release.stage ?? (['beta', 'alpha'].includes(manifest.stage) ? manifest.stage : 'release'),
    requires_core: manifest.requires_core ?? '',
    ...(release.tested_core ? { tested_core: release.tested_core } : {}),
    depends_on: manifest.depends_on ?? [],
    permissions: manifest.permissions ?? [],
    url: release.url,
    sha256: release.sha256,
    changes: release.changes ?? ''
  };
  pkg.versions = [...(pkg.versions ?? []).filter((/** @type {any} */ v) => v.version !== entry.version), entry].sort(
    (/** @type {any} */ a, /** @type {any} */ b) => compareVersions(b.version, a.version)
  );
  return result;
}

/**
 * Die Inhaltsliste signieren und als `.websuite/paket.sig` in den Ordner legen.
 *
 * @param {string} folder
 * @param {Buffer} manifest
 * @param {string} [key]
 */
export function signPackage(folder, manifest, key = signingKey()) {
  if (!existsSync(key)) throw new Error(`Kein Schlüssel zum Signieren: ${key} (MODULSTACK_SIGNING_KEY)`);
  const dir = join(folder, '.websuite');
  mkdirSync(dir, { recursive: true });
  const list = join(dir, 'paket.inhalt');
  writeFileSync(list, manifest);
  const sig = `${list}.sig`;
  rmSync(sig, { force: true });
  try {
    execFileSync('ssh-keygen', ['-q', '-Y', 'sign', '-f', key, '-n', PACKAGE_NAMESPACE, list], { stdio: ['ignore', 'ignore', 'pipe'] });
    const target = join(folder, SIGNATURE_PATH);
    rmSync(target, { force: true });
    copyFileSync(sig, target);
    return target;
  } finally {
    rmSync(list, { force: true });
    rmSync(sig, { force: true });
  }
}

/** @param {ReturnType<typeof parseArgs>} args */
export async function buildPackage(args, log = console.log, root = ROOT) {
  const folder = folderOf(args.target, root);
  const manifest = JSON.parse(readFileSync(join(folder, 'module.json'), 'utf8'));
  if (folder === join(root, 'modules', manifest.name) && shippedModules(root).has(manifest.name)) {
    throw new Error(`${manifest.name} gehört zur WebSuite und reist mit ihrem Release (npm run release) - kein eigenes Paket.`);
  }
  const zipPath = join(root, 'dist', `${manifest.name}-${manifest.version}.zip`);
  const pack = await packFolder(folder, zipPath);
  const sha256 = createHash('sha256').update(pack.content).digest('hex');
  const digest = createHash('sha256').update(pack.manifest).digest('hex');
  log(`Paket: ${zipPath} (${pack.files} Dateien)\n  sha256      ${sha256}\n  Inhalt      ${digest}`);
  if (args.sign) log(`Signatur: ${signPackage(folder, pack.manifest)} - committen, dann den Tag v${manifest.version} setzen.`);
  if (args.katalog) {
    const katalogPath = resolve(args.katalog);
    const before = existsSync(katalogPath) ? JSON.parse(readFileSync(katalogPath, 'utf8')) : null;
    const url = args.url || basename(zipPath);
    const after = upsertVersion(before, manifest, { url, sha256, changes: args.changes }, extensionLabels(folder));
    if (!args.url) copyFileSync(zipPath, join(dirname(katalogPath), url));
    writeFileSync(katalogPath, JSON.stringify(after, null, 2) + '\n');
    log(`Katalog: ${katalogPath} - ${manifest.name} ${manifest.version} → ${url}`);
    if (args.sign) log(`Katalog signiert: ${signCatalog(katalogPath)}`);
  }
  return { name: manifest.name, version: manifest.version, sha256, digest, path: zipPath };
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  try {
    await buildPackage(parseArgs(process.argv.slice(2)));
  } catch (error) {
    console.error(error instanceof Error ? error.message : error);
    process.exit(1);
  }
}
