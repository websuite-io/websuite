import { mkdirSync, mkdtempSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { afterEach, describe, expect, it } from 'vitest';
import { designChain, designPlugin, designSubpath, productDesign, resolveDesignFile } from './design.mjs';

/** Ein Arbeitsordner mit Designs - `files` relativ zur Wurzel. */
function tree(files: Record<string, string>) {
  const root = mkdtempSync(join(tmpdir(), 'design-'));
  for (const [path, content] of Object.entries(files)) {
    mkdirSync(dirname(join(root, path)), { recursive: true });
    writeFileSync(join(root, path), content);
  }
  return root;
}

const STANDARD = {
  'core/designs/standard/design.json': '{"name":"standard","label":"Standard"}',
  'core/designs/standard/app.css': '/* standard */',
  'core/designs/standard/Hint.svelte': '<!-- standard -->',
  'core/designs/standard/ui/button/index.ts': 'export {}',
  'core/designs/standard/ui/button/button.svelte': '<!-- standard -->',
  'core/designs/standard/ui/dialog/index.ts': 'export {}'
};

afterEach(() => {
  delete process.env.MODULSTACK_PRODUCT;
});

describe('designSubpath', () => {
  it('kennt #design/… und die alten Pfade bis 1.3.13', () => {
    expect(designSubpath('#design/ui/button/index.ts')).toBe('ui/button/index.ts');
    expect(designSubpath('#core/design/ui/button/index.ts')).toBe('ui/button/index.ts');
    expect(designSubpath('#core/design/Hint.svelte')).toBe('Hint.svelte');
    expect(designSubpath('#core/design/app.css')).toBe('app.css');
    expect(designSubpath('#core/shell/PageShell.svelte')).toBe('PageShell.svelte');
  });

  it('lässt den Core in Ruhe - auch den Toaster, der kein Baustein ist', () => {
    expect(designSubpath('#core/design/utils.ts')).toBeNull();
    expect(designSubpath('#core/design/ui/sonner/index.ts')).toBeNull();
    expect(designSubpath('#core/shell/Shell.svelte')).toBeNull();
    expect(designSubpath('./button.svelte')).toBeNull();
  });
});

describe('designChain', () => {
  it('ohne Angabe im Produkt gilt standard', () => {
    const root = tree({ ...STANDARD, 'products/p/product.json': '{"name":"p"}' });
    expect(productDesign(root, 'p')).toBe('standard');
    expect(designChain(root, 'p')).toEqual([join(root, 'core/designs/standard')]);
  });

  it('ein Design im Produkt baut auf standard auf, auch ohne extends', () => {
    const root = tree({
      ...STANDARD,
      'products/p/product.json': '{"name":"p","design":"hell"}',
      'products/p/designs/hell/design.json': '{"name":"hell","label":"Hell"}'
    });
    expect(designChain(root, 'p')).toEqual([join(root, 'products/p/designs/hell'), join(root, 'core/designs/standard')]);
  });

  it('folgt extends über mehrere Glieder, das Produkt vor dem Core', () => {
    const root = tree({
      ...STANDARD,
      'core/designs/rund/design.json': '{"name":"rund","label":"Rund"}',
      'products/p/product.json': '{"name":"p","design":"marke"}',
      'products/p/designs/marke/design.json': '{"name":"marke","label":"Marke","extends":"rund"}'
    });
    expect(designChain(root, 'p')).toEqual([
      join(root, 'products/p/designs/marke'),
      join(root, 'core/designs/rund'),
      join(root, 'core/designs/standard')
    ]);
  });

  it('ein Kreis ist ein Fehler, kein stiller Rückfall', () => {
    const root = tree({
      ...STANDARD,
      'products/p/designs/a/design.json': '{"name":"a","label":"A","extends":"b"}',
      'products/p/designs/b/design.json': '{"name":"b","label":"B","extends":"a"}'
    });
    expect(() => designChain(root, 'p', 'a')).toThrow(/Kreis/);
  });

  it('ein unbekanntes Design und ein falscher Name sind Fehler', () => {
    const root = tree({
      ...STANDARD,
      'products/p/designs/x/design.json': '{"name":"y","label":"X"}'
    });
    expect(() => designChain(root, 'p', 'fehlt')).toThrow(/gibt es weder/);
    expect(() => designChain(root, 'p', 'x')).toThrow(/"name"/);
    expect(() => designChain(root, 'p', '../standard')).toThrow(/kein gültiger Name/);
  });
});

describe('resolveDesignFile', () => {
  const root = tree({
    ...STANDARD,
    'products/p/designs/eigen/design.json': '{"name":"eigen","label":"Eigen"}',
    'products/p/designs/eigen/app.css': '/* eigen */',
    'products/p/designs/eigen/ui/button/index.ts': 'export {}',
    'products/p/designs/eigen/ui/button/button.svelte': '<!-- eigen -->'
  });
  const chain = designChain(root, 'p', 'eigen');

  it('die Ersetzung gewinnt, der Rest kommt aus standard', () => {
    expect(resolveDesignFile(chain, 'app.css')).toBe(join(root, 'products/p/designs/eigen/app.css'));
    expect(resolveDesignFile(chain, 'Hint.svelte')).toBe(join(root, 'core/designs/standard/Hint.svelte'));
    expect(resolveDesignFile(chain, 'ui/dialog/index.ts')).toBe(join(root, 'core/designs/standard/ui/dialog/index.ts'));
  });

  it('ein Baustein unter ui/ kommt als ganzer Ordner aus einem Design', () => {
    expect(resolveDesignFile(chain, 'ui/button/button.svelte')).toBe(join(root, 'products/p/designs/eigen/ui/button/button.svelte'));
  });

  it('nichts außerhalb der Designs', () => {
    expect(resolveDesignFile(chain, '../../product.json')).toBeNull();
    expect(resolveDesignFile(chain, 'ui/fehlt/index.ts')).toBeNull();
  });
});

describe('designPlugin', () => {
  it('löst #design/… auf und behält den Anhang', () => {
    const root = tree({
      ...STANDARD,
      'products/p/product.json': '{"name":"p","design":"eigen"}',
      'products/p/designs/eigen/design.json': '{"name":"eigen","label":"Eigen"}',
      'products/p/designs/eigen/app.css': '/* eigen */'
    });
    process.env.MODULSTACK_PRODUCT = 'p';
    const plugin = designPlugin({ root });
    const resolveId = plugin.resolveId as (id: string) => string | null;
    expect(plugin.enforce).toBe('pre');
    expect(resolveId('#design/app.css?inline')).toBe(join(root, 'products/p/designs/eigen/app.css') + '?inline');
    expect(resolveId('#core/design/ui/button/index.ts')).toBe(join(root, 'core/designs/standard/ui/button/index.ts'));
    expect(resolveId('#core/api/db.ts')).toBeNull();
    expect(() => resolveId('#design/ui/fehlt/index.ts')).toThrow(/in keinem Design/);
  });

  it('design erzwingt ein Design - vitest prüft gegen standard', () => {
    const root = tree({
      ...STANDARD,
      'products/p/product.json': '{"name":"p","design":"eigen"}',
      'products/p/designs/eigen/design.json': '{"name":"eigen","label":"Eigen"}',
      'products/p/designs/eigen/app.css': '/* eigen */'
    });
    process.env.MODULSTACK_PRODUCT = 'p';
    const resolveId = designPlugin({ root, design: 'standard' }).resolveId as (id: string) => string | null;
    expect(resolveId('#design/app.css')).toBe(join(root, 'core/designs/standard/app.css'));
  });
});
