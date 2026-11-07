import { afterEach, describe, expect, it, vi } from 'vitest';
import {
  apiFetch,
  failureMessage,
  MODULE_DISABLED_HEADER,
  OFFLINE_MESSAGE,
  onServerSignal,
  readJson,
  type ServerSignal,
  withLanguage
} from './http';

function respond(status: number, body: string, headers: Record<string, string> = {}) {
  vi.stubGlobal('fetch', vi.fn(async () => new Response(body, { status, headers })));
}

function listen(): ServerSignal[] {
  const seen: ServerSignal[] = [];
  const stop = onServerSignal((s) => seen.push(s));
  afterEach(stop);
  return seen;
}

afterEach(() => vi.unstubAllGlobals());

describe('apiFetch', () => {
  it('meldet „up“ bei jeder echten Antwort, auch 404', async () => {
    const seen = listen();
    respond(404, '{"detail":"weg"}');
    const response = await apiFetch('/api/x');
    expect(response.status).toBe(404);
    expect(seen).toEqual([{ kind: 'up' }]);
  });

  it('meldet „down“ bei totem Netz und wirft eine lesbare Meldung', async () => {
    const seen = listen();
    vi.stubGlobal('fetch', vi.fn(async () => { throw new TypeError('Failed to fetch'); }));
    await expect(apiFetch('/api/x')).rejects.toThrow(OFFLINE_MESSAGE);
    expect(seen).toEqual([{ kind: 'down', reason: 'network' }]);
  });

  it('502, 503, 504 heissen: kein Server', async () => {
    for (const status of [502, 503, 504]) {
      const seen: ServerSignal[] = [];
      const stop = onServerSignal((s) => seen.push(s));
      respond(status, '<html>Bad Gateway</html>');
      await apiFetch('/api/x');
      stop();
      expect(seen).toEqual([{ kind: 'down', reason: 'unavailable' }]);
    }
  });

  it('ein abgeschaltetes Modul wird gemeldet', async () => {
    const seen = listen();
    respond(404, '{"detail":"aus"}', { [MODULE_DISABLED_HEADER]: 'crm' });
    await apiFetch('/api/db/crm_leads');
    expect(seen).toContainEqual({ kind: 'module_disabled', module: 'crm' });
  });

  it('ein Abbruch durch den Aufrufer ist kein Netzfehler', async () => {
    const seen = listen();
    vi.stubGlobal('fetch', vi.fn(async () => { throw new DOMException('aborted', 'AbortError'); }));
    await expect(apiFetch('/api/x')).rejects.toThrow('aborted');
    expect(seen).toEqual([]);
  });
});

describe('readJson und failureMessage', () => {
  it('HTML statt JSON ergibt null statt „Unexpected token <“', async () => {
    expect(await readJson(new Response('<html>502</html>', { status: 502 }))).toBeNull();
  });

  it('nimmt detail, sonst eine Zeile zum Status', () => {
    expect(failureMessage(new Response('', { status: 400 }), { detail: 'Name fehlt' })).toBe('Name fehlt');
    expect(failureMessage(new Response('', { status: 503 }), null)).toBe(
      'Der Server ist gerade nicht erreichbar.'
    );
    expect(failureMessage(new Response('', { status: 418 }), null)).toBe('HTTP 418');
  });
});

describe('withLanguage', () => {
  it('schickt die Sprache der Seite, eine eigene Angabe bleibt', () => {
    expect(new Headers(withLanguage({}).headers).get('Accept-Language')).toBe('de');
    const own = withLanguage({ headers: { 'Accept-Language': 'en', 'X-A': '1' } });
    expect(new Headers(own.headers).get('Accept-Language')).toBe('en');
    expect(new Headers(own.headers).get('X-A')).toBe('1');
  });
});
