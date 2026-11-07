import { existsSync, mkdirSync, mkdtempSync, readFileSync, readdirSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { describe, expect, it } from 'vitest';
import { addToProduct, compatible, parseArgs, placesOf, run, scaffoldExtension, scaffoldModule } from './scaffold.mjs';

/** Ein Mini-Repo mit Core, einem Modul `crm` (mit Platz und Erweiterung) und einem Produkt. */
function repo(): string {
  const root = mkdtempSync(join(tmpdir(), 'neu-'));
  const files: Record<string, string> = {
    'core/core.json': JSON.stringify({ name: 'core', version: '1.3.1' }),
    'LICENSE': 'GNU AFFERO GENERAL PUBLIC LICENSE\n',
    'modules/crm/module.json': JSON.stringify({ name: 'crm', label: 'CRM', version: '0.6.0', requires_core: '>=1.0,<2.0' }),
    'modules/crm/frontend/pages/OrganizationPage.svelte': '<Contributions name="crm.organization.actions" props={{ id }} />',
    'modules/crm/frontend/pages/SettingsPage.svelte': '<Contributions\n  name="crm.settings" only={bereich} />',
    'modules/crm/extensions/nocodb/extension.json': '{}',
    'products/prod/product.json': '{\n  "name": "prod",\n  "modules": [\n    "crm",\n    "kpi", "ki"\n  ],\n  "required": []\n}\n'
  };
  for (const [path, text] of Object.entries(files)) {
    mkdirSync(dirname(join(root, path)), { recursive: true });
    writeFileSync(join(root, path), text);
  }
  return root;
}

const read = (root: string, path: string) => readFileSync(join(root, path), 'utf8');

describe('npm run neu -- modul', () => {
  it('legt das Gerüst an und trägt es ins Produkt ein', () => {
    const root = repo();
    const { files, hints } = scaffoldModule(root, 'kunde_mueller', { label: 'Müller', product: 'prod', author: 'Test', year: 2026 });
    for (const path of [
      'module.json', 'COPYRIGHT.md', 'LICENSE', '__init__.py', 'public/__init__.py', 'extensions/__init__.py',
      'backend/__init__.py', 'backend/apps.py', 'backend/models.py', 'backend/migrations/__init__.py',
      'backend/tables.py', 'backend/api.py', 'backend/backup.py', 'backend/messages.py', 'backend/test_api.py',
      'frontend/module.ts', 'frontend/messages.ts', 'frontend/api.ts', 'frontend/components/KundeMuellerLayout.svelte',
      'frontend/pages/KundeMuellerPage.svelte', 'frontend/pages/SettingsPage.svelte',
      'routes/+layout.svelte', 'routes/+page.svelte', 'routes/einstellungen/+page.svelte'
    ]) {
      expect(files).toContain(`modules/kunde_mueller/${path}`);
    }
    const spec = JSON.parse(read(root, 'modules/kunde_mueller/module.json'));
    expect(spec).toMatchObject({ name: 'kunde_mueller', label: 'Müller', version: '0.1.0', stage: 'beta', requires_core: '>=1.3,<2.0', depends_on: [] });
    expect(spec.npm_dependencies).toContain('@lucide/svelte');
    // Anmeldung im Backend unter der Kennung des Moduls, Tabelle mit Zusatzfeldern.
    expect(read(root, 'modules/kunde_mueller/backend/apps.py')).toMatch(/register_router\("\/kunde_mueller", router, module="kunde_mueller"\)/);
    expect(read(root, 'modules/kunde_mueller/backend/tables.py')).toMatch(/"kunde_mueller_entries": Table\([\s\S]*customizable=True/);
    // Routen nur über den Alias, Texte unter der Kennung, Einstellungen mit dem Schalter der Erweiterungen.
    expect(read(root, 'modules/kunde_mueller/routes/+page.svelte')).toMatch(/#modules\/kunde_mueller\/frontend\/pages\/KundeMuellerPage\.svelte/);
    expect(read(root, 'modules/kunde_mueller/frontend/messages.ts')).not.toMatch(/'(?!kunde_mueller\.)[a-z_]+\.[a-z.]+': /);
    expect(read(root, 'modules/kunde_mueller/frontend/pages/SettingsPage.svelte')).toContain('<ModuleExtensions module="kunde_mueller" />');
    expect(read(root, 'modules/kunde_mueller/frontend/pages/KundeMuellerPage.svelte')).toContain('<Contributions name="kunde_mueller.actions" />');
    // Das Produkt behält seine Form und bekommt das Modul hinten an.
    const product = read(root, 'products/prod/product.json');
    expect(JSON.parse(product).modules).toEqual(['crm', 'kpi', 'ki', 'kunde_mueller']);
    expect(product).toContain('"kpi", "ki",\n    "kunde_mueller"\n  ]');
    expect(hints.join('\n')).toMatch(/makemigrations kunde_mueller/);
  });

  it('lehnt ungültige und vergebene Namen ab, ohne etwas anzulegen', () => {
    const root = repo();
    for (const [name, grund] of [
      ['Gross', /kein gültiger Name/],
      ['x', /kein gültiger Name/],
      ['1abc', /kein gültiger Name/],
      ['mit-strich', /kein gültiger Name/],
      ['t_fahrzeuge', /eigenen Tabellen/],
      ['a__b', /zwei _/],
      ['class', /Schlüsselwort/],
      ['crm', /gibt es schon/],
      ['settings', /bedient der Core/],
      ['auth', /Django-App/],
      ['crm_nocodb', /Label einer Erweiterung/],
      ['prod', /Produkt/]
    ] as const) {
      expect(() => scaffoldModule(root, name, { author: 'Test' }), name).toThrow(grund);
    }
    expect(readdirSync(join(root, 'modules'))).toEqual(['crm']);
    expect(() => scaffoldModule(root, 'neu_da', { product: 'fehlt', author: 'Test' })).toThrow(/fehlt\/product.json/);
    expect(existsSync(join(root, 'modules/neu_da'))).toBe(false);
  });

  it('trägt kein Modul doppelt ein', () => {
    const root = repo();
    expect(addToProduct(root, 'prod', 'crm')).toBe(false);
    expect(read(root, 'products/prod/product.json')).not.toContain('"crm",\n    "crm"');
  });
});

describe('npm run neu -- erweiterung', () => {
  it('legt die Erweiterung mit Beitrag zum Platz und Test „aus heißt aus“ an', () => {
    const root = repo();
    const { files } = scaffoldExtension(root, 'crm.beispiel', { place: 'crm.organization.actions' });
    const base = 'modules/crm/extensions/beispiel';
    for (const path of [
      'extension.json', '__init__.py', 'backend/__init__.py', 'backend/apps.py', 'backend/api.py', 'backend/receivers.py',
      'backend/messages.py', 'backend/test_beispiel.py', 'frontend/extension.ts', 'frontend/messages.ts', 'frontend/BeispielButton.svelte'
    ]) {
      expect(files).toContain(`${base}/${path}`);
    }
    // Das Paket `extensions` fehlte im Modul - es wird mit angelegt.
    expect(files).toContain('modules/crm/extensions/__init__.py');
    expect(JSON.parse(read(root, `${base}/extension.json`))).toMatchObject({
      name: 'beispiel', module: 'crm', requires_core: '>=1.3,<2.0', requires_module: '>=0.6,<1.0'
    });
    const apps = read(root, `${base}/backend/apps.py`);
    expect(apps).toContain('label = "crm_beispiel"');
    expect(apps).toMatch(/connect_receiver\(user_logged_in, on_login, module=module/);
    // Ein direktes Verbinden lässt `test_receivers.py` scheitern - auch in einem Kommentar.
    expect(apps).not.toContain('.connect(');
    expect(read(root, `${base}/backend/test_beispiel.py`)).toMatch(/def test_aus_heisst_aus/);
    expect(read(root, `${base}/frontend/extension.ts`)).toMatch(/'crm\.organization\.actions': \(\) => import\('\.\/BeispielButton\.svelte'\)/);
    expect(read(root, `${base}/frontend/extension.ts`)).toContain("extends: 'crm'");
  });

  it('ohne --platz steht der Beitrag auskommentiert da, mit den Plätzen des Moduls', () => {
    const root = repo();
    scaffoldExtension(root, 'crm.ruhig');
    const text = read(root, 'modules/crm/extensions/ruhig/frontend/extension.ts');
    expect(text).toContain('Angeboten: crm.organization.actions, crm.settings');
    expect(text).toMatch(/\/\/ 'crm\.organization\.actions': \(\) => import/);
  });

  it('lehnt unbekannte Module, Plätze und vorhandene Erweiterungen ab', () => {
    const root = repo();
    expect(() => scaffoldExtension(root, 'gibtsnicht.x1')).toThrow(/gibt es nicht/);
    expect(() => scaffoldExtension(root, 'crm')).toThrow(/<modul>\.<name>/);
    expect(() => scaffoldExtension(root, 'crm.nocodb')).toThrow(/gibt es schon/);
    expect(() => scaffoldExtension(root, 'crm.t_x')).toThrow(/eigenen Tabellen/);
    expect(() => scaffoldExtension(root, 'crm.neu', { place: 'crm.gibtsnicht' })).toThrow(/Vorhanden: crm\.organization\.actions, crm\.settings/);
    expect(existsSync(join(root, 'modules/crm/extensions/neu'))).toBe(false);
  });
});

describe('Aufruf', () => {
  it('liest Befehl und Optionen', () => {
    expect(parseArgs(['modul', 'x_y', '--label', 'X Y', '--produkt', 'prod'])).toEqual({
      kind: 'modul', name: 'x_y', options: { label: 'X Y', product: 'prod' }
    });
    expect(() => parseArgs(['paket', 'x'])).toThrow(/Aufruf/);
    expect(() => parseArgs(['modul', 'xy', '--farbe', 'rot'])).toThrow(/Unbekannte/);
    expect(() => parseArgs(['modul', 'xy', '--platz', 'crm.settings'])).toThrow(/nur für eine Erweiterung/);
    expect(() => parseArgs(['erweiterung', 'crm.xy', '--produkt', 'prod'])).toThrow(/kommt mit ihrem Modul/);
    expect(run(['erweiterung', 'crm.via_run'], repo()).files.length).toBeGreaterThan(5);
  });

  it('Versionen und Plätze', () => {
    expect(compatible('1.3.1')).toBe('>=1.3,<2.0');
    expect(compatible('0.6.0')).toBe('>=0.6,<1.0');
    expect(placesOf(repo(), 'crm')).toEqual(['crm.organization.actions', 'crm.settings']);
  });
});
