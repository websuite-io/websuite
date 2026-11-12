import { describe, expect, it } from 'vitest';
import {
  GREEN,
  RED,
  YELLOW,
  currentVersion,
  endpointPattern,
  evaluate,
  expandConstants,
  formatOverview,
  offTestFor,
  openPoints,
  parseArgs,
  satisfies,
  untested,
  versionFolders
} from './reife.mjs';

const PAGE = '# X\n\n**Aktuelle Version:** v0.3.0 (Beta)\n';

function input(overrides: Record<string, unknown> = {}) {
  return {
    name: 'x',
    manifest: { version: '0.3.0', stage: 'beta', requires_core: '>=1.3,<2.0', npm_dependencies: ['svelte-sonner'] },
    packages: new Set(['svelte-sonner']),
    coreVersion: '1.3.1',
    docs: {
      index: PAGE,
      roadmapIndex: PAGE,
      versionPage: '# 0.3\n\n## Neu in dieser Version\n\n- **Neu:** a\n',
      hilfe: '# So geht’s',
      plan10: '| Punkt | Status |\n|---|---|\n| a | ✅ |\n'
    },
    moduleTs: "register({ help: { '/x': 'module/x/hilfe/' }, onboarding: [{ id: 'x.anlegen', title: 'x.t', href: '/x' }] })",
    i18n: { frontend: 0, server: 0 },
    tests: [
      { path: 'backend/test_api.py', text: 'BASE = "/api/x"\nclient.get(f"{BASE}/items/{item.id}")\nclient.post("/api/x/items")', extension: null },
      { path: 'extensions/y/backend/test_y.py', text: 'def test_aus_heisst_aus():\n    write_state(d, ModuleState(m, frozenset({"x.y"})))', extension: 'x.y' }
    ],
    counts: { backend: 3, frontend: 2 },
    extensions: ['x.y'],
    hasFrontend: true,
    hasBackend: true,
    registry: {
      endpoints: [
        { module: 'x', method: 'GET', path: '/api/x/items/{item_id}', public: false },
        { module: 'x', method: 'POST', path: '/api/x/items', public: false },
        { module: 'other', method: 'GET', path: '/api/other', public: false }
      ],
      tables: [{ name: 'x_items', module: 'x' }, { name: 'x_y_links', module: 'x.y' }],
      backups: [{ module: 'x', tables: ['x_items'] }, { module: 'x.y', tables: ['x_y_links'] }],
      demo: ['x'],
      search: ['x'],
      load_checks: ['x'],
      contract: { anonymous: [], team: [['POST', '/api/x/items']] }
    },
    ...overrides
  };
}

const row = (result: ReturnType<typeof evaluate>, key: string) => result.rows.find((r) => r.key === key)!;

