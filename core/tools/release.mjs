/**
 * Eine Version freigeben: `npm run release -- alpha|beta|business|community|image|core [--push] [--skip-checks] [--security]`
 *
 * `--security` kennzeichnet das Release als **Sicherheitsupdate** (Text „Sicherheitsupdate“ am Release) - daran
 * erkennen Lizenzserver und Produktivserver, ob die Einstellung „Sicherheitsupdates“ oder „Funktionsupdates“
 * gilt (direkt oder über den Testserver).
 * (`docs/roadmap/v1-3/kanaele.md`, vier Stränge seit 7.11.2026).
 *
 * - `alpha`: der Stand von `main` wird `v<version>-alpha.<n+1>` - **rein intern**, die eigenen Server holen
 *   ihn aus dem Repository. Gebaut, geprüft und signiert wie `beta`, aber ohne Bundle und Image. Nur
 *   solange es von der Version noch keine Beta gibt - danach wäre jeder Alpha-Stand älter als die Beta.
 * - `beta`: der Stand von `main` wird `v<version>-beta.<n+1>` (Version aus `core/core.json`).
 *   Prüfungen und Tests laufen, Oberfläche und Doku werden gebaut und als
 *   `websuite-prebuilt.tar.gz` (mit `.sha256`) an das Release gehängt - gebaut wird nie auf
 *   dem Server. Dazu der Code als Bundle (`snapshot/beta`) und das Image
 *   `<privat>/websuite:<version>-beta.N` und `beta` (private Organisation: `MODULSTACK_BUSINESS_OWNER`). Kunden bekommen die Beta nur auf dem
 *   gemeldeten Testserver (Lizenzserver).
 * - `business`: die letzte Beta dieser Version wird ohne Änderung `v<version>`; ihr Paket wird
 *   übernommen, nicht neu gebaut. Dazu das Bundle (`snapshot/business`) und das Image
 *   `<privat>/websuite:<version>` und `latest` - sofort für alle Business-Kunden.
 * - `community`: dieselbe Version `v<version>`, erst wenn sie 14 Tage bei Business ist (Ausnahme nur
 *   das erste öffentliche Release). Mit `--push` kommt der Stand ins öffentliche Repository (`origin`
 *   ohne `-dev`, oder `MODULSTACK_COMMUNITY_REPO`) - als **ein Commit je Release** (Schnappschuss auf
 *   dem vorigen), ohne den Verlauf der Entwicklung; dazu der Tag, das Release mit Paket und das Image
 *   `websuite:<version>` und `latest`, vorher mit Trivy geprüft. Vorher wird der Stand geprüft
 *   (`publicationProblems`, `PRIVATE_MARKERS`). Danach kommt der Core allein dazu (wie `core`).
 * - `image`: holt das Business-Image der neuesten fertigen Version nach (`<privat>/websuite:<version>` und `latest`), wenn
 *   `business` beim Bauen abbrach (etwa Docker ohne Speicher) - Tag und Paket stehen dann schon, ein zweites `business` ginge
 *   nicht. Baut den Code aus dem Commit des Tags, das Rezept (`IMAGE_RECIPE`) aus dem aktuellen Stand - so kommen auch
 *   Sicherheitsupdates des Betriebssystems in das Image einer fertigen Version.
 * - `core`: der Core allein (entschieden 8.11.2026) - der Stand einer Version ohne Module und WebSuite, mit dem
 *   Starter als Produkt (`coreEntries`), ein Commit je Version mit dem Tag. Wie WebSuite in zwei Editionen:
 *   **Business** privat in `<privat>/modulstack` (läuft mit `business` mit), **Community** öffentlich in
 *   `websuite-io/modulstack` (läuft mit `community` mit). Allein: holt beides für die neueste Version nach.
 *
 * Der Stand muss sauber und auf `origin/main` sein. Ohne `--push` ist alles ein Probelauf:
 * gebaut wird (bei `beta`), getaggt, gepusht und hochgeladen nicht. Mit `--push` braucht es
 * `MODULSTACK_FORGEJO_TOKEN` (Forgejo, Recht „repository: Schreiben“).
 */
