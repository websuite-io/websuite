/**
 * Der eigene Fortschritt im Onboarding. Gegenstück: `core/extensions/onboarding/backend/onboarding_api.py`.
 */

import { csrfToken } from '#core/api/csrf.ts';
import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';
import { PRACTICE_HEADER } from '#core/api/practice.svelte.ts';

export type StepState = 'done' | 'practiced' | 'skipped';

export interface Progress {
  progress: Record<string, { state: StepState; at: string }>;
  /** Schritte, die eine Prüfung des Moduls schon erledigt nennt (etwa „Mail verknüpft“). */
  checked: string[];
  /** Module, deren Onboarding ein Administrator für alle abgeschaltet hat. */
  off: string[];
}

async function json<T>(response: Response): Promise<T> {
  const parsed = await readJson<T>(response);
  if (!response.ok || !parsed) throw new Error(failureMessage(response, parsed));
  return parsed;
}

/**
 * Der eigene Fortschritt wird nie geübt: `0` nimmt diese Anfragen aus dem Übungsmodus aus - sonst wiese der
 * Server sie dort ab (kein Pfad zum Üben) oder verwürfe das Abhaken.
 */
const REAL = { [PRACTICE_HEADER]: '0' };
const headers = () => ({ 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken(), ...REAL });

export async function loadProgress(): Promise<Progress> {
  return json(await apiFetch('/api/onboarding', { headers: REAL }));
}

export async function markStep(step: string, state: StepState): Promise<Progress> {
  return json(
    await apiFetch(`/api/onboarding/steps/${encodeURIComponent(step)}`, {
      method: 'PUT',
      headers: headers(),
      body: JSON.stringify({ state })
    })
  );
}

/** Fortschritt im Team (Administrator): je Schritt, wie viele Mitarbeiter ihn erledigt haben - nur Zahlen. */
export async function loadTeam(steps: string[]): Promise<{ members: number; steps: Record<string, number> }> {
  return json(await apiFetch(`/api/onboarding/team?steps=${steps.map(encodeURIComponent).join(',')}`, { headers: REAL }));
}

/** Ein Modul für alle an- oder abschalten (Administrator, frisch angemeldet). */
export async function switchModule(module: string, enabled: boolean): Promise<Progress> {
  return json(
    await apiFetch(`/api/onboarding/modules/${encodeURIComponent(module)}`, {
      method: 'PUT',
      headers: headers(),
      body: JSON.stringify({ enabled })
    })
  );
}

export async function restart(module = ''): Promise<Progress> {
  return json(
    await apiFetch(`/api/onboarding${module ? `?module=${encodeURIComponent(module)}` : ''}`, {
      method: 'DELETE',
      headers: headers()
    })
  );
}

/** Beispieldaten im Betrieb (Administrator): welche Module sie anbieten, welche angelegt sind. */
export interface Samples {
  offered: string[];
  created: Record<string, { count: number; at: string }>;
}

export async function loadSamples(): Promise<Samples> {
  return json(await apiFetch('/api/onboarding/samples', { headers: REAL }));
}

export async function createSamples(module: string): Promise<Samples> {
  return json(await apiFetch(`/api/onboarding/samples/${encodeURIComponent(module)}`, { method: 'POST', headers: headers() }));
}

/** Genau die Beispieldaten wieder entfernen (frisch angemeldet). */
export async function removeSamples(module: string): Promise<Samples> {
  return json(await apiFetch(`/api/onboarding/samples/${encodeURIComponent(module)}`, { method: 'DELETE', headers: headers() }));
}
