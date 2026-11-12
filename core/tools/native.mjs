#!/usr/bin/env node
/**
 * Der Rust-Teil des Core (`core/native/`, Plan `docs/roadmap/v1-3-10/rust.md`).
 *
 *   npm run native              bauen und ins .venv legen (Entwicklung, `maturin develop --release`)
 *   npm run native -- check     cargo fmt --check, clippy -D warnings, cargo test (Teil von `npm run check`)
 *   npm run native -- fuzz [SEKUNDEN]   jeden Parser fuzzen (Vorgabe 60 s je Ziel; Nightly und cargo-fuzz)
 *   npm run native -- wheels [ORDNER]   Pakete fuer Linux amd64 und arm64 bauen (beim Freigeben),
 *                               nach ORDNER (Vorgabe build/native/) - dazu das Programm des Update-Dienstes
 *                               als `modulstack-update-tool-x86_64` und `-aarch64` (cargo-zigbuild, glibc 2.17)
 *
 * Rust kommt ueber rustup (am Mac: `brew install rustup`, keg-only - der Pfad wird hier ergaenzt).
 */
import { spawnSync } from 'node:child_process';
import { copyFileSync, existsSync, mkdirSync } from 'node:fs';
import { homedir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..', '..');
const NATIVE = join(ROOT, 'core', 'native');
const VENV = join(ROOT, '.venv');
export const TARGETS = ['x86_64-unknown-linux-gnu', 'aarch64-unknown-linux-gnu'];

/** PATH mit den ueblichen Orten von cargo - rustup aus Homebrew ist nicht verlinkt. */
export function rustPath(env = process.env) {
  const extra = [join(homedir(), '.cargo', 'bin'), '/opt/homebrew/opt/rustup/bin', '/usr/local/opt/rustup/bin'];
  return [...extra.filter((p) => existsSync(p)), env.PATH ?? ''].join(':');
}

function run(cmd, args, cwd = NATIVE) {
  // Die venv zuerst: maturin sucht `zig` als `python3 -m ziglang` - nur die venv hat es
  // (requirements-build.txt), ein python3 von Homebrew davor liesse den Bau scheitern.
  const env = { ...process.env, PATH: `${join(VENV, 'bin')}:${rustPath()}`, VIRTUAL_ENV: VENV };
  const result = spawnSync(cmd, args, { cwd, env, stdio: 'inherit' });
  if (result.error) {
    console.error(`${cmd} fehlt: ${result.error.message}. Rust: brew install rustup && rustup default stable`);
    process.exit(1);
  }
  if (result.status !== 0) process.exit(result.status ?? 1);
}

const what = process.argv[2] ?? 'develop';
const maturin = join(VENV, 'bin', 'maturin');

if (what === 'check') {
  run('cargo', ['fmt', '--all', '--check']);
  run('cargo', ['clippy', '--workspace', '--all-targets', '--', '-D', 'warnings']);
  // Die Erweiterung (cdylib) linkt am Mac nur ueber maturin - getestet wird die Logik.
  run('cargo', ['test', '-p', 'modulstack_safe', '--quiet']);
  console.log('Rust: fmt, clippy und Tests gruen.');
} else if (what === 'develop') {
  run(maturin, ['develop', '--release']);
  // Das Programm des Update-Dienstes fuer diesen Rechner - fuer die Vergleichstests (`test_update_tool.py`).
  run('cargo', ['build', '--release', '--quiet', '-p', 'modulstack_update']);
} else if (what === 'fuzz') {
  const seconds = String(Number(process.argv[3] ?? 60));
  for (const target of ['csv', 'xlsx', 'xml_scan', 'vcard', 'docx', 'sshsig', 'update']) {
    console.log(`→ Fuzzing ${target} (${seconds} s)`);
    run('cargo', ['+nightly', 'fuzz', 'run', target, '--', `-max_total_time=${seconds}`, '-max_len=8192'], join(NATIVE));
  }
} else if (what === 'wheels') {
  const out = resolve(process.argv[3] ?? join(ROOT, 'build', 'native'));
  mkdirSync(out, { recursive: true });
  for (const target of TARGETS) {
    run(maturin, ['build', '--release', '--zig', '--target', target, '--out', out]);
    // Das Programm fuer root: gegen glibc 2.17 gelinkt wie die Pakete, laeuft also auf jedem Debian.
    run(join(VENV, 'bin', 'cargo-zigbuild'), ['zigbuild', '--release', '-p', 'modulstack_update', '--target', `${target}.2.17`]);
    const arch = target.split('-')[0];
    copyFileSync(join(NATIVE, 'target', target, 'release', 'modulstack-update-tool'), join(out, `modulstack-update-tool-${arch}`));
  }
} else {
  console.error(`Unbekannt: ${what} (develop, check, wheels)`);
  process.exit(2);
}