describe('Reife-Prüfung', () => {
  it('liest Bereiche, Versionen und Tabellen', () => {
    expect(satisfies('1.3.1', '>=1.3,<2.0')).toBe(true);
    expect(satisfies('1.2.9', '>=1.3,<2.0')).toBe(false);
    expect(satisfies('2.0.0', '>=1.0,<2.0')).toBe(false);
    expect(satisfies('1.0.0', 'kaputt')).toBe(false);
    expect(versionFolders('0.8.0')).toEqual(['v0-8-0', 'v0-8']);
    expect(versionFolders('0.4.1')).toEqual(['v0-4-1']);
    expect(currentVersion('**Aktuelle Version:** v0.8.0 (Beta)')).toEqual({ version: '0.8.0', stage: 'Beta' });
    expect(currentVersion('nichts')).toBeNull();
    expect(openPoints('| a | ○ |\n| b | ◐ halb |\n| c | ✅ |\n|---|---|\n| Status | x |')).toEqual({ open: 1, half: 1, done: 1 });
  });

  it('findet Endpunkte in Tests, auch über Konstanten und f-Strings', () => {
    expect(endpointPattern('/api/x/items/{id}').test('f"/api/x/items/{row.id}"')).toBe(true);
    expect(endpointPattern('/api/x/items/{id}').test('`/api/x/items/${id}`')).toBe(true);
    // Platzhalter mit Anführungszeichen (gefunden 30.10.2026).
    expect(endpointPattern('/api/x/items/{id}/copy').test(`f"/api/x/items/{vorlage['id']}/copy"`)).toBe(true);
    expect(endpointPattern('/api/x/items/{id}/copy').test('`/api/x/items/${row["id"]}/copy`')).toBe(true);
    expect(endpointPattern('/api/x/items/{id}/copy').test(`f"/api/x/items/{vorlage['id']}/other"`)).toBe(false);
    // `/api/x` ist nicht getestet, nur weil `/api/x/items` es ist.
    expect(endpointPattern('/api/x').test('"/api/x/items"')).toBe(false);
    expect(endpointPattern('/api/x').test('"/api/x?q=1"')).toBe(true);
    expect(expandConstants('BASE = "/api/x"\nget(f"{BASE}/a")')).toContain('"/api/x/a"');
    expect(expandConstants("const URL = '/api/y';\nget(`${URL}/b`)")).toContain('/api/y/b');
    expect(untested([{ path: '/api/x/a' }, { path: '/api/x/b' }], ['BASE = "/api/x"\nf"{BASE}/a"'])).toEqual(['/api/x/b']);
  });

  it('erkennt den Test „aus heißt aus“ einer Erweiterung', () => {
    expect(offTestFor('x.y', [{ path: 't.py', text: 'write_state(..., frozenset({"x.y"}))', extension: null }])).toBe(true);
    expect(offTestFor('x.y', [{ path: 't.py', text: 'def test_abgeschaltet_antwortet_nichts(): ...', extension: 'x.y' }])).toBe(true);
    expect(offTestFor('x.y', [{ path: 't.py', text: '"x.y" kommt vor, schaltet aber nichts', extension: null }])).toBe(false);
  });

  it('ein vollständiges Modul ist bereit, nur die Version ist noch gelb', () => {
    const result = evaluate(input());
    expect(result.rows.filter((r) => r.status !== GREEN).map((r) => r.key)).toEqual(['version']);
    expect(result.ready).toBe(true);
    expect(result.score).toEqual({ green: result.rows.length - 1, yellow: 0, red: 0 });
  });

  it('ohne erste Schritte ist das Onboarding gelb', () => {
    const result = evaluate(input({ moduleTs: "register({ help: { '/x': 'module/x/hilfe/' } })" }));
    expect(result.rows.find((r) => r.key === 'onboarding')).toMatchObject({ status: YELLOW });
    const leer = evaluate(input({ moduleTs: "register({ help: { '/x': 'module/x/hilfe/' }, onboarding: [] })" }));
    expect(leer.rows.find((r) => r.key === 'onboarding')).toMatchObject({ status: YELLOW });
  });

  it('ein System-Modul braucht nur hilfe.md', () => {
    const base = input({ moduleTs: 'register({})' });
    const system = evaluate({ ...base, manifest: { ...base.manifest, kind: 'system' } });
    expect(row(system, 'help').status).toBe(GREEN);
    expect(row(evaluate(base), 'help').status).toBe(YELLOW);
  });

  it('meldet, was fehlt - gelb oder rot', () => {
    const result = evaluate(
      input({
        manifest: { version: '0.3.0', stage: 'beta', requires_core: '>=2.0', npm_dependencies: ['gibtsnicht'] },
        docs: { index: '**Aktuelle Version:** v0.2.0 (Beta)', roadmapIndex: PAGE, versionPage: '# ohne', hilfe: null, plan10: '| a | ○ |' },
        moduleTs: 'register({})',
        i18n: { frontend: 2, server: 1 },
        extensions: ['x.y', 'x.z']
      })
    );
    expect(row(result, 'manifest').status).toBe(RED);
    expect(row(result, 'manifest').detail).toMatch(/passt nicht.*gibtsnicht/);
    expect(row(result, 'docs').status).toBe(RED);
    expect(row(result, 'release-notes').status).toBe(YELLOW);
    expect(row(result, 'help').detail).toMatch(/help.*hilfe\.md/);
    expect(row(result, 'i18n').status).toBe(RED);
    expect(row(result, 'extensions').detail).toMatch(/ohne Test: x\.z/);
    expect(row(result, 'plan').detail).toBe('1 offen, 0 halb, 0 erledigt');
    expect(result.ready).toBe(false);
  });

  it('Registry: Endpunkte ohne Test, Sicherung, Vertrag, Demo, Suche', () => {
    const registry = {
      ...input().registry,
      endpoints: [...input().registry.endpoints, { module: 'x', method: 'GET', path: '/api/x/open', public: true }],
      backups: [{ module: 'x', tables: ['x_items'] }],
      demo: [],
      search: [],
      load_checks: [],
      contract: { anonymous: [], team: [['GET', '/api/x/weg']] }
    };
    const result = evaluate(input({ registry }));
    expect(row(result, 'endpoints').detail).toMatch(/2 von 3 - ohne: \/api\/x\/open/);
    expect(row(result, 'endpoints').status).toBe(RED);
    expect(row(result, 'contract').detail).toMatch(/1 offene ohne Eintrag.*GET \/api\/x\/weg/);
    expect(row(result, 'backup').detail).toMatch(/1 von 2 Tabellen - ohne: x_y_links/);
    expect(row(result, 'demo').status).toBe(YELLOW);
    expect(row(result, 'search').status).toBe(YELLOW);
    expect(row(result, 'load').status).toBe(YELLOW);
  });

  it('ohne stage gilt Release - nicht bereit ist dann rot', () => {
    const result = evaluate(input({ manifest: { version: '0.3.0', requires_core: '>=1.3', npm_dependencies: [] }, i18n: { frontend: 1, server: 0 } }));
    expect(result.claimsRelease).toBe(true);
    expect(row(result, 'stage').status).toBe(RED);
    expect(row(result, 'stage').detail).toMatch(/ohne `stage`/);
    // Die Doku sagt Beta, module.json (ohne stage) Release.
    expect(row(result, 'docs').status).toBe(RED);
  });

  it('ohne Registry nur die Zeilen aus den Dateien', () => {
    const result = evaluate(input({ registry: null }));
    expect(result.rows.some((r) => r.key === 'backup')).toBe(false);
    expect(result.ready).toBe(true);
  });

  it('Übersicht: bereit zuerst, als Markdown', () => {
    const ready = evaluate(input());
    const not = evaluate(input({ name: 'a', i18n: { frontend: 1, server: 0 } }));
    const text = formatOverview([not, ready], { markdown: true });
    const lines = text.split('\n');
    expect(lines[0]).toMatch(/^\| Modul \| Version \| bereit/);
    expect(lines[2]).toMatch(/^\| x \| 0\.3\.0 \(Beta\) \| ja \| 0 \| 0 \|/);
    expect(lines[3]).toMatch(/^\| a \| .* \| nein \| 0 \| 1 \|/);
  });

  it('liest die Argumente', () => {
    expect(parseArgs(['crm'])).toMatchObject({ all: false, names: ['crm'] });
    expect(parseArgs(['--alle', '--markdown'])).toMatchObject({ all: true, markdown: true });
    expect(() => parseArgs([])).toThrow(/Aufruf/);
    expect(() => parseArgs(['--x'])).toThrow(/Unbekannte Option/);
  });
});
