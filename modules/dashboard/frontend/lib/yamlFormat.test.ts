import { describe, expect, it } from 'vitest';
import type { RegisteredWidget } from '#core/shell/widgets.ts';
import type { DashboardState } from './layout';
import {
  applyImport,
  carryOver,
  describe as say,
  exportYaml,
  isGlance,
  parseDashboardYaml,
  YAML_MAX_BYTES,
  type ImportReport,
  type ImportResult
} from './yamlFormat';

const load = async () => ({ default: (() => {}) as never });
function w(type: string, extra: Partial<RegisteredWidget> = {}): RegisteredWidget {
  return { type, module: type.split('.')[0], title: type, description: '', icon: 'Box', category: 'info', sizes: ['s', 'm'], load, ...extra };
}

const link = { type: 'url' } as const;
const WIDGETS: RegisteredWidget[] = [
  w('dashboard.clock', { multiple: false, configSchema: { timezones: { type: 'list', of: { type: 'object', fields: { timezone: { type: 'string' }, label: { type: 'string' } } } } } }),
  w('dashboard.links.bookmarks', {
    sizes: ['l', 'm'],
    configSchema: {
      groups: {
        type: 'list',
        of: { type: 'object', fields: { title: { type: 'string' }, links: { type: 'list', of: { type: 'object', fields: { title: { type: 'string' }, url: link } } } } }
      }
    }
  }),
  w('dashboard.web.monitor', { configSchema: { sites: { type: 'list', of: { type: 'object', fields: { title: { type: 'string' }, url: link } } } } }),
  w('dashboard.web.rss', { configSchema: { feeds: { type: 'list', of: { type: 'object', fields: { url: link, title: { type: 'string' } } } }, limit: { type: 'number', min: 1, max: 50 } } }),
  w('dashboard.web.weather', { configSchema: { location: { type: 'string' }, units: { type: 'string', options: ['metric', 'imperial'] } } }),
  w('tickets.nextcloud_deck.tasks', {
    module: 'tickets',
    configSchema: { board: { type: 'string' }, mine: { type: 'boolean' }, token: { type: 'string', secret: true } }
  }),
  w('crm.leads', { config: [{ key: 'limit', label: 'x', type: 'number', min: 1, max: 20 }] }),
  w('scripts.due')
];
const byType = new Map(WIDGETS.map((x) => [x.type, x]));
const ctx = { widgets: WIDGETS, modules: ['dashboard', 'tickets', 'crm', 'scripts'] };

function ok(result: ImportResult): ImportReport {
  if (!result.ok) throw new Error(`erwartet ok, war ${JSON.stringify(result.error)}`);
  return result.report;
}

const STATE: DashboardState = {
  version: 1,
  active: 'b-1',
  boards: [
    {
      id: 'b-1',
      name: 'Übersicht',
      widgets: [
        { id: 'w-1', type: 'tickets.nextcloud_deck.tasks', w: 6, h: 2, config: { title: 'Dustin (Deck)', board: 'Dustin', token: 'GEHEIM-123' } },
        {
          id: 'w-2',
          type: 'dashboard.links.bookmarks',
          w: 12,
          h: 4,
          config: { groups: [{ title: 'Buchhaltung', links: [{ title: 'Qonto', url: 'https://app.qonto.com' }] }] }
        },
        { id: 'w-3', type: 'other.thing', w: 3, h: 2, config: { title: 'Weg', apiKey: 'GEHEIM-456' } }
      ]
    },
    { id: 'b-2', name: 'Zwei', widgets: [{ id: 'w-4', type: 'crm.leads', w: 3, h: 2, config: { limit: 5, junk: 'x' } }] }
  ]
};

