import {
  createSamples,
  loadProgress,
  loadSamples,
  markStep,
  removeSamples,
  restart,
  switchModule,
  type Progress,
  type Samples,
  type StepState
} from './api';

/**
 * Der eigene Fortschritt - einmal geladen, von Checkliste und Einstellungen geteilt. Ein Schritt, den eine
 * Prüfung des Moduls erledigt nennt (`checked`), gilt als erledigt.
 */
export const onboarding = $state<{ data: Progress | null; error: string; open: boolean }>({
  data: null,
  error: '',
  /** Die Checkliste ist offen - auch der Streifen im Übungsmodus öffnet sie beim Beenden. */
  open: false
});

export function stateOf(step: string): StepState | null {
  const data = onboarding.data;
  if (!data) return null;
  if (data.checked.includes(step)) return 'done';
  return data.progress[step]?.state ?? null;
}

/** Offen ist, was weder erledigt noch übersprungen ist - geübt zählt noch als offen. */
export function isOpen(step: string): boolean {
  const state = stateOf(step);
  return state !== 'done' && state !== 'skipped';
}

export async function refresh(): Promise<void> {
  try {
    onboarding.data = await loadProgress();
    onboarding.error = '';
  } catch (e) {
    onboarding.error = e instanceof Error ? e.message : String(e);
  }
}

export async function mark(step: string, state: StepState): Promise<void> {
  onboarding.data = await markStep(step, state);
}

/** Hat ein Administrator das Onboarding dieses Moduls abgeschaltet? */
export function isOff(module: string): boolean {
  return onboarding.data?.off.includes(module) ?? false;
}

export async function setModule(module: string, enabled: boolean): Promise<void> {
  onboarding.data = await switchModule(module, enabled);
}

export async function restartModule(module = ''): Promise<void> {
  onboarding.data = await restart(module);
}

/** Beispieldaten (nur Administratoren) - geteilt von Checkliste und Einstellungen. */
export const samples = $state<{ data: Samples | null }>({ data: null });

export async function refreshSamples(): Promise<void> {
  try {
    samples.data = await loadSamples();
  } catch {
    samples.data = null;
  }
}

export function sampleState(module: string): 'offered' | 'created' | null {
  const data = samples.data;
  if (!data) return null;
  if (data.created[module]) return 'created';
  return data.offered.includes(module) ? 'offered' : null;
}

export async function addSamples(module: string): Promise<number> {
  samples.data = await createSamples(module);
  return samples.data.created[module]?.count ?? 0;
}

export async function dropSamples(module: string): Promise<void> {
  samples.data = await removeSamples(module);
}