import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { homedir, tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..', '..');
export const ASSET = 'websuite-prebuilt.tar.gz';
/** Der Code einer Business-Version als Git-Bundle - ein Commit je Version (Schnappschuss auf dem vorigen). */
export const BUNDLE = 'websuite.bundle';
/** Zweck der Signatur von Paket und Bundle (`ssh-keygen -Y`, wie beim Katalog des Store). */
export const RELEASE_NAMESPACE = 'websuite-release';
const ALLOWED_SIGNERS = join(ROOT, 'core', 'keys', 'allowed_signers');
/** Wo die Schnappschüsse für Business hängen (im privaten Entwicklungs-Repository, nie öffentlich). */
export const BUSINESS_SNAPSHOTS = 'snapshot/business';
/** Die Schnappschüsse der Betas - getrennt, damit Business-Server keine Betas im Verlauf haben. */
export const BETA_SNAPSHOTS = 'snapshot/beta';
/**
 * Versionen, die Community am selben Tag wie Business bekommt - einzeln entschieden, nie per Schalter:
 * - `v1.3.2` (8.11.2026, BIT-TAG e.K.): die erste öffentliche Beta von WebSuite mit signierten Releases.
 * - `v1.3.2.1` (12.11.2026): v1.3.2 korrigiert - der Tag v1.3.2 nannte ein privates Repository (PRIVATE_MARKERS) und
 *   konnte deshalb nicht zu Community; dazu die Sicherheitsupdates im Image.
 */
export const COMMUNITY_SAME_DAY = Object.freeze(['v1.3.2', 'v1.3.2.1']);
/** So lange läuft ein Stand bei Business, bevor er zu Community kommt (`docs/roadmap/v1-3/kanaele.md`). */
export const COMMUNITY_DAYS = 14;
/** Der Text, an dem Lizenzserver und Hinweis ein Sicherheitsupdate erkennen (`sicherheit` im Release). */
export const SECURITY_NOTE = 'Sicherheitsupdate';
/** Das Rezept des Images der WebSuite (wie `compose.build.yaml`). */
export const IMAGE_RECIPE = 'products/websuite/docker/Containerfile';

/**
 * `https://host/owner/repo.git` → Basis der API und `owner/repo` (Forgejo).
 *
 * @param {string} url
 */
export function forgejoRepo(url) {
  const { origin, pathname } = new URL(url);
  const path = pathname.replace(/^\/|\.git$|\/$/g, '');
  if (path.split('/').length !== 2) throw new Error(`Kein Forgejo-Repository: ${url}`);
  return { api: `${origin}/api/v1`, path };
}

/**
 * @param {string[]} argv
 * @returns {{ kind: 'alpha' | 'beta' | 'business' | 'community' | 'image' | 'core', push: boolean, skipChecks: boolean, security: boolean }}
 */
export function parseArgs(argv) {
  /** @type {{ kind: any, push: boolean, skipChecks: boolean, security: boolean }} */
  const args = { kind: '', push: false, skipChecks: false, security: false };
  for (const arg of argv) {
    if (arg === '--push') args.push = true;
    else if (arg === '--security') args.security = true;
    else if (arg === '--skip-checks') args.skipChecks = true;
    else if (arg.startsWith('--')) throw new Error(`Unbekannte Option: ${arg}`);
    else if (args.kind) throw new Error('Nur eine Stufe je Aufruf.');
    else if (['alpha', 'beta', 'business', 'community', 'image', 'core'].includes(arg)) args.kind = arg;
    else if (arg === 'stable') throw new Error('`stable` gibt es nicht mehr: erst `business`, 14 Tage später `community`.');
    else throw new Error(`Unbekannte Stufe: ${arg} (alpha, beta, business, community, image oder core)`);
  }
  if (!args.kind) throw new Error('Aufruf: npm run release -- alpha|beta|business|community|image|core [--push] [--skip-checks] [--security]');
  return args;
}

/** @param {string} version @param {string[]} tags @param {'alpha' | 'beta'} [stage] */
function stageNumbers(version, tags, stage = 'beta') {
  const prefix = `v${version}-${stage}.`;
  return tags
    .filter((t) => t.startsWith(prefix) && /^\d+$/.test(t.slice(prefix.length)))
    .map((t) => Number(t.slice(prefix.length)));
}

/**
 * Der nächste Beta-Tag dieser Version - `v1.3.0-beta.18` nach `…beta.17`.
 *
 * @param {string} version
 * @param {string[]} tags
 */
export function nextBetaTag(version, tags) {
  if (tags.includes(`v${version}`)) {
    throw new Error(`v${version} ist schon ein Release - erst die Version in core/core.json erhöhen.`);
  }
  const numbers = stageNumbers(version, tags);
  return `v${version}-beta.${numbers.length ? Math.max(...numbers) + 1 : 1}`;
}

/**
 * Der nächste Alpha-Tag dieser Version - nur solange es von ihr weder Beta noch Release gibt.
 *
 * @param {string} version
 * @param {string[]} tags
 */
export function nextAlphaTag(version, tags) {
  if (tags.includes(`v${version}`) || stageNumbers(version, tags).length) {
    throw new Error(`Von ${version} gibt es schon eine Beta oder ein Release - Alpha-Stände erst mit der nächsten Version in core/core.json.`);
  }
  const numbers = stageNumbers(version, tags, 'alpha');
  return `v${version}-alpha.${numbers.length ? Math.max(...numbers) + 1 : 1}`;
}

/**
 * Welche Beta die fertige Version wird (`business`) - die letzte dieser Version.
 *
 * @param {string} version
 * @param {string[]} tags
 * @returns {{ from: string, tag: string }}
 */
export function stableTags(version, tags) {
  if (tags.includes(`v${version}`)) throw new Error(`v${version} gibt es schon.`);
  const numbers = stageNumbers(version, tags);
  if (!numbers.length) throw new Error(`Keine Beta von ${version} - erst \`npm run release -- beta\`.`);
  return { from: `v${version}-beta.${Math.max(...numbers)}`, tag: `v${version}` };
}

/**
 * Die neueste fertige Version (`v1.3.10` vor `v1.3.9`, `v1.3.2.1` vor `v1.3.2`) - ohne Alpha und Beta, `undefined`
 * ohne eine. Ein Sicherheitsupdate hat eine vierte Stelle (Wartungslinien, Core 1.3.13).
 *
 * @param {string[]} tags
 */
export function newestVersion(tags) {
  const parts = (/** @type {string} */ t) => [...t.slice(1).split('.').map(Number), 0].slice(0, 4);
  return tags.filter((t) => /^v\d+\.\d+\.\d+(\.\d+)?$/.test(t))
    .sort((a, b) => parts(a).reduce((d, n, i) => d || n - parts(b)[i], 0)).at(-1);
}

/**
 * Darf die Version schon zu Community? Erst 14 Tage nach Business - sonst ein Satz mit dem Tag.
 *
 * Einzige Ausnahme (entschieden 7.11.2026): das **erste** öffentliche Release, solange das öffentliche
 * Repository leer ist - der Start der Community-Edition, vor dem es keinen Vorsprung von Business gibt.
 * Ab dem zweiten gilt die Frist; einen Schalter dafür gibt es nicht. Einzeln benannte Versionen stehen in
 * `COMMUNITY_SAME_DAY` - jede mit Datum und Grund, nie per Aufruf.
 *
 * @param {string} from Tag der Version (`v1.3.2`)
 * @param {number} createdMs wann sie für Business getaggt wurde
 * @param {number} nowMs
 * @param {boolean} [first] das öffentliche Repository ist noch leer
 * @returns {boolean} ob die Ausnahme für das erste Release griff
 */
export function communityReady(from, createdMs, nowMs, first = false) {
  const ready = createdMs + COMMUNITY_DAYS * 86_400_000;
  if (first || COMMUNITY_SAME_DAY.includes(from)) return nowMs < ready;
  if (nowMs < ready) {
    const date = new Date(ready).toISOString().slice(0, 10);
    throw new Error(`${from} läuft noch keine ${COMMUNITY_DAYS} Tage bei Business - Community ab ${date}.`);
  }
  return false;
}

/**
 * Das öffentliche Repository zu `origin`: `owner/name-dev` → `owner/name`, oder die Angabe.
 *
 * @param {string} originUrl
 * @param {string} [override] `MODULSTACK_COMMUNITY_REPO`
 */
export function communityRepo(originUrl, override = '') {
  const url = new URL(originUrl.replace(/\/\/[^@/]+@/, '//'));
  if (override) return override;
  const { path } = forgejoRepo(url.toString());
  if (!path.endsWith('-dev')) {
    throw new Error(`origin (${path}) ist nicht das Entwicklungs-Repository (…-dev) - MODULSTACK_COMMUNITY_REPO angeben.`);
  }
  return `${url.origin}/${path.slice(0, -'-dev'.length)}.git`;
}

/** Das Image der öffentlichen Doku-Seiten, neben dem der WebSuite in der öffentlichen Organisation. */
export const DOCS_IMAGE = 'docs';
/** Die veröffentlichte Kopie des Core liegt neben dem öffentlichen Repository der WebSuite. */
export const CORE_REPO_NAME = 'modulstack';
/** Was nur die WebSuite ist - in der Kopie des Core fehlt es. Endet ein Eintrag auf `/`, ist es ein Ordner. */
// `get.sh` installiert die WebSuite (mit Libre Workspace) - ohne Module liefe es ins Leere. Die Rechtstexte der
// WebSuite (`licenses/`, `COPYRIGHT.md` mit der Marke) auch: der Core hat eigene, ohne Marke (`core/legal/`). Und die
// Workflows (`.forgejo/`): die Kopie stellt nur den Code bereit, geprueft wird vor der Freigabe in der Entwicklung.
// `SECURITY.md` der WebSuite nennt ihre Module - der Core hat eine eigene (`core/legal/SECURITY.md`).
export const CORE_LEFT_OUT = ['modules/', 'products/', 'docs/module/', 'docs/websuite/', 'README.md', 'SECURITY.md', 'get.sh', 'licenses/', 'COPYRIGHT.md', '.forgejo/'];
/** Was die Kopie des Core zusätzlich an anderer Stelle bekommt: der Starter als einziges Produkt, README, Mitmachen, Rechtstexte. */
export const CORE_ADDED = {
  'core/starter/': 'products/starter/',
  'core/README.md': 'README.md',
  'core/CONTRIBUTING.md': 'CONTRIBUTING.md',
  'core/legal/COPYRIGHT.md': 'COPYRIGHT.md',
  'core/legal/SECURITY.md': 'SECURITY.md',
  'core/legal/ADDITIONAL-TERMS.md': 'licenses/ADDITIONAL-TERMS.md'
};

/** @param {string} path @param {string} entry */
const under = (path, entry) => (entry.endsWith('/') ? path.startsWith(entry) : path === entry);

/**
 * Die Dateien der Kopie des Core aus denen eines Stands (`git ls-tree -r`): ohne `CORE_LEFT_OUT`, dazu `CORE_ADDED`.
 *
 * @template {{ path: string }} T
 * @param {T[]} entries
 * @returns {T[]}
 */
export function coreEntries(entries) {
  const kept = entries.filter((e) => !CORE_LEFT_OUT.some((x) => under(e.path, x)));
  const added = entries.flatMap((e) => Object.entries(CORE_ADDED)
    .filter(([from]) => under(e.path, from))
    .map(([from, to]) => ({ ...e, path: to + e.path.slice(from.length) })));
  return [...kept, ...added];
}

/**
 * Das Repository des Business-Core: privat in der Organisation der Business-Images (`<privat>/modulstack`), oder die
 * Angabe. Dort liegt der Core einer Version **sofort** - wie Business; öffentlich erst mit Community.
 *
 * @param {string} originUrl
 * @param {string} [override] `MODULSTACK_BUSINESS_CORE_REPO`
 */
export function businessCoreRepo(originUrl, override = '') {
  if (override) return override;
  return `${new URL(originUrl.replace(/\/\/[^@/]+@/, '//')).origin}/${businessOwner()}/${CORE_REPO_NAME}.git`;
}

/**
 * Das öffentliche Repository des Core zu dem der WebSuite: `owner/websuite` → `owner/modulstack`, oder die Angabe.
 *
 * @param {string} communityUrl
 * @param {string} [override] `MODULSTACK_CORE_REPO`
 */
export function coreRepo(communityUrl, override = '') {
  if (override) return override;
  return communityUrl.replace(/[^/]+?(\.git)?$/, `${CORE_REPO_NAME}.git`);
}

/** Steht einer dieser Sätze im Stand, ist er nicht zum Veröffentlichen gedacht. */
// Zusammengesetzt, damit der Satz nicht selbst in diesem Stand steht.
export const PRIVATE_MARKERS = [
  ['Bis dahin ist das Repository', 'nicht öffentlich'].join(' '),
  // Seit 8.11.2026: Pfade vom Mac, private Adresse, Notizen fuer spaeter, Namen privater Repositories.
  ['/Users/', 'dustinludwig'].join(''),
  ['searchtag', 'org'].join('.'),
  ['Vor', 'Veröffentlichung'].join(' '),
  ['OpenMoto', ''].join('/'),
  ['websuite', 'archiv'].join('-')
];

const FORBIDDEN_MESSAGE = /co-authored-by:|generated with \[?claude|noreply@anthropic/i;

/**
 * Was gegen das Veröffentlichen spricht: Vermerke in Commit-Texten, verbotene Dateien.
 *
 * @param {string[]} messages die Texte der neuen öffentlichen Commits
 * @param {string[]} paths Dateien im Stand und in den neuen Commits
 * @param {RegExp} forbidden die Regel des Hakens vor dem Commit (`VERBOTEN`)
 * @param {RegExp} [allowed] seine Ausnahmen (`ERLAUBT`, etwa `.env.example`)
 */
export function publicationProblems(messages, paths, forbidden, allowed = /$^/) {
  const problems = [];
  const marked = messages.filter((m) => FORBIDDEN_MESSAGE.test(m));
  if (marked.length) problems.push(`${marked.length} Commit-Texte mit Vermerk (etwa „${marked[0].split('\n')[0].slice(0, 60)}“)`);
  const local = /(^|\/)(CLAUDE(\.local)?\.md|\.claude\/)/;
  const bad = [...new Set(paths.filter((p) => (forbidden.test(p) && !allowed.test(p)) || local.test(p)))];
  if (bad.length) problems.push(`Dateien, die nicht öffentlich werden dürfen: ${bad.slice(0, 5).join(', ')}`);
  return problems;
}

/**
 * Die vertrauten Schlüssel für Releases: Zeilen in `allowed_signers`, deren `namespaces` den Zweck
 * `websuite-release` nennen. Gibt es eine, muss jedes Release signiert sein.
 *
 * @param {string} text Inhalt von `allowed_signers`
 */
export function releaseSigners(text) {
  return text.split('\n').map((l) => l.trim()).filter((l) => {
    if (!l || l.startsWith('#')) return false;
    // Genau dieser Zweck - `websuite-release-alt` ist ein anderer.
    const namespaces = /namespaces="([^"]*)"/.exec(l)?.[1] ?? '';
    return namespaces.split(',').map((n) => n.trim()).includes(RELEASE_NAMESPACE);
  });
}

