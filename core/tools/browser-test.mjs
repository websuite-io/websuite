#!/usr/bin/env node
/**
 * Browser-Tests - `npm run test:browser [-- --nur desktop] [--sichtbar] [--behalten]`.
 *
 * Was Vitest ohne Browser nicht prüfen kann (Ziehen, Tastenkürzel im echten Fokus, Neuladen), läuft
 * hier in Chromium (playwright-core, wie `npm run a11y`) gegen einen **eigenen** Server: Django und
 * Vite auf eigenen Ports, mit einer Wegwerf-Datenbank in einem eigenen `MODULSTACK_DATA_DIR` und
 * einem eigenen Zwischenspeicher von Vite. Ein laufendes `npm start` (8000/5173) bleibt unberührt.
 * Nicht Teil von `npm run check` - es braucht Chromium und etwa eine Minute.
 *
 * Tests liegen beim Code, den sie prüfen: `modules/<modul>/frontend/**\/*.browser.mjs` (und im Core
 * `core/frontend/**\/*.browser.mjs`). Eine Datei exportiert `tests`: `[{ name, run }]`, `run(ctx)` mit
 * `ctx = { page, context, base, api, step }` - `api(method, path, body)` ruft die API als das
 * angemeldete Konto (mit CSRF), `step(text)` schreibt mit. Geprüft wird mit `node:assert`.
 * Jeder Test bekommt einen frischen Browser-Kontext mit angemeldetem Konto und leeren Fenstern.
 *
 * Ports: `BROWSER_TEST_API_PORT` (8093), `BROWSER_TEST_PORT` (5193). Chromium: der von Playwright
 * (`npx playwright-core install chromium-headless-shell`) oder `BROWSER_TEST_CHROMIUM`.
 * Endet mit 1, wenn ein Test scheitert; dann liegt ein Bildschirmfoto im Datenordner (`--behalten`).
 */
