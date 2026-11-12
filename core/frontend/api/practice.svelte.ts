/**
 * Der Übungsmodus im Browser (Core 1.3.8, `core/backend/platform/practice.py`): solange er läuft, schickt
 * `apiFetch` jede Anfrage mit `X-Modulstack-Practice: 1` - der Server führt sie aus und verwirft alles.
 *
 * Gestartet wird er aus dem Onboarding (`core.onboarding`) für einen Schritt; beendet mit dem Streifen oben
 * oder wenn der Schritt geübt ist. Er überlebt kein Neuladen - das ist Absicht: wer neu lädt, arbeitet echt.
 */
export const PRACTICE_HEADER = 'X-Modulstack-Practice';

export const practice = $state<{ active: boolean; step: string | null }>({ active: false, step: null });

export function startPractice(step: string | null = null): void {
  practice.active = true;
  practice.step = step;
}

export function stopPractice(): void {
  practice.active = false;
  practice.step = null;
}