/** Der Signierschlüssel des Herstellers - wie beim Katalog (`MODULSTACK_SIGNING_KEY`). */
function signingKey() {
  return process.env.MODULSTACK_SIGNING_KEY?.trim() || join(homedir(), '.ssh', 'modulstack-release');
}

/**
 * Datei signieren (`<datei>.sig`) und gleich gegen `allowed_signers` prüfen - eine Signatur, die der
 * Server ablehnen würde, geht so nie hinaus.
 *
 * @param {string} file @returns {Buffer} die Signatur
 */
export function signRelease(file) {
  const key = signingKey();
  if (!existsSync(key)) throw new Error(`Kein Schlüssel zum Signieren: ${key} (MODULSTACK_SIGNING_KEY)`);
  rmSync(`${file}.sig`, { force: true });
  execFileSync('ssh-keygen', ['-q', '-Y', 'sign', '-f', key, '-n', RELEASE_NAMESPACE, file], { stdio: ['ignore', 'ignore', 'pipe'] });
  /** @type {string[]} */
  let principals = [];
  try {
    principals = execFileSync('ssh-keygen', ['-Y', 'find-principals', '-f', ALLOWED_SIGNERS, '-s', `${file}.sig`],
      { encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'] }).trim().split('\n').filter(Boolean);
  } catch {
    // Kein Schluessel der Liste passt - dann gleich der klare Satz unten.
  }
  const ok = principals.some((p) => {
    try {
      execFileSync('ssh-keygen', ['-Y', 'verify', '-f', ALLOWED_SIGNERS, '-I', p, '-n', RELEASE_NAMESPACE, '-s', `${file}.sig`],
        { input: readFileSync(file), stdio: ['pipe', 'ignore', 'ignore'] });
      return true;
    } catch {
      return false;
    }
  });
  if (!ok) throw new Error(`Die Signatur von ${file} passt zu keinem Schlüssel in core/keys/allowed_signers (Zweck ${RELEASE_NAMESPACE}).`);
  return readFileSync(`${file}.sig`);
}

/** Muss signiert werden? Dann muss der Schlüssel da sein - geprüft, bevor ein Tag gesetzt wird. */
function signingRequired() {
  const required = existsSync(ALLOWED_SIGNERS) && releaseSigners(readFileSync(ALLOWED_SIGNERS, 'utf8')).length > 0;
  // Seit 8.11.2026 ohne Ausnahme: ohne Schluessel fuer Releases (Zweck websuite-release) gibt es keine Freigabe -
  // Server und get.sh pruefen die Signatur, ein unsigniertes Release liesse sich nicht installieren.
  if (!required) {
    throw new Error('In core/keys/allowed_signers steht kein Schlüssel für Releases (namespaces="websuite-release") - ohne Signatur keine Freigabe.');
  }
  if (required && !existsSync(signingKey())) {
    throw new Error(`Releases müssen signiert sein (core/keys/allowed_signers), aber ${signingKey()} fehlt (MODULSTACK_SIGNING_KEY).`);
  }
  return required;
}

/** Die Zeile für `sha256sum -c`. @param {Buffer} data */
export function checksumLine(data) {
  return `${createHash('sha256').update(data).digest('hex')}  ${ASSET}\n`;
}

/** @param {string} command @param {string[]} args @param {Record<string, string>} [env] */
function run(command, args, env = {}) {
  execFileSync(command, args, { cwd: ROOT, stdio: 'inherit', env: { ...process.env, ...env } });
}

/** Zeilen einer Ausgabe von git - leer, wenn git mit 1 endet (etwa `git grep` ohne Treffer). @param {string[]} args */
function gitList(args) {
  try {
    return execFileSync('git', args, { cwd: ROOT, encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'] }).split('\n').filter(Boolean);
  } catch (error) {
    if (/** @type {any} */ (error).status === 1) return [];
    throw error;
  }
}

/** @param {string[]} args */
function git(args) {
  try {
    return execFileSync('git', args, { cwd: ROOT, encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'] }).trim();
  } catch (error) {
    const stderr = /** @type {any} */ (error).stderr?.toString().trim();
    throw new Error(`git ${args.join(' ')}: ${stderr || error}`);
  }
}

/**
 * @param {string} token
 * @param {string} url
 * @param {RequestInit} [init]
 */
async function api(token, url, init = {}) {
  const response = await fetch(url, { ...init, headers: { Authorization: `token ${token}`, ...init.headers } });
  if (response.status === 404) return null;
  if (!response.ok) throw new Error(`${init.method ?? 'GET'} ${url}: ${response.status} ${await response.text()}`);
  return response.json();
}

/** gitleaks ueber die ganze Historie, Trivy ueber die Sperrdateien - scheitert eines, gibt es kein Release. */
function secretChecks() {
  // Was veroeffentlicht wird: Zweige, Tags und origin - nicht lokale Stashes oder fremde Remotes.
  run('gitleaks', ['git', '--no-banner', '--redact', '--log-opts=--branches --tags --remotes=origin', '.']);
  run('trivy', ['fs', '--quiet', '--ignorefile', '.trivyignore.yaml', '--exit-code', '1', '--scanners', 'vuln,secret', '--severity', 'HIGH,CRITICAL',
    '--skip-dirs', 'node_modules', '--skip-dirs', '.venv', '--skip-dirs', 'build', '--skip-dirs', 'dist',
    '--skip-dirs', 'core/native/target', '--skip-dirs', '.svelte-kit', '--skip-dirs', 'core/data', '.']);
}

/** Oberfläche und Doku bauen, packen; Rückgabe: Paket und Prüfsumme. */
/**
 * Was das Paket ueber seinen Code sagt (`release.txt`): der Baum des Commits. Server (`update.sh`) und `get.sh`
 * vergleichen ihn mit dem geladenen Tag - die Signatur des Pakets deckt so auch den Code. Der Baum, nicht der
 * Commit: Business und Community bekommen denselben Stand als eigenen Commit (Schnappschuss), mit gleichem Baum.
 *
 * @param {string} tree
 */
export function releaseText(tree) {
  if (!/^[0-9a-f]{40}$/.test(tree)) throw new Error(`Kein Baum: ${tree}`);
  return `tree ${tree}\n`;
}

/** @param {string} head */
function build(head) {
  const work = mkdtempSync(join(tmpdir(), 'websuite-release-'));
  try {
    writeFileSync(join(work, 'release.txt'), releaseText(git(['rev-parse', `${head}^{tree}`])));
    run('npm', ['run', 'build', '--silent'], { MODULSTACK_BUILD_DIR: join(work, 'app') });
    run(join(ROOT, '.venv/bin/mkdocs'), ['build', '--strict', '-q', '-f', join(ROOT, 'products/websuite/mkdocs.yml'), '-d', join(work, 'docs')]);
    // Der Rust-Teil fuer Linux amd64 und arm64 (`core/native/`); der Server baut kein Rust.
    run('node', [join(ROOT, 'core/tools/native.mjs'), 'wheels', join(work, 'native')]);
    mkdirSync(join(ROOT, 'dist'), { recursive: true });
    const archive = join(ROOT, 'dist', ASSET);
    // Ohne die Metadaten von macOS - GNU tar auf dem Server meldet sie sonst bei jeder Datei.
    const macos = process.platform === 'darwin' ? ['--no-xattrs', '--no-mac-metadata'] : [];
    run('tar', [...macos, '-czf', archive, '-C', work, 'release.txt', 'app', 'docs', 'native'], { COPYFILE_DISABLE: '1' });
    const data = readFileSync(archive);
    writeFileSync(`${archive}.sha256`, checksumLine(data));
    return { archive, data, sum: checksumLine(data) };
  } finally {
    rmSync(work, { recursive: true, force: true });
  }
}

/**
 * Release anlegen und beide Dateien anhängen.
 *
 * @param {string} token @param {string} tag @param {Buffer} data @param {string} sum @param {string} [repoUrl]
 * @param {[string, Buffer, string][]} [extra] weitere Dateien `[Name, Inhalt, Typ]`
 * @param {string} [notes] Text am Release - `Sicherheitsupdate` bei `--security`
 */
async function publish(token, tag, data, sum, repoUrl = git(['remote', 'get-url', 'origin']), extra = [], notes = '') {
  const { api: base, path } = forgejoRepo(repoUrl.replace(/\/\/[^@/]+@/, '//'));
  const release =
    (await api(token, `${base}/repos/${path}/releases/tags/${encodeURIComponent(tag)}`)) ??
    (await api(token, `${base}/repos/${path}/releases`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ tag_name: tag, name: tag, body: notes, prerelease: tag.includes('-') })
    }));
  for (const [name, content, type] of [
    [ASSET, data, 'application/gzip'],
    [`${ASSET}.sha256`, Buffer.from(sum), 'text/plain'],
    ...extra
  ]) {
    if ((release.assets ?? []).some((/** @type {any} */ a) => a.name === name)) continue;
    const form = new FormData();
    form.append('attachment', new Blob([/** @type {any} */ (content)], { type: /** @type {string} */ (type) }), /** @type {string} */ (name));
    await api(token, `${base}/repos/${path}/releases/${release.id}/assets?name=${encodeURIComponent(/** @type {string} */ (name))}`, {
      method: 'POST',
      body: form
    });
  }
  return release.html_url ?? tag;
}

/**
 * Noch einmal versuchen, solange der Fehler zu `pattern` passt - höchstens fünfmal, mit wachsender Pause.
 *
 * @template T @param {() => Promise<T>} action @param {RegExp} pattern
 */
export async function retry(action, pattern, waits = [2000, 4000, 8000, 15000]) {
  for (const wait of [...waits, null]) {
    try {
      return await action();
    } catch (error) {
      if (wait === null || !pattern.test(String(/** @type {any} */ (error)?.message))) throw error;
      await new Promise((resolve) => setTimeout(resolve, wait));
    }
  }
  throw new Error('unreachable');
}

/** Das Paket eines vorhandenen Releases laden - für `business` und `community`. @param {string} token @param {string} tag */
async function download(token, tag) {
  const { api: base, path } = forgejoRepo(git(['remote', 'get-url', 'origin']).replace(/\/\/[^@/]+@/, '//'));
  const release = await api(token, `${base}/repos/${path}/releases/tags/${encodeURIComponent(tag)}`);
  const fetchAsset = async (/** @type {string} */ name) => {
    const asset = (release?.assets ?? []).find((/** @type {any} */ a) => a.name === name);
    if (!asset) return null;
    const response = await fetch(asset.browser_download_url, { headers: { Authorization: `token ${token}` } });
    if (!response.ok) throw new Error(`${name} von ${tag} nicht ladbar: ${response.status}`);
    return Buffer.from(await response.arrayBuffer());
  };
  const data = await fetchAsset(ASSET);
  if (!data) throw new Error(`${tag} hat kein Paket ${ASSET} - so lässt es sich nicht übernehmen.`);
  // Die Signatur gilt für dasselbe Paket - sie kommt mit.
  const signature = await fetchAsset(`${ASSET}.sig`);
  return { data, sum: checksumLine(data), signature };
}

/** @param {ReturnType<typeof parseArgs>} args */
export async function release(args, log = console.log) {
  const token = process.env.MODULSTACK_FORGEJO_TOKEN ?? '';
  if (args.push && !token) throw new Error('MODULSTACK_FORGEJO_TOKEN fehlt (Forgejo, repository: Schreiben).');

  const dirty = git(['status', '--porcelain']);
  if (dirty) throw new Error(`Nicht committete Änderungen:\n${dirty}`);
  git(['fetch', '--quiet', '--tags', 'origin']);
  const { version } = JSON.parse(readFileSync(join(ROOT, 'core/core.json'), 'utf8'));
  const tags = git(['tag', '--list', 'v*']).split('\n').filter(Boolean);
  const notes = args.security ? SECURITY_NOTE : '';

  if (args.kind === 'beta' || args.kind === 'alpha') {
    const alpha = args.kind === 'alpha';
    if (git(['rev-parse', '--abbrev-ref', 'HEAD']) !== 'main') throw new Error(`Eine ${alpha ? 'Alpha' : 'Beta'} kommt nur aus main.`);
    const head = git(['rev-parse', 'HEAD']);
    try {
      git(['merge-base', '--is-ancestor', head, 'origin/main']);
    } catch {
      throw new Error('main ist noch nicht gepusht - erst `git push`, dann freigeben.');
    }
    // Ein Alpha-Stand darf danach noch Beta werden - sonst gibt es nichts Neues.
    const onHead = git(['tag', '--points-at', head]).split('\n')
      .filter((t) => t.startsWith('v') && (alpha || !t.includes('-alpha.')));
    if (onHead.length) throw new Error(`Dieser Stand ist schon ${onHead.join(', ')} - nichts Neues.`);
    const tag = alpha ? nextAlphaTag(version, tags) : nextBetaTag(version, tags);
    log(`→ ${tag} aus ${head.slice(0, 7)}`);
    // Geheimnisse und bekannte Luecken - immer, auch mit --skip-checks: was einmal veroeffentlicht ist,
    // laesst sich nicht zurueckholen (docs/konzept/sicherheit.md, drei Ebenen).
    secretChecks();
    if (!args.skipChecks) {
      run('npm', ['run', 'check']);
      run('npm', ['test']);
      run(join(ROOT, '.venv/bin/pytest'), ['-q']);
    }
    const signed = signingRequired();
    const { archive, data, sum } = build(head);
    log(`→ Paket ${archive} (${(data.length / 1e6).toFixed(1)} MB) ${sum.split(' ')[0].slice(0, 12)}…`);
    if (!args.push) return log(`Probelauf. Mit --push: Tag ${tag} setzen, pushen, Release mit Paket anlegen.`);
    git(['tag', '-a', tag, '-m', tag, head]);
    git(['push', 'origin', tag]);
    /** @type {[string, Buffer, string][]} */
    const extra = signed ? [[`${ASSET}.sig`, signRelease(archive), 'text/plain']] : [];
    // Alpha ist rein intern: die eigenen Server holen den Code aus dem Repository - kein Bundle, kein Image.
    if (!alpha) extra.push(...snapshotFiles(head, tag, BETA_SNAPSHOTS, signed, log));
    if (signed) log(`→ signiert (${RELEASE_NAMESPACE})`);
    log(`✓ ${await publish(token, tag, data, sum, undefined, extra, notes)}`);
    if (alpha) return;
    // Das Beta-Image für Testserver - privat, verteilt über den Lizenzserver (docs/roadmap/v1-3/editionen.md).
    const host = new URL(git(['remote', 'get-url', 'origin']).replace(/\/\/[^@/]+@/, '//')).host;
    log(`✓ Image: ${await releaseImage({ host, owner: businessOwner(), tags: imageTags('beta', tag), commit: head, token })}`);
    return;
  }

  if (args.kind === 'business') {
    // Die letzte Beta wird ohne Änderung die fertige Version - sofort für Business.
    const { from, tag } = stableTags(version, tags);
    const commit = git(['rev-list', '-n', '1', from]);
    log(`→ ${from} wird ${tag} (${commit.slice(0, 7)}) für Business, Paket aus ${from}`);
    secretChecks();
    if (!args.push) return log(`Probelauf. Mit --push: Tag ${tag} auf ${from}, Paket übernehmen, Bundle, Business-Image, Business-Core.`);
    const businessCore = businessCoreRepo(git(['remote', 'get-url', 'origin']), process.env.MODULSTACK_BUSINESS_CORE_REPO);
    await coreRepoReady(businessCore, true, token);
    const { data, sum, signature } = await download(token, from);
    const signed = signingRequired();
    if (signed && !signature) throw new Error(`${from} ist nicht signiert - Releases müssen signiert sein.`);
    git(['tag', '-a', tag, '-m', tag, commit]);
    git(['push', 'origin', tag]);
    /** @type {[string, Buffer, string][]} */
    const extra = signature ? [[`${ASSET}.sig`, signature, 'text/plain']] : [];
    extra.push(...snapshotFiles(commit, tag, BUSINESS_SNAPSHOTS, signed, log));
    log(`✓ ${await publish(token, tag, data, sum, undefined, extra, notes)}`);
    const host = new URL(git(['remote', 'get-url', 'origin']).replace(/\/\/[^@/]+@/, '//')).host;
    log(`✓ Image: ${await releaseImage({ host, owner: businessOwner(), tags: imageTags('business', tag), commit, token })}`);
    await publishCore(tag, commit, businessCore, { push: true, token, private: true }, log);
    return;
  }

  if (args.kind === 'image') {
    // Nachholen: das Business-Image der neuesten fertigen Version, aus dem Commit ihres Tags.
    const tag = newestVersion(tags);
    if (!tag) throw new Error('Es gibt noch keine fertige Version - das Image kommt mit `npm run release -- business`.');
    const commit = git(['rev-list', '-n', '1', tag]);
    log(`→ Business-Image für ${tag} (${commit.slice(0, 7)}) nachholen`);
    if (!args.push) return log(`Probelauf. Mit --push: Image ${imageTags('business', tag).join(', ')} bauen, prüfen und hochladen.`);
    const host = new URL(git(['remote', 'get-url', 'origin']).replace(/\/\/[^@/]+@/, '//')).host;
    // Code aus dem Tag, Rezept aus diesem Stand: so kommen Sicherheitsupdates des Betriebssystems (`apt-get upgrade`)
    // auch in das Image einer fertigen Version, ohne ihren Code zu ändern.
    log(`→ Rezept aus ${git(['rev-parse', '--short', 'HEAD'])}: ${IMAGE_RECIPE}`);
    log(`✓ Image: ${await releaseImage({ host, owner: businessOwner(), tags: imageTags('business', tag), commit, token, containerfile: join(ROOT, IMAGE_RECIPE) })}`);
    return;
  }

  if (args.kind === 'core') {
    // Nachholen, je Edition: Business die neueste fertige Version, Community die neueste, die Community schon hat.
    secretChecks();
    const origin = git(['remote', 'get-url', 'origin']);
    const business = newestVersion(tags);
    if (!business) throw new Error('Es gibt noch keine fertige Version - der Core kommt mit `npm run release -- business`.');
    await publishCore(business, git(['rev-list', '-n', '1', business]),
      businessCoreRepo(origin, process.env.MODULSTACK_BUSINESS_CORE_REPO), { push: args.push, token, private: true }, log);
    const community = communityRepo(git(['remote', 'get-url', 'origin']), process.env.MODULSTACK_COMMUNITY_REPO);
    const published = git(['ls-remote', '--tags', community, 'refs/tags/v*']).split('\n')
      .map((line) => line.split('\t')[1]?.replace('refs/tags/', '')).filter((t) => t && !t.endsWith('^{}') && tags.includes(t));
    const tag = newestVersion(published);
    if (!tag) return log('Community hat noch keine Version - der Community-Core kommt mit `npm run release -- community`.');
    return publishCore(tag, git(['rev-list', '-n', '1', tag]), coreRepo(community, process.env.MODULSTACK_CORE_REPO),
      { push: args.push, token, private: false }, log);
  }

  // Community: dieselbe fertige Version, 14 Tage nach Business, ins öffentliche Repository.
  const tag = `v${version}`;
  if (!tags.includes(tag)) throw new Error(`${tag} gibt es noch nicht - erst \`npm run release -- business\`.`);
  const commit = git(['rev-list', '-n', '1', tag]);
  log(`→ ${tag} (${commit.slice(0, 7)}) wird öffentlich`);
  // Was öffentlich wird: genau der Stand des Tags, als ein Commit auf dem vorigen öffentlichen.
  const community = communityRepo(git(['remote', 'get-url', 'origin']), process.env.MODULSTACK_COMMUNITY_REPO);
  const known = git(['ls-remote', community, 'refs/heads/main']).split('\t')[0];
  const created = Number(git(['for-each-ref', '--format=%(creatordate:unix)', `refs/tags/${tag}`])) * 1000;
  if (communityReady(tag, created, Date.now(), !known)) {
    log(`→ ohne die Frist von ${COMMUNITY_DAYS} Tagen (${known ? 'einzeln entschieden, COMMUNITY_SAME_DAY' : 'erstes öffentliches Release'})`);
  }
  secretChecks();
  if (known) git(['fetch', '--quiet', community, 'refs/heads/main']);
  const tree = git(['rev-parse', `${commit}^{tree}`]);
  if (known && git(['rev-parse', `${known}^{tree}`]) === tree) throw new Error(`Community hat diesen Stand schon (${known.slice(0, 7)}).`);
  const hook = readFileSync(join(ROOT, '.githooks/pre-commit'), 'utf8');
  const rule = (/** @type {string} */ name) => new RegExp(new RegExp(`^${name}='(.*)'$`, 'm').exec(hook)?.[1] ?? '$^');
  const problems = publicationProblems([], git(['ls-tree', '-r', '--name-only', commit]).split('\n').filter(Boolean),
    rule('VERBOTEN'), rule('ERLAUBT'));
  for (const marker of PRIVATE_MARKERS) {
    const files = gitList(['grep', '-l', '-F', marker, commit, '--']);
    if (files.length) problems.push(`„${marker}“ steht noch in ${files.slice(0, 3).map((f) => f.split(':').slice(1).join(':')).join(', ')}`);
  }
  if (problems.length) throw new Error(`Nicht veröffentlichen:\n- ${problems.join('\n- ')}`);
  log(`→ öffentlich wird der Stand von ${tag} als ein Commit${known ? ` auf ${known.slice(0, 7)}` : ''} (${community})`);
  if (!args.push) return log(`Probelauf. Mit --push: ${tag} nach Community veröffentlichen, Paket übernehmen, Image bauen.`);

  await coreRepoReady(coreRepo(community, process.env.MODULSTACK_CORE_REPO), false, token);
  const { data, sum, signature } = await download(token, tag);
  if (signingRequired() && !signature) throw new Error(`${tag} ist nicht signiert - Releases müssen signiert sein.`);
  /** @type {[string, Buffer, string][]} */
  const extra = signature ? [[`${ASSET}.sig`, signature, 'text/plain']] : [];
  const snapshot = git(['commit-tree', tree, ...(known ? ['-p', known] : []), '-m', `WebSuite ${tag}`]);
  git(['push', community, `${snapshot}:refs/heads/main`, `${snapshot}:refs/tags/${tag}`]);
  // Nach dem ersten Push in ein leeres Repository nennt Forgejo es noch kurz „leer“ (422) - warten.
  log(`✓ Community: ${await retry(() => publish(token, tag, data, sum, community, extra, notes), /repo is empty/)}`);
  const host = new URL(community.replace(/\/\/[^@/]+@/, '//')).host;
  const owner = forgejoRepo(community.replace(/\/\/[^@/]+@/, '//')).path.split('/')[0];
  log(`✓ Image: ${await releaseImage({ host, owner, tags: imageTags('community', tag), commit, token })}`);
  await publishCore(tag, commit, coreRepo(community, process.env.MODULSTACK_CORE_REPO), { push: true, token, private: false }, log);
  // Die öffentliche Doku (docs.websuite.io, docs.modulstack.app) aus genau diesem Stand - der Server holt sie mit
  // `docker compose pull` (products/websuite/docs-site/).
  log(`✓ Doku: ${await releaseImage({ host, owner, tags: imageTags('community', tag), commit, token, name: DOCS_IMAGE,
    containerfile: 'products/websuite/docs-site/Containerfile' })}`);
}

/**
 * Den Core allein ablegen: der Baum von `commit` nach `coreEntries`, als ein Commit auf dem vorigen, mit dem Tag.
 * Geprüft wie Community; hat das Repository den Stand schon, nichts. `private`: Business - das Repository muss
 * privat sein, sonst wäre der Core vor Community öffentlich; Community muss öffentlich sein.
 *
 * @param {string} tag @param {string} commit @param {string} repo
 * @param {{ push: boolean, token: string, private: boolean }} how @param {(s: string) => void} log
 */
async function publishCore(tag, commit, repo, how, log) {
  const edition = how.private ? 'Business-Core' : 'Community-Core';
  const tree = coreTree(commit);
  let known = '';
  try {
    known = git(['ls-remote', repo, 'refs/heads/main']).split('\t')[0];
  } catch {
    log(`→ ${edition}: ${repo} ist nicht erreichbar (noch nicht angelegt?)`);
  }
  if (known) git(['fetch', '--quiet', repo, 'refs/heads/main']);
  if (known && git(['rev-parse', `${known}^{tree}`]) === tree) return log(`✓ ${edition}: ${repo} hat diesen Stand schon (${known.slice(0, 7)}).`);
  const hook = readFileSync(join(ROOT, '.githooks/pre-commit'), 'utf8');
  const rule = (/** @type {string} */ name) => new RegExp(new RegExp(`^${name}='(.*)'$`, 'm').exec(hook)?.[1] ?? '$^');
  const problems = publicationProblems([], git(['ls-tree', '-r', '--name-only', tree]).split('\n').filter(Boolean),
    rule('VERBOTEN'), rule('ERLAUBT'));
  for (const marker of PRIVATE_MARKERS) {
    if (gitList(['grep', '-l', '-F', marker, tree, '--']).length) problems.push(`„${marker}“ steht noch im Core`);
  }
  if (problems.length) throw new Error(`${edition} nicht ablegen:\n- ${problems.join('\n- ')}`);
  log(`→ ${edition}: der Stand von ${tag} ohne Module als ein Commit${known ? ` auf ${known.slice(0, 7)}` : ''} (${repo})`);
  if (!how.push) return log(`Probelauf. Mit --push: den ${edition} von ${tag} nach ${repo}.`);
  await coreRepoReady(repo, how.private, how.token);
  const snapshot = git(['commit-tree', tree, ...(known ? ['-p', known] : []), '-m', `modulstack.app ${tag}`]);
  git(['push', repo, `${snapshot}:refs/heads/main`, `${snapshot}:refs/tags/${tag}`]);
  log(`✓ ${edition}: ${tag} in ${repo}`);
}

/**
 * Gibt es das Repository des Core, und ist es so sichtbar wie seine Edition (Business privat, Community öffentlich)?
 * Geprüft **vor** dem ersten Push einer Freigabe - sonst stünde die WebSuite schon da und der Core fehlte.
 *
 * @param {string} repo @param {boolean} wantPrivate @param {string} token
 */
async function coreRepoReady(repo, wantPrivate, token) {
  const { api: base, path } = forgejoRepo(repo.replace(/\/\/[^@/]+@/, '//'));
  const info = await api(token, `${base}/repos/${path}`);
  if (!info) throw new Error(`${path} gibt es nicht - erst auf Forgejo anlegen (${wantPrivate ? 'privat' : 'öffentlich'}).`);
  if (Boolean(info.private) !== wantPrivate) {
    throw new Error(`${path} ist ${info.private ? 'privat' : 'öffentlich'} - der Core gehört hier in ein ${wantPrivate ? 'privates' : 'öffentliches'} Repository.`);
  }
}

/** Der Baum der Kopie des Core zu `commit` - über einen eigenen Index, der Arbeitsbaum bleibt unberührt. @param {string} commit */
function coreTree(commit) {
  const entries = execFileSync('git', ['ls-tree', '-r', '-z', commit], { cwd: ROOT, encoding: 'utf8' }).split('\0').filter(Boolean)
    .map((line) => {
      const [info, path] = line.split('\t');
      const [mode, type, sha] = info.split(' ');
      return { mode, type, sha, path };
    });
  const dir = mkdtempSync(join(tmpdir(), 'modulstack-core-'));
  try {
    const env = { ...process.env, GIT_INDEX_FILE: join(dir, 'index') };
    const input = coreEntries(entries).map((e) => `${e.mode} ${e.type} ${e.sha}\t${e.path}\0`).join('');
    execFileSync('git', ['update-index', '-z', '--index-info'], { cwd: ROOT, env, input });
    return execFileSync('git', ['write-tree'], { cwd: ROOT, env, encoding: 'utf8' }).trim();
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
}

/**
 * Der Code einer Version für Server, die über den Lizenzserver aktualisieren (ohne Zugang zu Forgejo): Bundle,
 * Prüfsumme und - wenn Pflicht - Signatur, als Dateien für das Release.
 *
 * @param {string} commit @param {string} tag @param {string} branch @param {boolean} signed @param {(s: string) => void} log
 * @returns {[string, Buffer, string][]}
 */
function snapshotFiles(commit, tag, branch, signed, log) {
  const bundle = businessBundle(commit, tag, branch);
  log(`→ Bundle ${BUNDLE} (${(bundle.length / 1e6).toFixed(1)} MB), Schnappschuss auf ${branch}`);
  const bundleSum = `${createHash('sha256').update(bundle).digest('hex')}  ${BUNDLE}\n`;
  return [
    [BUNDLE, bundle, 'application/octet-stream'], [`${BUNDLE}.sha256`, Buffer.from(bundleSum), 'text/plain'],
    ...(signed ? /** @type {[string, Buffer, string][]} */ ([[`${BUNDLE}.sig`, signRelease(join(ROOT, 'dist', BUNDLE)), 'text/plain']]) : [])
  ];
}

/**
 * Der Schnappschuss einer Business-Version: der Stand von `head` als ein Commit auf dem vorigen
 * (`snapshot/business` im privaten Entwicklungs-Repository, Alpha-Stände auf `snapshot/alpha`), als Git-Bundle mit der
 * Referenz `refs/snapshots/<tag>`. Kunden bekommen so keine Commit-Texte und keine Zwischenstände
 * (entschieden 7.11.2026).
 *
 * @param {string} head @param {string} tag @param {string} [branch]
 */
export function businessBundle(head, tag, branch = BUSINESS_SNAPSHOTS) {
  const previous = git(['ls-remote', 'origin', `refs/heads/${branch}`]).split('\t')[0];
  if (previous) git(['fetch', '--quiet', 'origin', `refs/heads/${branch}`]);
  const tree = git(['rev-parse', `${head}^{tree}`]);
  const snapshot = git(['commit-tree', tree, ...(previous ? ['-p', previous] : []), '-m', `WebSuite ${tag}`]);
  git(['push', 'origin', `${snapshot}:refs/heads/${branch}`]);
  git(['update-ref', `refs/snapshots/${tag}`, snapshot]);
  const file = join(ROOT, 'dist', BUNDLE);
  mkdirSync(join(ROOT, 'dist'), { recursive: true });
  git(['bundle', 'create', file, `refs/snapshots/${tag}`]);
  return readFileSync(file);
}

/**
 * Wo Business-Images und der Business-Core liegen: eine private Organisation - Pakete sind bei Forgejo so sichtbar
 * wie ihr Besitzer. Ihr Name steht nicht im (öffentlichen) Code, sondern in `MODULSTACK_BUSINESS_OWNER` (`.env`).
 */
export function businessOwner(env = process.env) {
  const owner = (env.MODULSTACK_BUSINESS_OWNER || '').trim().toLowerCase();
  if (!/^[a-z0-9][a-z0-9_.-]{0,63}$/.test(owner)) {
    throw new Error('MODULSTACK_BUSINESS_OWNER fehlt (die private Organisation für Business-Images, in .env).');
  }
  return owner;
}

/**
 * Die Tags eines Images: die Version und der gleitende Name - `beta` für Betas (Testserver), sonst `latest`
 * (fertige Versionen, bei Business in der privaten, bei Community in der öffentlichen Organisation).
 *
 * @param {'community' | 'business' | 'beta'} channel @param {string} tag `v1.3.1` oder `v1.3.1-beta.5`
 */
export function imageTags(channel, tag) {
  return [tag.replace(/^v/, ''), channel === 'beta' ? 'beta' : 'latest'];
}

/**
 * Docker ohne den Schlüsselbund von macOS: eine kurzlebige Konfiguration mit dem Forgejo-Token
 * (Modus 0600, danach gelöscht) und der Socket des aktuellen Docker-Kontexts. Der Schlüsselbund
 * hielt `docker push` beim Release v1.3.1 an, bis jemand ein Fenster bestätigte.
 *
 * @param {string} host @param {string} user @param {string} token
 */
function dockerEnv(host, user, token) {
  const dir = mkdtempSync(join(tmpdir(), 'websuite-docker-'));
  const auth = Buffer.from(`${user}:${token}`).toString('base64');
  writeFileSync(join(dir, 'config.json'), JSON.stringify({ auths: { [host]: { auth } } }), { mode: 0o600 });
  let dockerHost = process.env.DOCKER_HOST ?? '';
  if (!dockerHost) {
    try {
      dockerHost = execFileSync('docker', ['context', 'inspect', '--format', '{{.Endpoints.docker.Host}}'], { encoding: 'utf8' }).trim();
    } catch {
      /* ohne Kontext: Standard-Socket */
    }
  }
  return { dir, env: { ...process.env, DOCKER_CONFIG: dir, ...(dockerHost ? { DOCKER_HOST: dockerHost } : {}) } };
}

/**
 * Hat die Registry jeden Tag? `docker push` schickt einen Index, den es schon gibt, nicht noch einmal -
 * Forgejo legte so beim Release v1.3.1 `latest` nicht an. Fehlende Tags bekommen den Index der Version.
 *
 * @param {string} host @param {string} repo `owner/name` @param {string[]} tags @param {string} user @param {string} token
 */
async function ensureTags(host, repo, tags, user, token) {
  const basic = `Basic ${Buffer.from(`${user}:${token}`).toString('base64')}`;
  const tokenUrl = `https://${host}/v2/token?service=container_registry&scope=repository:${repo}:pull,push`;
  const bearer = (await (await fetch(tokenUrl, { headers: { Authorization: basic } })).json()).token;
  const headers = { Authorization: `Bearer ${bearer}` };
  const listed = (await (await fetch(`https://${host}/v2/${repo}/tags/list`, { headers })).json()).tags ?? [];
  const missing = tags.filter((t) => !listed.includes(t));
  if (!missing.length) return;
  const accept = 'application/vnd.oci.image.index.v1+json,application/vnd.docker.distribution.manifest.list.v2+json,'
    + 'application/vnd.oci.image.manifest.v1+json,application/vnd.docker.distribution.manifest.v2+json';
  const source = await fetch(`https://${host}/v2/${repo}/manifests/${tags[0]}`, { headers: { ...headers, Accept: accept } });
  if (!source.ok) throw new Error(`Image ${repo}:${tags[0]} fehlt in der Registry (${source.status}).`);
  const type = (source.headers.get('content-type') ?? '').split(',')[0];
  const body = Buffer.from(await source.arrayBuffer());
  for (const tag of missing) {
    const put = await fetch(`https://${host}/v2/${repo}/manifests/${tag}`, {
      method: 'PUT', headers: { ...headers, 'Content-Type': type }, body
    });
    if (!put.ok) throw new Error(`Tag ${tag} für ${repo} nicht gesetzt (${put.status}).`);
  }
}

/**
 * Das Image aus genau dem Stand `commit` bauen, mit Trivy prüfen und unter `tags` nach `host/owner/<name>`
 * hochladen (Vorgabe `websuite`; die Doku-Seite: `docs` aus `products/websuite/docs-site/Containerfile`).
 * Community: die öffentliche Organisation. Business: die private (`MODULSTACK_BUSINESS_OWNER`).
 *
 * @param {{ host: string, owner: string, tags: string[], commit: string, token: string, name?: string, containerfile?: string }} target
 */
async function releaseImage({ host, owner, tags, commit, token, name = 'websuite', containerfile = '' }) {
  const repo = `${owner}/${name}`;
  const image = `${host}/${repo}`;
  const user = (await api(token, `https://${host}/api/v1/user`))?.login;
  if (!user) throw new Error('Benutzer zum Forgejo-Token nicht gefunden.');
  const work = mkdtempSync(join(tmpdir(), 'websuite-image-'));
  const docker = dockerEnv(host, user, token);
  try {
    git(['worktree', 'add', '--detach', join(work, 'stand'), commit]);
    // Das Skript des Stands selbst - es baut den Ordner, in dem es liegt.
    execFileSync('bash', [join(work, 'stand', 'core/tools/security-image.sh')], {
      cwd: join(work, 'stand'), stdio: 'inherit',
      env: { ...docker.env, WEBSUITE_SCAN_IMAGE: `${image}:${tags[0]}`, ...(containerfile ? { WEBSUITE_SCAN_CONTAINERFILE: containerfile } : {}) }
    });
    for (const tag of tags.slice(1)) execFileSync('docker', ['tag', `${image}:${tags[0]}`, `${image}:${tag}`], { env: docker.env });
    for (const tag of tags) execFileSync('docker', ['push', `${image}:${tag}`], { env: docker.env, stdio: 'inherit' });
    await ensureTags(host, repo, tags, user, token);
    return tags.map((t) => `${image}:${t}`).join(', ');
  } finally {
    rmSync(docker.dir, { recursive: true, force: true });
    try {
      git(['worktree', 'remove', '--force', join(work, 'stand')]);
    } catch {
      /* schon weg */
    }
    rmSync(work, { recursive: true, force: true });
  }
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  // parseArgs wirft synchron - auch das ist ein Satz, kein Stacktrace.
  Promise.resolve()
    .then(() => release(parseArgs(process.argv.slice(2))))
    .catch((error) => {
      console.error(`Abbruch: ${error.message}`);
      process.exit(1);
    });
}
