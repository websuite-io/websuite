/**
 * Eine Version freigeben: `npm run release -- beta|stable [--push] [--skip-checks]`
 * (`docs/roadmap/v1-3/kanaele.md`).
 *
 * - `beta`: der Stand von `main` wird `v<version>-beta.<n+1>` (Version aus `core/core.json`).
 *   Prüfungen und Tests laufen, Oberfläche und Doku werden gebaut und als
 *   `websuite-prebuilt.tar.gz` (mit `.sha256`) an das Release gehängt - gebaut wird nie auf
 *   dem Server.
 * - `stable`: die letzte Beta dieser Version wird ohne Änderung `v<version>`; ihr Paket wird
 *   übernommen, nicht neu gebaut. Das ist **Community**: erst wenn die Beta (Business) 14 Tage alt
 *   ist, ohne Ausnahme. Mit `--push` kommt der Stand danach ins öffentliche Repository (`origin` ohne
 *   `-dev`, oder `MODULSTACK_COMMUNITY_REPO`) - als **ein Commit je Release** (Schnappschuss auf dem
 *   vorigen), ohne den Verlauf der Entwicklung; dazu der Tag, das Release mit Paket und das Image
 *   `websuite:<version>` und `latest` aus genau diesem Stand, vorher mit Trivy geprüft. Vorher wird der
 *   Stand geprüft (`publicationProblems`, `PRIVATE_MARKERS`).
 *
 * Der Stand muss sauber und auf `origin/main` sein. Ohne `--push` ist alles ein Probelauf:
 * gebaut wird (bei `beta`), getaggt, gepusht und hochgeladen nicht. Mit `--push` braucht es
 * `MODULSTACK_FORGEJO_TOKEN` (Forgejo, Recht „repository: Schreiben“).
 */
import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..', '..');
export const ASSET = 'websuite-prebuilt.tar.gz';
/** So lange läuft ein Stand bei Business, bevor er zu Community kommt (`docs/roadmap/v1-3/kanaele.md`). */
export const COMMUNITY_DAYS = 14;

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
 * @returns {{ kind: 'beta' | 'stable', push: boolean, skipChecks: boolean }}
 */
export function parseArgs(argv) {
  /** @type {{ kind: any, push: boolean, skipChecks: boolean }} */
  const args = { kind: '', push: false, skipChecks: false };
  for (const arg of argv) {
    if (arg === '--push') args.push = true;
    else if (arg === '--skip-checks') args.skipChecks = true;
    else if (arg.startsWith('--')) throw new Error(`Unbekannte Option: ${arg}`);
    else if (args.kind) throw new Error('Nur eine Stufe je Aufruf.');
    else if (arg === 'beta' || arg === 'stable') args.kind = arg;
    else throw new Error(`Unbekannte Stufe: ${arg} (beta oder stable)`);
  }
  if (!args.kind) throw new Error('Aufruf: npm run release -- beta|stable [--push] [--skip-checks]');
  return args;
}

/** @param {string} version @param {string[]} tags */
function betaNumbers(version, tags) {
  const prefix = `v${version}-beta.`;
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
  const numbers = betaNumbers(version, tags);
  return `v${version}-beta.${numbers.length ? Math.max(...numbers) + 1 : 1}`;
}

/**
 * Welche Beta zum Release wird - die letzte dieser Version.
 *
 * @param {string} version
 * @param {string[]} tags
 * @returns {{ from: string, tag: string }}
 */
export function stableTags(version, tags) {
  if (tags.includes(`v${version}`)) throw new Error(`v${version} gibt es schon.`);
  const numbers = betaNumbers(version, tags);
  if (!numbers.length) throw new Error(`Keine Beta von ${version} - erst \`npm run release -- beta\`.`);
  return { from: `v${version}-beta.${Math.max(...numbers)}`, tag: `v${version}` };
}