describe('Export', () => {
  it('schreibt Typ, Grösse, Titel und Felder flach - ohne Geheimnisse', () => {
    const text = exportYaml(STATE, byType);
    expect(text).toContain('version: 1');
    expect(text).toContain('type: tickets.nextcloud_deck.tasks');
    expect(text).toContain('size: 6x2');
    expect(text).toContain('size: l');
    expect(text).toContain('title: Dustin (Deck)');
    expect(text).toContain('board: Dustin');
    expect(text).toContain('url: https://app.qonto.com');
    expect(text).not.toContain('GEHEIM');
    expect(text).toContain('nicht exportiert (geheim): token');
    // Ohne Definition: keine Einstellungen - welche geheim sind, weiss niemand.
    expect(text).toContain('type: other.thing');
    expect(text).not.toContain('apiKey');
    // Mit Feldern des Dialogs gilt nur, was der Dialog kennt.
    expect(text).toContain('limit: 5');
    expect(text).not.toContain('junk');
  });

  it('nur eine Seite', () => {
    const text = exportYaml(STATE, byType, 'b-2');
    expect(text).toContain('name: Zwei');
    expect(text).not.toContain('Übersicht');
  });

  it('hin und zurück ergibt dieselbe Anordnung', () => {
    const report = ok(parseDashboardYaml(exportYaml(STATE, byType), { ...ctx, keepTypes: ['other.thing'] }));
    expect(report.format).toBe('websuite');
    expect(report.boards.map((b) => b.name)).toEqual(['Übersicht', 'Zwei']);
    const [deck, bookmarks] = report.boards[0].widgets;
    expect(deck).toMatchObject({ type: 'tickets.nextcloud_deck.tasks', w: 6, h: 2, config: { title: 'Dustin (Deck)', board: 'Dustin' } });
    expect(bookmarks.config).toEqual(STATE.boards[0].widgets[1].config);
  });
});

describe('Import', () => {
  it('nimmt nur bekannte Felder, Adressen nur über safeHref, Geheimnisse nie', () => {
    const report = ok(
      parseDashboardYaml(
        `version: 1
pages:
  - name: Test
    widgets:
      - type: dashboard.web.monitor
        size: m
        sites:
          - { title: Gut, url: "https://cloud.example.org" }
          - { title: Böse, url: "javascript:alert(1)" }
        onload: "alert(1)"
      - type: tickets.nextcloud_deck.tasks
        board: Dustin
        token: von-aussen
      - type: scripts.due
        text: hallo
        nested: { a: 1 }
`,
        ctx
      )
    );
    const [monitor, deck, due] = report.boards[0].widgets;
    expect(monitor.config).toEqual({ sites: [{ title: 'Gut', url: 'https://cloud.example.org' }, { title: 'Böse' }] });
    expect(monitor).toMatchObject({ w: 6, h: 3 });
    expect(deck.config).toEqual({ board: 'Dustin' });
    expect(due.config).toEqual({ text: 'hallo' });
    const reasons = report.notes.map((n) => `${n.params?.field}:${n.params?.reason}`);
    expect(reasons).toContain('sites[2].url:dashboard.yaml.reason.badUrl');
    expect(reasons).toContain('onload:dashboard.yaml.reason.unknownField');
    expect(reasons).toContain('token:dashboard.yaml.reason.secret');
    expect(reasons).toContain('nested:dashboard.yaml.reason.notSimple');
  });

  it('überspringt mit Grund: Modul fehlt, Widget nicht verfügbar, ohne Typ, doppelt', () => {
    const report = ok(
      parseDashboardYaml(
        `pages:
  - name: A
    widgets:
      - type: fibu.umsatz
      - type: tickets.gibtsnicht
      - title: ohne Typ
      - type: dashboard.clock
      - type: dashboard.clock
`,
        ctx
      )
    );
    expect(report.boards[0].widgets.map((x) => x.type)).toEqual(['dashboard.clock']);
    expect(report.skipped.map((s) => [s.type, s.key, s.line])).toEqual([
      ['fibu.umsatz', 'dashboard.yaml.reason.moduleMissing', 4],
      ['tickets.gibtsnicht', 'dashboard.yaml.reason.unavailable', 5],
      ['?', 'dashboard.yaml.reason.badType', 6],
      ['dashboard.clock', 'dashboard.yaml.reason.duplicate', 8]
    ]);
  });

  it('Fehler mit Zeile: Syntax, falsche Form, Version', () => {
    const syntax = parseDashboardYaml('pages:\n  - name: A\n    widgets: [\n', ctx);
    expect(syntax.ok).toBe(false);
    if (!syntax.ok) {
      expect(syntax.error.key).toBe('dashboard.yaml.error.syntax');
      expect(syntax.error.line).toBeGreaterThanOrEqual(3);
    }
    const form = parseDashboardYaml('version: 1\npages:\n  - name: A\n    widgets: nein\n', ctx);
    expect(form).toEqual({ ok: false, error: { key: 'dashboard.yaml.error.widgets', params: { index: 1 }, line: 4 } });
    const version = parseDashboardYaml('version: 7\npages: []\n', ctx);
    expect(version.ok || version.error).toMatchObject({ key: 'dashboard.yaml.error.version', line: 1 });
    const dup = parseDashboardYaml('pages: []\npages: []\n', ctx);
    expect(dup.ok || dup.error.line).toBe(2);
  });

  it('Grenzen: Grösse, Aliase, Tags', () => {
    const big = `pages: []\n# ${'x'.repeat(YAML_MAX_BYTES)}\n`;
    expect(parseDashboardYaml(big, ctx)).toMatchObject({ ok: false, error: { key: 'dashboard.yaml.error.tooLarge' } });
    const bomb = [
      'a: &a ["x","x","x","x","x","x","x","x","x"]',
      'b: &b [*a,*a,*a,*a,*a,*a,*a,*a,*a]',
      'c: &c [*b,*b,*b,*b,*b,*b,*b,*b,*b]',
      'd: &d [*c,*c,*c,*c,*c,*c,*c,*c,*c]',
      'pages: [*d]'
    ].join('\n');
    expect(parseDashboardYaml(bomb, ctx)).toMatchObject({ ok: false, error: { key: 'dashboard.yaml.error.aliases' } });
    expect(parseDashboardYaml('pages: !include andere.yml\n', ctx)).toMatchObject({
      ok: false,
      error: { key: 'dashboard.yaml.error.tag', line: 1 }
    });
  });

  it('Ersetzen oder anhängen', () => {
    const report = ok(parseDashboardYaml('pages:\n  - name: Neu\n    widgets: []\n', ctx));
    const replaced = applyImport(STATE, report.boards, 'replace');
    expect(replaced.boards.map((b) => b.name)).toEqual(['Neu']);
    expect(replaced.active).toBe(report.boards[0].id);
    const appended = applyImport(STATE, report.boards, 'append');
    expect(appended.boards.map((b) => b.name)).toEqual(['Übersicht', 'Zwei', 'Neu']);
  });

  it('Text bearbeiten: Kennungen, Geheimnisse und Unbekanntes bleiben', () => {
    const text = exportYaml(STATE, byType).replace('board: Dustin', 'board: Team');
    const report = ok(parseDashboardYaml(text, { ...ctx, keepTypes: ['other.thing'] }));
    const next = carryOver(STATE, report.boards, byType);
    expect(next.active).toBe('b-1');
    const [deck, , other] = next.boards[0].widgets;
    expect(deck).toMatchObject({ id: 'w-1', config: { board: 'Team', token: 'GEHEIM-123', title: 'Dustin (Deck)' } });
    expect(other).toMatchObject({ id: 'w-3', type: 'other.thing', config: { title: 'Weg', apiKey: 'GEHEIM-456' } });
  });
});

