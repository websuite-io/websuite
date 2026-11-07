import { mkdirSync, mkdtempSync, readFileSync, existsSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { describe, expect, it } from 'vitest';
import { syncRoutes, TARGET_DIR } from './sync-routes.mjs';

function repo(files: Record<string, string>): string {
  const root = mkdtempSync(join(tmpdir(), 'routes-'));
  for (const [path, text] of Object.entries(files)) {
    mkdirSync(dirname(join(root, path)), { recursive: true });
    writeFileSync(join(root, path), text);
  }
  return root;
}

// Ein Alias aus dem Core: die Schichtprüfung liest auch Testdateien des Core.
const PAGE = "<script>import P from '#core/shell/ErrorPanel.svelte';</script><P />";

describe('Routen der Module', () => {
  it('spiegelt unter den Namen des Moduls und räumt Verwaistes weg', () => {
    const root = repo({
      'modules/demo/routes/+page.svelte': PAGE,
      'modules/demo/routes/[id]/+page.svelte': PAGE,
      [`${TARGET_DIR}/alt/+page.svelte`]: 'weg'
    });
    syncRoutes(root);
    expect(readFileSync(join(root, TARGET_DIR, 'demo/[id]/+page.svelte'), 'utf8')).toBe(PAGE);
    expect(existsSync(join(root, TARGET_DIR, 'alt'))).toBe(false);
    // Ein zweiter Lauf ändert nichts.
    expect(syncRoutes(root)).toEqual([]);
  });

  it('lehnt relative Importe ab - die Datei wird kopiert', () => {
    const root = repo({ 'modules/demo/routes/+page.svelte': "<script>import P from '../frontend/P.svelte';</script>" });
    expect(() => syncRoutes(root)).toThrow(/nicht relativ/);
  });

  it('spiegelt die Seiten einer Erweiterung unter ihr Modul', () => {
    const root = repo({
      'modules/demo/routes/+page.svelte': PAGE,
      'modules/demo/extensions/extra/routes/extra/[id]/+page.svelte': PAGE
    });
    syncRoutes(root);
    expect(readFileSync(join(root, TARGET_DIR, 'demo/extra/[id]/+page.svelte'), 'utf8')).toBe(PAGE);
  });

  it('Modul und Erweiterung können nicht dieselbe Adresse belegen', () => {
    const root = repo({
      'modules/demo/routes/extra/+page.svelte': PAGE,
      'modules/demo/extensions/extra/routes/extra/+page.svelte': PAGE
    });
    expect(() => syncRoutes(root)).toThrow(/dieselbe Adresse/);
  });

  it('ein Modul kann keine Adresse des Core belegen', () => {
    const root = repo({ 'modules/settings/routes/+page.svelte': PAGE });
    expect(() => syncRoutes(root)).toThrow(/bedient der Core selbst/);
  });
});
