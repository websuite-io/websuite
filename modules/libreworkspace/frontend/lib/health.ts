import type { AppHealthState, TaskStatus } from './api';

/** Wie ein Zustand aussieht - übernommen aus `appHealth.ts` im WebSuite-Frontend. */
export interface HealthLook {
  label: string;
  /** Tailwind-Klassen für den Punkt - nur Tokens. */
  dot: string;
  /** Eine Markierung wert - solange alles läuft, bleibt es still. */
  alarming: boolean;
}

const LOOKS: Record<AppHealthState, HealthLook> = {
  running: { label: 'libreworkspace.health.running', dot: 'bg-success', alarming: false },
  degraded: { label: 'libreworkspace.health.degraded', dot: 'bg-warning', alarming: true },
  stopped: { label: 'libreworkspace.health.stopped', dot: 'bg-muted-foreground', alarming: true },
  failed: { label: 'libreworkspace.health.failed', dot: 'bg-destructive', alarming: true },
  unknown: { label: 'libreworkspace.health.unknown', dot: 'bg-muted-foreground/40', alarming: false }
};

export function healthLook(state: AppHealthState | undefined): HealthLook {
  return (state && LOOKS[state]) || LOOKS.unknown;
}

/** Zählt die Zustände - für das Widget und die Kopfzeile der Liste. */
export function countHealth(apps: Record<string, { health: AppHealthState }>): Record<AppHealthState, number> {
  const counts: Record<AppHealthState, number> = { running: 0, degraded: 0, stopped: 0, failed: 0, unknown: 0 };
  for (const app of Object.values(apps)) counts[app.health in counts ? app.health : 'unknown'] += 1;
  return counts;
}

/** Der Schlüssel des Zustands einer Aufgabe - übersetzt wird beim Anzeigen (`t(...)`). */
export function taskLabel(status: TaskStatus, success: boolean | null, cancelled = false): string {
  if (status === 'queued') return 'libreworkspace.ws.progress.waiting';
  if (status === 'running') return 'libreworkspace.ws.tasks.running';
  if (cancelled) return 'libreworkspace.ws.tasks.cancelled';
  return success ? 'libreworkspace.ws.progress.done' : 'libreworkspace.ws.tasks.failed';

}
