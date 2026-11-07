import { apiFetch, readJson } from '#core/api/http.ts';
import type { WidgetOption } from '#core/shell/widgets.ts';

/**
 * Die Boards aller Nextcloud-Verbindungen für die Auswahl im Einstellungsdialog - beim ersten
 * Öffnen geholt, dann gemerkt. Steht mehr als eine Verbindung da, trägt jedes Board ihren Namen.
 */
let boards = $state<WidgetOption[]>([]);
let started = false;

async function load(): Promise<void> {
  try {
    const response = await apiFetch('/api/dashboard/nextcloud/boards');
    const body = await readJson<{ boards: { value: string; label: string; connection: string }[] }>(response);
    if (!response.ok || !body) return;
    const several = new Set(body.boards.map((b) => b.connection)).size > 1;
    boards = body.boards.map((b) => ({ value: b.value, label: several ? `${b.label} · ${b.connection}` : b.label }));
  } catch {
    started = false; // beim nächsten Öffnen noch einmal
  }
}

export function boardOptions(): WidgetOption[] {
  if (!started) {
    started = true;
    void load();
  }
  return boards;
}
