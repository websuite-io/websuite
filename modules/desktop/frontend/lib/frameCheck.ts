import { apiFetch, readJson } from '#core/api/http.ts';
import { csrfToken } from '#core/api/csrf.ts';

/**
 * Lässt sich eine fremde Seite einbetten? (Desktop 1.0) - fragt den Server
 * (`POST /api/desktop/frame`, `backend/frame_api.py`), der ihre Kopfzeilen liest. Im Browser geht es
 * nicht: auch ein verbotener Rahmen meldet `load`.
 *
 * `false`: die Seite verbietet es - das Fenster zeigt gleich „Im Tab öffnen“. `true` oder `null`
 * (unbekannt, Server nicht erreichbar, Demo, gebremst): der Rahmen lädt wie bisher. Je Herkunft fragt
 * ein Tab nur einmal, auch wenn mehrere Fenster zugleich öffnen.
 */

export type Frameable = boolean | null;
type Send = (url: string) => Promise<Frameable>;

async function ask(url: string): Promise<Frameable> {
  try {
    const response = await apiFetch('/api/desktop/frame', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
      body: JSON.stringify({ url })
    });
    const body = await readJson<{ frameable?: unknown }>(response);
    return response.ok && typeof body?.frameable === 'boolean' ? body.frameable : null;
  } catch {
    return null;
  }
}

function originOf(url: string): string | null {
  try {
    return new URL(url).origin;
  } catch {
    return null;
  }
}

export function createFrameCheck(send: Send = ask) {
  const known = new Map<string, Promise<Frameable>>();
  return (url: string | undefined): Promise<Frameable> => {
    const origin = url ? originOf(url) : null;
    if (!url || !origin || origin === 'null') return Promise.resolve(null);
    let found = known.get(origin);
    if (!found) {
      found = send(url).then((verdict) => {
        // Unbekannt merkt sich der Tab nicht - beim nächsten Fenster fragt er wieder.
        if (verdict === null) known.delete(origin);
        return verdict;
      });
      known.set(origin, found);
    }
    return found;
  };
}

export const frameCheck = createFrameCheck();
