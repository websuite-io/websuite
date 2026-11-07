import { apiFetch, readJson } from '#core/api/http.ts';
import type { WidgetOption } from '#core/shell/widgets.ts';

/** Die Kalender aller Nextcloud-Verbindungen für die Auswahl - beim ersten Öffnen geholt, dann gemerkt. */
let calendars = $state<WidgetOption[]>([]);
let started = false;

const NONE: WidgetOption = { value: 'none', label: 'dashboard.calendar.none' };

async function load(): Promise<void> {
  try {
    const response = await apiFetch('/api/dashboard/calendar/calendars');
    const body = await readJson<{ calendars: { value: string; label: string; connection: string }[] }>(response);
    if (!response.ok || !body) return;
    const several = new Set(body.calendars.map((c) => c.connection)).size > 1;
    calendars = body.calendars.map((c) => ({ value: c.value, label: several ? `${c.label} · ${c.connection}` : c.label }));
  } catch {
    started = false;
  }
}

export function calendarOptions(): WidgetOption[] {
  if (!started) {
    started = true;
    void load();
  }
  return [NONE, ...calendars];
}
