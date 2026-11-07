import { describe, expect, it } from 'vitest';
import {
  StoreSourceError,
  lastStep,
  categoriesOf,
  collectStoreSources,
  compareVersions,
  filterItems,
  type SourcedItem,
  type StoreSource
} from './store';

const quelle = (id: string): StoreSource => ({
  id,
  label: id,
  kinds: ['module'],
  load: async () => [],
  install: async () => ({ follow: 'done', message: '' })
});

const item = (key: string, extra: Partial<SourcedItem> = {}): SourcedItem => ({
  key,
  kind: 'module',
  label: key,
  summary: '',
  state: 'available',
  source: 'store.modulstack',
  ...extra
});

describe('collectStoreSources', () => {
  it('sammelt mit Modul', () => {
    const out = collectStoreSources([{ id: 'store', storeSources: [quelle('store.modulstack')] }, { id: 'crm' }]);
    expect(out.map((s) => [s.id, s.module])).toEqual([['store.modulstack', 'store']]);
  });
  it('ohne Modulnamen vorn scheitert', () => {
    expect(() => collectStoreSources([{ id: 'store', storeSources: [quelle('apps')] }])).toThrow(StoreSourceError);
  });
  it('doppelt scheitert', () => {
    expect(() =>
      collectStoreSources([{ id: 'store', storeSources: [quelle('store.a'), quelle('store.a')] }])
    ).toThrow(StoreSourceError);
  });
});

describe('filterItems', () => {
  const items = [
    item('crm', { state: 'installed', installedVersion: '0.1.1', category: 'Vertrieb' }),
    item('ticket', { summary: 'Anfragen von Kunden', category: 'Zusammenarbeit' }),
    item('dashboard.zitat', { kind: 'extension', state: 'update', installedVersion: '0.1.0' }),
    item('nextcloud', { kind: 'server-app', state: 'blocked', blocker: 'zu wenig RAM' })
  ];
  const alle = { kind: 'all' as const, query: '', category: null, view: 'discover' as const };

  it('Updates zuerst, Gesperrtes zuletzt', () => {
    expect(filterItems(items, alle).map((i) => i.key)).toEqual(['dashboard.zitat', 'ticket', 'crm', 'nextcloud']);
  });
  it('nach Art', () => {
    expect(filterItems(items, { ...alle, kind: 'server-app' }).map((i) => i.key)).toEqual(['nextcloud']);
  });
  it('sucht in Beschreibung und Kategorie', () => {
    expect(filterItems(items, { ...alle, query: 'kunden' }).map((i) => i.key)).toEqual(['ticket']);
    expect(filterItems(items, { ...alle, query: 'vertrieb' }).map((i) => i.key)).toEqual(['crm']);
  });
  it('Installiert und Updates', () => {
    expect(filterItems(items, { ...alle, view: 'installed' }).map((i) => i.key)).toEqual(['dashboard.zitat', 'crm']);
    expect(filterItems(items, { ...alle, view: 'updates' }).map((i) => i.key)).toEqual(['dashboard.zitat']);
  });
  it('nach Kategorie', () => {
    expect(filterItems(items, { ...alle, category: 'Zusammenarbeit' }).map((i) => i.key)).toEqual(['ticket']);
    expect(categoriesOf(items)).toEqual(['Vertrieb', 'Zusammenarbeit']);
  });
});

describe('compareVersions', () => {
  it('zahlenweise, nicht als Text', () => {
    expect(compareVersions('1.2.10', '1.2.9')).toBeGreaterThan(0);
    expect(compareVersions('0.1.0', '0.1.0')).toBe(0);
    expect(compareVersions('0.9.0', '1.0.0')).toBeLessThan(0);
  });
});


describe('lastStep', () => {
  it('nimmt die letzte aussagekräftige Zeile, ohne Farbcodes und Trennlinien', () => {
    expect(lastStep('Pulling image\n\x1b[32mStarting container\x1b[0m\n-----\n\n')).toBe('Starting container');
    expect(lastStep('')).toBe('');
    expect(lastStep(undefined)).toBe('');
    expect(lastStep('x'.repeat(200)).length).toBe(138);
  });
});
