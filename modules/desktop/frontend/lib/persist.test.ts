import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { WindowStack, type Area, type ManagedWindow } from '#core/shell/windows.ts';
import { MAX_WINDOWS, Saver, restoreSnapped, storable, toStored } from './persist';

/*
 * Fenster je Konto: speichern und laden, ohne Browser. Der Stapel ist derselbe wie in der App
 * (`WindowStack` aus dem Core), der Server ist eine Variable.
 */

const area: Area = { width: 1440, height: 852 };
let list: ManagedWindow[];
let stack: WindowStack;

beforeEach(() => {
  list = [];
  stack = new WindowStack(list, () => area);
});

function page(href: string) {
  return { id: `page:${href}`, kind: 'desktop.page', title: href, params: { href } };
}

describe('Speichern und Laden', () => {
  it('offene, minimierte und maximierte Fenster kommen gleich zurück', () => {
    stack.open(page('/kpi'));
    stack.open(page('/crm'));
    stack.open({ id: 'link:https://openmoto.de', kind: 'desktop.link', title: 'OpenMoto', params: { url: 'https://openmoto.de' } });
    stack.minimize('page:/kpi');
    stack.toggleMaximize('page:/crm');
    stack.focus('link:https://openmoto.de');
    const snapped = { 'link:https://openmoto.de': { zone: { layout: 'halves' as const, zone: 1 }, restore: { x: 1, y: 2, width: 500, height: 400 } } };

    const server = JSON.parse(JSON.stringify(toStored(list, snapped)));

    const zweitesGeraet: ManagedWindow[] = [];
    const dort = new WindowStack(zweitesGeraet, () => area);
    dort.replace(server.windows);
    expect(zweitesGeraet).toEqual(list);
    expect(dort.topmost?.id).toBe('link:https://openmoto.de');
    expect(dort.get('page:/kpi')?.state).toBe('minimized');
    expect(dort.get('page:/crm')?.restore).not.toBeNull();
    expect(restoreSnapped(server.snapped, new Set(zweitesGeraet.map((w) => w.id)))).toEqual(snapped);

    // Wiederherstellen nach dem Laden bringt die Lage vor dem Maximieren zurück.
    const vorher = dort.get('page:/crm')!.restore!;
    dort.toggleMaximize('page:/crm');
    const crm = dort.get('page:/crm')!;
    expect([crm.x, crm.y, crm.width, crm.height]).toEqual([vorher.x, vorher.y, vorher.width, vorher.height]);
  });

  it('was der Server ablehnen würde, bleibt zu Hause', () => {
    stack.open(page('/kpi'));
    stack.open({ id: 'x', kind: 'test.x', title: 'X', params: { tief: { a: 1 } } });
    stack.open({ id: 'y', kind: 'desktop.link', title: 'Y', params: { url: 'javascript:alert(1)' } });
    expect(toStored(list, {}).windows.map((w) => w.id)).toEqual(['page:/kpi']);
  });

  it('höchstens dreißig Fenster, die zuletzt geöffneten', () => {
    for (let i = 0; i < MAX_WINDOWS + 5; i++) stack.open(page(`/kpi/${i}`));
    const stored = toStored(list, {}).windows;
    expect(stored).toHaveLength(MAX_WINDOWS);
    expect(stored.at(-1)?.id).toBe(`page:/kpi/${MAX_WINDOWS + 4}`);
  });

  it('angedockt nur für Fenster, die mitgehen', () => {
    stack.open(page('/kpi'));
    const snapped = { 'page:/weg': { zone: { layout: 'halves' as const, zone: 0 }, restore: { x: 0, y: 0, width: 1, height: 1 } } };
    expect(toStored(list, snapped).snapped).toEqual({});
  });

  it('Unsinn vom Server dockt nichts an', () => {
    const ids = new Set(['a']);
    expect(restoreSnapped('x', ids)).toEqual({});
    expect(restoreSnapped({ a: { zone: { layout: 'riesig', zone: 0 }, restore: { x: 0, y: 0, width: 1, height: 1 } } }, ids)).toEqual({});
    expect(restoreSnapped({ a: { zone: { layout: 'halves', zone: 9 }, restore: { x: 0, y: 0, width: 1, height: 1 } } }, ids)).toEqual({});
  });

  it('storable spiegelt die Regeln des Servers', () => {
    const win = { ...list[0], id: 'a', kind: 'desktop.page', title: 'A', params: { href: '//boese.example' }, state: 'normal', z: 1, x: 0, y: 0, width: 1, height: 1, restore: null } as ManagedWindow;
    expect(storable(win)).toBe(false);
    expect(storable({ ...win, params: { href: '/kpi' } })).toBe(true);
  });
});

describe('Saver', () => {
  beforeEach(() => vi.useFakeTimers());
  afterEach(() => vi.useRealTimers());

  it('bündelt schnelle Änderungen zu einem Aufruf', async () => {
    const send = vi.fn(async () => true);
    const saver = new Saver(send, 800);
    for (let i = 0; i < 60; i++) saver.schedule(`{"x":${i}}`);
    await vi.advanceTimersByTimeAsync(799);
    expect(send).not.toHaveBeenCalled();
    await vi.advanceTimersByTimeAsync(1);
    expect(send).toHaveBeenCalledTimes(1);
    expect(send).toHaveBeenCalledWith('{"x":59}', false);
  });

  it('schickt Gleiches nicht zweimal - auch nicht, was gerade geladen wurde', async () => {
    const send = vi.fn(async () => true);
    const saver = new Saver(send, 10);
    saver.known('{"a":1}');
    saver.schedule('{"a":1}');
    await vi.advanceTimersByTimeAsync(20);
    expect(send).not.toHaveBeenCalled();
    saver.schedule('{"a":2}');
    await vi.advanceTimersByTimeAsync(20);
    saver.schedule('{"a":2}');
    await vi.advanceTimersByTimeAsync(20);
    expect(send).toHaveBeenCalledTimes(1);
  });

  it('beim Verlassen sofort, mit keepalive', async () => {
    const send = vi.fn(async () => true);
    const saver = new Saver(send, 10_000);
    saver.schedule('{"a":3}');
    await saver.flush(true);
    expect(send).toHaveBeenCalledWith('{"a":3}', true);
  });

  it('scheitert das Speichern, versucht es die nächste Änderung wieder', async () => {
    const send = vi.fn(async () => false);
    const saver = new Saver(send, 10);
    saver.schedule('{"a":4}');
    await vi.advanceTimersByTimeAsync(20);
    saver.schedule('{"a":4}');
    await vi.advanceTimersByTimeAsync(20);
    expect(send).toHaveBeenCalledTimes(2);
  });
});
