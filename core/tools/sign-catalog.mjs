/**
 * Einen Katalog signieren: `npm run katalog:sign -- <pfad/katalog.json>` → `katalog.json.sig`.
 *
 * Mit dem privaten Schlüssel aus `MODULSTACK_SIGNING_KEY` (Vorgabe `~/.ssh/modulstack-release`),
 * Zweck `modulstack-katalog`. Den öffentlichen Schlüssel prüft der Server gegen
 * `core/keys/allowed_signers` (`core/backend/platform/signatures.py`). Der private bleibt hier.
 */
import { execFileSync } from 'node:child_process';
import { existsSync, rmSync } from 'node:fs';
import { homedir } from 'node:os';
import { join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

export const NAMESPACE = 'modulstack-katalog';

/** Der Schlüssel zum Signieren - aus der Umgebung, sonst der übliche Ort. */
export function signingKey(env = process.env) {
  return env.MODULSTACK_SIGNING_KEY?.trim() || join(homedir(), '.ssh', 'modulstack-release');
}

/**
 * @param {string} katalogPath
 * @param {string} [key]
 * @returns {string} Pfad der Signatur
 */
export function signCatalog(katalogPath, key = signingKey()) {
  if (!existsSync(key)) throw new Error(`Kein Schlüssel zum Signieren: ${key} (MODULSTACK_SIGNING_KEY)`);
  const sig = `${katalogPath}.sig`;
  // ssh-keygen fragt sonst, ob es eine vorhandene Signatur überschreiben soll.
  rmSync(sig, { force: true });
  execFileSync('ssh-keygen', ['-q', '-Y', 'sign', '-f', key, '-n', NAMESPACE, katalogPath], { stdio: ['ignore', 'ignore', 'pipe'] });
  return sig;
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const path = process.argv[2];
  if (!path) {
    console.error('Aufruf: npm run katalog:sign -- <pfad/katalog.json>');
    process.exit(1);
  }
  try {
    console.log(`Signiert: ${signCatalog(resolve(path))}`);
  } catch (error) {
    console.error(error instanceof Error ? error.message : error);
    process.exit(1);
  }
}
