import { apiFetch, failureMessage, readJson } from './http';

/**
 * Die Ereignisse der eingeschalteten Module (`platform/events_api.py`) - für jedes angemeldete
 * Konto lesbar; Automationen wählt daraus. Die Webhooks bringt die Erweiterung `core.webhooks`.
 */

export interface ModuleEvent {
  name: string;
  /** Schlüssel für `t()`. */
  label: string;
  module: string;
  example: Record<string, unknown>;
}

export async function loadEvents(): Promise<{ events: ModuleEvent[] }> {
  const response = await apiFetch('/api/events');
  const parsed = await readJson<{ events: ModuleEvent[] }>(response);
  if (!response.ok || !parsed) throw new Error(failureMessage(response, parsed));
  return parsed;
}