import { spawn, spawnSync } from 'node:child_process';
import { existsSync, mkdtempSync, readdirSync, rmSync, statSync } from 'node:fs';
import { createRequire } from 'node:module';
import { tmpdir } from 'node:os';
import { dirname, join, relative, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import net from 'node:net';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..', '..');
const PYTHON = join(ROOT, '.venv/bin/python');
const MANAGE = join(ROOT, 'core/backend/manage.py');
export const USER = 'browser-test';
const PASSWORD = 'Browser-Test-2026-x';

/** @param {string[]} argv */
export function parseArgs(argv) {
  const out = { only: '', headed: false, keep: false };
  for (let i = 0; i < argv.length; i++) {
    const arg = argv[i];
    if (arg === '--nur') out.only = argv[++i] ?? '';
    else if (arg === '--sichtbar') out.headed = true;
    else if (arg === '--behalten') out.keep = true;
    else throw new Error(`Unbekannte Option ${arg} (--nur <modul|core>, --sichtbar, --behalten)`);
  }
  return out;
}

/** Die Testdateien: `[{ owner, file }]`, `owner` ist `core` oder der Name des Moduls. */
export function findTests(root = ROOT) {
  /** @type {{ owner: string, file: string }[]} */
  const found = [];
  /** @param {string} dir @param {string} owner */
  const walk = (dir, owner) => {
    if (!existsSync(dir)) return;
    for (const name of readdirSync(dir).sort()) {
      if (name === 'node_modules' || name.startsWith('.')) continue;
      const path = join(dir, name);
      if (statSync(path).isDirectory()) walk(path, owner);
      else if (name.endsWith('.browser.mjs')) found.push({ owner, file: path });
    }
  };
  walk(join(root, 'core/frontend'), 'core');
  // Die Designs des Core (`core/designs/`, Core 1.3.12) - etwa der Kontrast der Knöpfe.
  walk(join(root, 'core/designs'), 'core');
  const modules = join(root, 'modules');
  if (existsSync(modules)) for (const name of readdirSync(modules).sort()) walk(join(modules, name, 'frontend'), name);
  return found;
}

/** @param {number} port */
function portFree(port) {
  return new Promise((done) => {
    const server = net.createServer();
    server.once('error', () => done(false));
    server.once('listening', () => server.close(() => done(true)));
    server.listen(port, '127.0.0.1');
  });
}

/** @param {string} url @param {number} ms */
async function waitFor(url, ms) {
  const end = Date.now() + ms;
  let last = '';
  while (Date.now() < end) {
    try {
      const response = await fetch(url);
      if (response.status < 500) return;
      last = `HTTP ${response.status}`;
    } catch (error) {
      last = String(error);
    }
    await new Promise((r) => setTimeout(r, 500));
  }
  throw new Error(`${url} antwortet nicht (${last})`);
}

/** @param {string[]} args @param {Record<string, string>} env */
function manage(args, env) {
  const result = spawnSync(PYTHON, [MANAGE, ...args], { cwd: ROOT, env, encoding: 'utf8' });
  if (result.status !== 0) throw new Error(`manage.py ${args[0]}: ${result.stderr || result.stdout}`);
}

/** Server in eigener Prozessgruppe - beim Ende geht die ganze Gruppe, auch Kinder (Autoreloader, esbuild). */
function start(/** @type {string} */ command, /** @type {string[]} */ args, /** @type {Record<string, string>} */ env, /** @type {string[]} */ log) {
  const child = spawn(command, args, { cwd: ROOT, env, detached: true, stdio: ['ignore', 'pipe', 'pipe'] });
  const keep = (/** @type {Buffer} */ chunk) => {
    log.push(chunk.toString());
    if (log.length > 200) log.shift();
  };
  child.stdout?.on('data', keep);
  child.stderr?.on('data', keep);
  return child;
}

function stop(/** @type {import('node:child_process').ChildProcess | null} */ child) {
  if (!child?.pid || child.exitCode !== null) return;
  try {
    process.kill(-child.pid, 'SIGTERM');
  } catch {
    // schon weg
  }
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  const files = findTests().filter((t) => !args.only || t.owner === args.only);
  if (!files.length) {
    console.log(args.only ? `Keine Browser-Tests für ${args.only}.` : 'Keine Browser-Tests gefunden.');
    return;
  }
  if (!existsSync(PYTHON)) throw new Error('Kein Python-venv (.venv) - siehe docs/backend/entwicklung.md.');
  const apiPort = Number(process.env.BROWSER_TEST_API_PORT || 8093);
  const port = Number(process.env.BROWSER_TEST_PORT || 5193);
  for (const p of [apiPort, port]) if (!(await portFree(p))) throw new Error(`Port ${p} ist belegt (BROWSER_TEST_API_PORT/BROWSER_TEST_PORT).`);

  const data = mkdtempSync(join(tmpdir(), 'modulstack-browser-'));
  const env = {
    ...process.env,
    MODULSTACK_DATA_DIR: data,
    MODULSTACK_API_PORT: String(apiPort),
    MODULSTACK_VITE_CACHE: join(data, 'vite-cache'),
    MODULSTACK_DEMO: '',
    MODULSTACK_PUBLIC_URL: '',
    PYTHONDONTWRITEBYTECODE: '1'
  };
  /** @type {string[]} */
  const log = [];
  /** @type {import('node:child_process').ChildProcess | null} */
  let django = null;
  /** @type {import('node:child_process').ChildProcess | null} */
  let vite = null;
  let failed = 0;
  const cleanup = () => {
    stop(vite);
    stop(django);
  };
  process.on('SIGINT', () => {
    cleanup();
    process.exit(130);
  });

  const require = createRequire(import.meta.url);
  const { chromium } = require('playwright-core');
  /** @type {import('playwright-core').Browser | null} */
  let browser = null;
  try {
    console.log(`→ Wegwerf-Datenbank in ${data}`);
    manage(['migrate', '--no-input', '-v', '0'], env);
    manage(['shell', '-c',
      `from django.contrib.auth import get_user_model as g; g().objects.create_superuser(${JSON.stringify(USER)}, password=${JSON.stringify(PASSWORD)})`], env);
    console.log(`→ Django auf ${apiPort}, Vite auf ${port}`);
    django = start(PYTHON, [MANAGE, 'runserver', `127.0.0.1:${apiPort}`, '--noreload'], env, log);
    vite = start(join(ROOT, 'node_modules/.bin/vite'), ['dev', '--host', '127.0.0.1', '--port', String(port), '--strictPort'], env, log);
    const base = `http://127.0.0.1:${port}`;
    await waitFor(`http://127.0.0.1:${apiPort}/api/auth/config`, 60_000);
    await waitFor(`${base}/api/auth/config`, 60_000);

    browser = await chromium.launch({ headless: !args.headed, executablePath: process.env.BROWSER_TEST_CHROMIUM || undefined });
    // Einmal vorab laden: der erste Aufruf übersetzt alles, das soll keinem Test die Frist kosten.
    {
      const context = await browser.newContext({ baseURL: base });
      const api = await login(context, base);
      // Die Einrichtung (Lizenz bestätigen) stünde sonst vor jeder Seite.
      await api('POST', '/api/license/accept');
      const page = await context.newPage();
      await page.goto('/dashboard', { waitUntil: 'networkidle', timeout: 180_000 });
      await context.close();
    }

    for (const { owner, file } of files) {
      const { tests } = await import(pathToFileURL(file).href);
      for (const test of tests ?? []) {
        const label = `${owner}: ${test.name}`;
        const context = await browser.newContext({ baseURL: base, viewport: test.viewport ?? { width: 1280, height: 800 }, locale: 'de-DE' });
        const api = await login(context, base);
        const page = await context.newPage();
        /** @type {string[]} */
        const steps = [];
        const started = Date.now();
        try {
          await test.run({ page, context, base, api, step: (/** @type {string} */ s) => steps.push(s) });
          console.log(`  ✓ ${label} (${((Date.now() - started) / 1000).toFixed(1)} s)`);
        } catch (error) {
          failed++;
          const shot = join(data, `fehler-${owner}-${failed}.png`);
          await page.screenshot({ path: shot }).catch(() => undefined);
          console.log(`  ✗ ${label}`);
          if (steps.length) console.log(`      zuletzt: ${steps.at(-1)}`);
          console.log(`      ${String(error instanceof Error ? error.message : error).split('\n').slice(0, 6).join('\n      ')}`);
          console.log(`      Bildschirmfoto: ${relative(ROOT, shot).startsWith('..') ? shot : relative(ROOT, shot)}`);
        }
        await context.close();
      }
    }
  } catch (error) {
    failed++;
    console.error(String(error instanceof Error ? error.message : error));
    if (log.length) console.error(log.slice(-20).join(''));
  } finally {
    await browser?.close();
    cleanup();
    await new Promise((r) => setTimeout(r, 300));
    if (args.keep || failed) console.log(`Datenordner bleibt: ${data}`);
    else rmSync(data, { recursive: true, force: true });
  }
  console.log(failed ? `${failed} gescheitert.` : 'Alle Browser-Tests grün.');
  if (failed) process.exitCode = 1;
}

/**
 * Anmelden über die API (wie `npm run a11y`) und einen Helfer für weitere Aufrufe zurückgeben.
 * @param {import('playwright-core').BrowserContext} context
 * @param {string} base
 */
export async function login(context, base) {
  await context.request.get(`${base}/api/auth/config`);
  const csrf = async () => (await context.storageState()).cookies.find((c) => c.name === 'csrftoken')?.value ?? '';
  const response = await context.request.post(`${base}/api/auth/login`, {
    data: { username: USER, password: PASSWORD },
    headers: { 'X-CSRFToken': await csrf(), Referer: `${base}/login` }
  });
  if (!response.ok()) throw new Error(`Anmeldung gescheitert (${response.status()})`);
  return async (/** @type {string} */ method, /** @type {string} */ path, /** @type {unknown} */ body = undefined) => {
    const r = await context.request.fetch(`${base}${path}`, {
      method,
      data: body === undefined ? undefined : body,
      headers: { 'X-CSRFToken': await csrf(), Referer: `${base}/` }
    });
    if (!r.ok()) throw new Error(`${method} ${path}: ${r.status()}`);
    return r.json().catch(() => null);
  };
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  main().catch((error) => {
    console.error(error instanceof Error ? error.message : error);
    process.exit(2);
  });
}