/**
 * Darf die Beta schon zu Community? Erst nach 14 Tagen - sonst ein Satz mit dem Tag.
 *
 * Einzige Ausnahme (entschieden 7.11.2026): das **erste** öffentliche Release, solange das öffentliche
 * Repository leer ist - der Start der Community-Edition, vor dem es keinen Vorsprung von Business gibt.
 * Ab dem zweiten gilt die Frist ohne Ausnahme; einen Schalter dafür gibt es nicht.
 *
 * @param {string} from Beta-Tag
 * @param {number} createdMs wann die Beta getaggt wurde
 * @param {number} nowMs
 * @param {boolean} [first] das öffentliche Repository ist noch leer
 * @returns {boolean} ob die Ausnahme für das erste Release griff
 */
export function communityReady(from, createdMs, nowMs, first = false) {
  const ready = createdMs + COMMUNITY_DAYS * 86_400_000;
  if (first) return nowMs < ready;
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

/** Steht einer dieser Sätze im Stand, ist er nicht zum Veröffentlichen gedacht. */
// Zusammengesetzt, damit der Satz nicht selbst in diesem Stand steht.
export const PRIVATE_MARKERS = [['Bis dahin ist das Repository', 'nicht öffentlich'].join(' ')];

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
function build() {
  const work = mkdtempSync(join(tmpdir(), 'websuite-release-'));
  try {
    run('npm', ['run', 'build', '--silent'], { MODULSTACK_BUILD_DIR: join(work, 'app') });
    run(join(ROOT, '.venv/bin/mkdocs'), ['build', '--strict', '-q', '-f', join(ROOT, 'products/websuite/mkdocs.yml'), '-d', join(work, 'docs')]);
    // Der Rust-Teil fuer Linux amd64 und arm64 (`core/native/`); der Server baut kein Rust.
    run('node', [join(ROOT, 'core/tools/native.mjs'), 'wheels', join(work, 'native')]);
    mkdirSync(join(ROOT, 'dist'), { recursive: true });
    const archive = join(ROOT, 'dist', ASSET);
    // Ohne die Metadaten von macOS - GNU tar auf dem Server meldet sie sonst bei jeder Datei.
    const macos = process.platform === 'darwin' ? ['--no-xattrs', '--no-mac-metadata'] : [];
    run('tar', [...macos, '-czf', archive, '-C', work, 'app', 'docs', 'native'], { COPYFILE_DISABLE: '1' });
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
 */
async function publish(token, tag, data, sum, repoUrl = git(['remote', 'get-url', 'origin'])) {
  const { api: base, path } = forgejoRepo(repoUrl.replace(/\/\/[^@/]+@/, '//'));
  const release =
    (await api(token, `${base}/repos/${path}/releases/tags/${encodeURIComponent(tag)}`)) ??
    (await api(token, `${base}/repos/${path}/releases`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ tag_name: tag, name: tag, prerelease: tag.includes('-') })
    }));
  for (const [name, content, type] of [
    [ASSET, data, 'application/gzip'],
    [`${ASSET}.sha256`, Buffer.from(sum), 'text/plain']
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

/** Das Paket eines vorhandenen Releases laden - für `stable`. @param {string} token @param {string} tag */
async function download(token, tag) {
  const { api: base, path } = forgejoRepo(git(['remote', 'get-url', 'origin']).replace(/\/\/[^@/]+@/, '//'));
  const release = await api(token, `${base}/repos/${path}/releases/tags/${encodeURIComponent(tag)}`);
  const asset = (release?.assets ?? []).find((/** @type {any} */ a) => a.name === ASSET);
  if (!asset) throw new Error(`${tag} hat kein Paket ${ASSET} - so lässt es sich nicht übernehmen.`);
  const response = await fetch(asset.browser_download_url, { headers: { Authorization: `token ${token}` } });
  if (!response.ok) throw new Error(`Paket von ${tag} nicht ladbar: ${response.status}`);
  const data = Buffer.from(await response.arrayBuffer());
  return { data, sum: checksumLine(data) };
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

  if (args.kind === 'beta') {
    if (git(['rev-parse', '--abbrev-ref', 'HEAD']) !== 'main') throw new Error('Eine Beta kommt nur aus main.');
    const head = git(['rev-parse', 'HEAD']);
    try {
      git(['merge-base', '--is-ancestor', head, 'origin/main']);
    } catch {
      throw new Error('main ist noch nicht gepusht - erst `git push`, dann freigeben.');
    }
    const onHead = git(['tag', '--points-at', head]).split('\n').filter((t) => t.startsWith('v'));
    if (onHead.length) throw new Error(`Dieser Stand ist schon ${onHead.join(', ')} - nichts Neues.`);
    const tag = nextBetaTag(version, tags);
    log(`→ ${tag} aus ${head.slice(0, 7)}`);
    // Geheimnisse und bekannte Luecken - immer, auch mit --skip-checks: was einmal veroeffentlicht ist,
    // laesst sich nicht zurueckholen (docs/konzept/sicherheit.md, drei Ebenen).
    secretChecks();
    if (!args.skipChecks) {
      run('npm', ['run', 'check']);
      run('npm', ['test']);
      run(join(ROOT, '.venv/bin/pytest'), ['-q']);
    }
    const { archive, data, sum } = build();
    log(`→ Paket ${archive} (${(data.length / 1e6).toFixed(1)} MB) ${sum.split(' ')[0].slice(0, 12)}…`);
    if (!args.push) return log(`Probelauf. Mit --push: Tag ${tag} setzen, pushen, Release mit Paket anlegen.`);
    git(['tag', '-a', tag, '-m', tag, head]);
    git(['push', 'origin', tag]);
    log(`✓ ${await publish(token, tag, data, sum)}`);
    return;
  }

  const { from, tag } = stableTags(version, tags);
  const commit = git(['rev-list', '-n', '1', from]);
  log(`→ ${from} wird ${tag} (${commit.slice(0, 7)}), Paket aus ${from}`);
  // Was öffentlich wird: genau der Stand des Tags, als ein Commit auf dem vorigen öffentlichen.
  const community = communityRepo(git(['remote', 'get-url', 'origin']), process.env.MODULSTACK_COMMUNITY_REPO);
  const known = git(['ls-remote', community, 'refs/heads/main']).split('\t')[0];
  const created = Number(git(['for-each-ref', '--format=%(creatordate:unix)', `refs/tags/${from}`])) * 1000;
  if (communityReady(from, created, Date.now(), !known)) {
    log(`→ erstes öffentliches Release: ohne die Frist von ${COMMUNITY_DAYS} Tagen (einmalig, Start der Community-Edition)`);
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
  if (!args.push) return log(`Probelauf. Mit --push: Tag ${tag} auf ${from}, Paket übernehmen, nach Community veröffentlichen, Image bauen.`);

  const { data, sum } = await download(token, from);
  git(['tag', '-a', tag, '-m', tag, commit]);
  git(['push', 'origin', tag]);
  log(`✓ ${await publish(token, tag, data, sum)}`);
  const snapshot = git(['commit-tree', tree, ...(known ? ['-p', known] : []), '-m', `WebSuite ${tag}`]);
  git(['push', community, `${snapshot}:refs/heads/main`, `${snapshot}:refs/tags/${tag}`]);
  log(`✓ Community: ${await publish(token, tag, data, sum, community)}`);
  log(`✓ Image: ${communityImage(community, version, commit)}`);
}

/**
 * Das Image aus genau dem Stand des Tags bauen, mit Trivy prüfen, als `<version>` und `latest` hochladen.
 * Es liegt in der Registry der Organisation - die ist öffentlich, darum nur Community.
 *
 * @param {string} community @param {string} version @param {string} commit
 */
function communityImage(community, version, commit) {
  const url = new URL(community.replace(/\/\/[^@/]+@/, '//'));
  const owner = forgejoRepo(url.toString()).path.split('/')[0];
  const image = `${url.host}/${owner}/websuite`;
  const work = mkdtempSync(join(tmpdir(), 'websuite-image-'));
  try {
    git(['worktree', 'add', '--detach', join(work, 'stand'), commit]);
    // Das Skript des Stands selbst - es baut den Ordner, in dem es liegt.
    execFileSync('bash', [join(work, 'stand', 'core/tools/security-image.sh')], {
      cwd: join(work, 'stand'), stdio: 'inherit', env: { ...process.env, WEBSUITE_SCAN_IMAGE: `${image}:${version}` }
    });
    run('docker', ['tag', `${image}:${version}`, `${image}:latest`]);
    run('docker', ['push', `${image}:${version}`]);
    run('docker', ['push', `${image}:latest`]);
    return `${image}:${version}`;
  } finally {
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