const GLANCE = `server:
  port: 8080
theme:
  background-color: 0 0 16
pages:
  - name: Home
    columns:
      - size: small
        widgets:
          - type: calendar
            first-day-of-week: monday
          - type: rss
            limit: 10
            feeds:
              - url: https://selfh.st/rss/
                title: selfh.st
      - size: full
        widgets:
          - type: group
            widgets:
              - type: hacker-news
              - type: reddit
                subreddit: technology
          - type: bookmarks
            groups:
              - title: Buchhaltung
                links:
                  - title: Qonto
                    url: https://app.qonto.com
                  - title: Geheim
                    url: \${SECRET_URL}
          - type: monitor
            title: Dienste
            sites:
              - title: Nextcloud
                url: https://cloud.example.org
                icon: si:nextcloud
      - size: small
        widgets:
          - type: weather
            location: Berlin, Germany
          - type: clock
          - type: server-stats
  - name: Markets
    columns:
      - size: full
        widgets:
          - type: markets
`;

describe('Bericht', () => {
  it('Syntaxfehler in Worten des Nutzers, mit Zeile und Spalte', () => {
    const result = parseDashboardYaml('pages:\n  - name: A\n  - name: A\n    name: B\n', ctx);
    expect(result).toMatchObject({ ok: false, error: { key: 'dashboard.yaml.error.syntax', line: 4, params: { reason: 'dashboard.yaml.syntax.duplicate' } } });
    if (!result.ok) {
      const text = say(result.error, (key, params) => `${key}${params ? JSON.stringify(params) : ''}`);
      expect(text).toContain('"reason":"dashboard.yaml.syntax.duplicate"');
    }
  });

  it('__proto__ setzt keinen Prototyp', () => {
    const report = ok(parseDashboardYaml('pages:\n  - name: A\n    widgets:\n      - type: scripts.due\n        __proto__: [1, 2]\n        ok: ja\n', ctx));
    const config = report.boards[0].widgets[0].config!;
    expect(Object.getPrototypeOf(config)).toBe(Object.prototype);
    expect(config).toEqual({ ok: 'ja' });
  });

  it('beim Text bleiben nur Typen stehen, die schon da sind - ein Tippfehler steht im Bericht', () => {
    const text = 'pages:\n  - name: A\n    widgets:\n      - type: other.thing\n      - type: other.thnig\n';
    const report = ok(parseDashboardYaml(text, { ...ctx, keepTypes: ['other.thing'] }));
    expect(report.boards[0].widgets.map((x) => x.type)).toEqual(['other.thing']);
    expect(report.skipped).toMatchObject([{ type: 'other.thnig', key: 'dashboard.yaml.reason.moduleMissing', line: 5 }]);
  });
});

