import { csrfToken } from '#core/api/csrf.ts';
import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';
import type { RunFeedbackProps } from '#modules/scripts/public/index.ts';

/** Der KI-Coach am Server (`/api/scripts-coach`, `backend/api.py`). */

export interface CoachStatus {
  ready: boolean;
  remaining: number;
}

/** `null`, wenn der Coach für dieses Konto nicht geht (ohne Recht, Erweiterung aus). */
export async function loadStatus(): Promise<CoachStatus | null> {
  const response = await apiFetch('/api/scripts-coach/status');
  if (!response.ok) return null;
  return readJson<CoachStatus>(response);
}

/** Was an den Server geht - nur der Wortvergleich, kein Ton. */
export function requestBody(run: RunFeedbackProps) {
  return {
    script_id: run.scriptId,
    section_ids: run.sectionIds,
    words: run.words.map((w) => ({ word: w.word, status: w.status })),
    extra: run.extra,
    seconds: run.seconds
  };
}

/** Wurde überhaupt gesprochen? Sonst gibt es nichts zu besprechen. */
export const wasSpoken = (run: RunFeedbackProps) => run.words.some((w) => w.status !== 'pending');

export async function askCoach(run: RunFeedbackProps): Promise<{ feedback: string; remaining: number }> {
  const response = await apiFetch('/api/scripts-coach/feedback', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
    body: JSON.stringify(requestBody(run))
  });
  const parsed = await readJson<{ feedback: string; remaining: number }>(response);
  if (!response.ok || !parsed) throw new Error(failureMessage(response, parsed));
  return parsed;
}
