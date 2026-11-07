/**
 * Der Stand der Freigaben für viele Bausteine - für den Punkt in der Liste der Bausteine und an der Karte der
 * Organisation im CRM (`ReleaseDot.svelte`). Jeder Punkt fragt seinen Baustein an; gesammelt geht es in einer
 * Anfrage (`/api/kundenportal-bausteine/states`, je höchstens 500). Ein Stand gilt `FRESH_MS` lang, danach fragt
 * der nächste Punkt neu - so sieht das Team beim Zurückkehren, was der Kunde inzwischen gesendet hat.
 */
import { SvelteMap } from 'svelte/reactivity';
import { loadReleaseStates, type ReleaseStand } from './api';

const FRESH_MS = 30_000;
const PER_REQUEST = 500;

/** Kennung -> Stand; `null`: geladen, nicht freigegeben. */
const states = new SvelteMap<string, ReleaseStand | null>();
const loadedAt = new Map<string, number>();
let pending = new Set<string>();
let timer: ReturnType<typeof setTimeout> | null = null;

export function releaseState(assetId: string): ReleaseStand | null | undefined {
  return states.get(assetId);
}

/** Den Stand anfragen - sammelt bis zum nächsten Takt, lädt nur, was fehlt oder alt ist. */
export function requestReleaseState(assetId: string, now = Date.now()): void {
  const at = loadedAt.get(assetId);
  if (pending.has(assetId) || (at !== undefined && now - at < FRESH_MS)) return;
  pending.add(assetId);
  timer ??= setTimeout(() => void flush(), 0);
}

/** Nach einer Änderung am Baustein (freigegeben, beendet): beim nächsten Mal neu laden. */
export function forgetReleaseState(assetId: string): void {
  loadedAt.delete(assetId);
  states.delete(assetId);
}

export async function flush(): Promise<void> {
  const ids = [...pending];
  pending = new Set();
  timer = null;
  for (let i = 0; i < ids.length; i += PER_REQUEST) {
    const part = ids.slice(i, i + PER_REQUEST);
    let found: Record<string, ReleaseStand> = {};
    try {
      found = await loadReleaseStates(part);
    } catch {
      // Ohne Antwort (aus, keine Rechte) bleibt der Punkt weg - nichts, was das Team tun müsste.
    }
    const at = Date.now();
    for (const id of part) {
      states.set(id, found[id] ?? null);
      loadedAt.set(id, at);
    }
  }
}
