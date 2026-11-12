/**
 * Die Doku bauen oder ansehen: `npm run docs` / `npm run docs:build` (`mkdocs build --strict`).
 *
 * Genommen wird die `mkdocs.yml` des Produkts (`products/<p>/mkdocs.yml`, die WebSuite erbt den Core und
 * setzt ihre Seiten darüber), sonst die des Core (`core/mkdocs.yml`) - so baut auch die veröffentlichte
 * Kopie des Core (`websuite-io/modulstack`, nur `products/starter/`) ihre Doku.
 */
import { spawnSync } from 'node:child_process';
import { existsSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { productFolder } from './brand.mjs';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..', '..');

/** @param {string} root */
export function docsConfig(root) {
  const product = productFolder(root);
  const own = product ? join('products', product, 'mkdocs.yml') : '';
  return own && existsSync(join(root, own)) ? own : join('core', 'mkdocs.yml');
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const serve = process.argv[2] === 'serve';
  const args = serve ? ['serve', '-f', docsConfig(ROOT), '-a', '127.0.0.1:8001'] : ['build', '--strict', '-f', docsConfig(ROOT)];
  const result = spawnSync(join(ROOT, '.venv', 'bin', 'mkdocs'), args, { cwd: ROOT, stdio: 'inherit' });
  process.exit(result.status ?? 1);
}