describe('Glance', () => {
  it('erkennt die Datei', () => {
    expect(isGlance({ pages: [{ name: 'Home', columns: [] }] })).toBe(true);
    expect(isGlance({ version: 1, pages: [{ name: 'A', widgets: [] }] })).toBe(false);
  });

  it('Seiten, Spalten und Gruppen werden Seiten mit Widgets in Reihenfolge', () => {
    const report = ok(parseDashboardYaml(GLANCE, ctx));
    expect(report.format).toBe('glance');
    expect(report.boards.map((b) => b.name)).toEqual(['Home', 'Markets']);
    const home = report.boards[0].widgets;
    expect(home.map((x) => x.type)).toEqual(['dashboard.web.rss', 'dashboard.links.bookmarks', 'dashboard.web.monitor', 'dashboard.web.weather', 'dashboard.clock']);
    // Schmale Spalte: Listen hoch, Uhr und Wetter klein; breite Spalte: gross.
    expect(home[0]).toMatchObject({ w: 3, h: 4, config: { feeds: [{ url: 'https://selfh.st/rss/', title: 'selfh.st' }], limit: 10 } });
    expect(home[1]).toMatchObject({ w: 12, h: 4 });
    expect(home[1].config).toEqual({ groups: [{ title: 'Buchhaltung', links: [{ title: 'Qonto', url: 'https://app.qonto.com' }, { title: 'Geheim' }] }] });
    expect(home[2].config).toEqual({ title: 'Dienste', sites: [{ title: 'Nextcloud', url: 'https://cloud.example.org' }] });
    expect(home[3]).toMatchObject({ w: 3, h: 2, config: { location: 'Berlin, Germany' } });
  });

  it('der Rest steht im Bericht', () => {
    const report = ok(parseDashboardYaml(GLANCE, ctx));
    const skipped = report.skipped.map((s) => [s.page, s.type, s.key]);
    expect(skipped).toEqual([
      ['Home', 'dashboard.calendar.month', 'dashboard.yaml.reason.unavailable'],
      ['Home', 'hacker-news', 'dashboard.yaml.reason.glanceUnknown'],
      ['Home', 'reddit', 'dashboard.yaml.reason.glanceUnknown'],
      ['Home', 'dashboard.system.server', 'dashboard.yaml.reason.unavailable'],
      ['Markets', 'markets', 'dashboard.yaml.reason.glanceUnknown']
    ]);
    const keys = report.notes.map((n) => `${n.key}:${n.params?.key ?? n.params?.field}`);
    expect(keys).toContain('dashboard.yaml.note.glanceIgnored:server');
    expect(keys).toContain('dashboard.yaml.note.glanceIgnored:theme');
    expect(keys).toContain('dashboard.yaml.note.placeholder:groups[1].links[2].url');
    expect(keys).toContain('dashboard.yaml.note.glanceField:first-day-of-week');
    // Platzhalter werden nie aufgelöst.
    expect(JSON.stringify(report.boards)).not.toContain('SECRET_URL');
  });
});
