import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';

/** Ein Termin - Gegenstück: `backend/caldav.py`. `start`/`end` ISO; ganztags als Datum, Ende ausschließlich. */
export interface CalendarEvent {
  title: string;
  start: string;
  end: string;
  allDay: boolean;
}

export interface CalendarConfig extends Record<string, unknown> {
  calendar: string;
}

/** `YYYY-MM-DD` in Ortszeit. */
export function dayKey(date: Date): string {
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}

/** `YYYY-MM` des Monats, in dem `date` liegt. */
export function monthKey(date: Date): string {
  return dayKey(date).slice(0, 7);
}

/** Die Wochen des Monats, Montag zuerst - mit den Tagen davor und danach, die die Wochen füllen. */
export function monthGrid(year: number, month: number): Date[][] {
  const first = new Date(year, month, 1);
  const start = new Date(year, month, 1 - ((first.getDay() + 6) % 7));
  const last = new Date(year, month + 1, 0);
  const weeks: Date[][] = [];
  for (let cursor = start; cursor <= last || weeks.length === 0; ) {
    const week = Array.from({ length: 7 }, (_, i) => new Date(cursor.getFullYear(), cursor.getMonth(), cursor.getDate() + i));
    weeks.push(week);
    cursor = new Date(cursor.getFullYear(), cursor.getMonth(), cursor.getDate() + 7);
  }
  return weeks;
}

/** Ganztägige Termine aus `YYYY-MM-DD` in Ortszeit lesen - `new Date('2026-10-30')` wäre UTC. */
function localDate(value: string): Date {
  const [y, m, d] = value.slice(0, 10).split('-').map(Number);
  return new Date(y, m - 1, d);
}

/** Termine je Tag (`dayKey`): ganztägige an jedem ihrer Tage, andere am Tag ihres Beginns. */
export function eventsByDay(events: CalendarEvent[]): Map<string, CalendarEvent[]> {
  const out = new Map<string, CalendarEvent[]>();
  const add = (key: string, event: CalendarEvent) => out.set(key, [...(out.get(key) ?? []), event]);
  for (const event of events) {
    if (event.allDay) {
      const end = localDate(event.end);
      let day = localDate(event.start);
      do {
        add(dayKey(day), event);
        day = new Date(day.getFullYear(), day.getMonth(), day.getDate() + 1);
      } while (day < end && out.size < 1000);
    } else {
      add(dayKey(new Date(event.start)), event);
    }
  }
  return out;
}

/** Ein Abruf, der scheiterte - mit dem Status des Servers, daraus wird der Hinweis im Widget. */
export class CalendarLoadError extends Error {
  constructor(
    message: string,
    readonly status: number
  ) {
    super(message);
  }
}

export async function loadEvents(calendar: string, month: string): Promise<{ calendar: { title: string }; events: CalendarEvent[] }> {
  const response = await apiFetch(`/api/dashboard/calendar/events?${new URLSearchParams({ calendar, month })}`);
  const parsed = await readJson<{ calendar: { title: string }; events: CalendarEvent[] }>(response);
  if (!response.ok || !parsed) throw new CalendarLoadError(failureMessage(response, parsed), response.status);
  return parsed;
}

/**
 * Was dem Widget fehlt, aus dem Fehler des Abrufs (`backend/api.py` `events`): die Verbindung ist weg
 * (400), der Kalender nicht freigegeben (403) oder nicht mehr da (404) - das richtet man ein; alles
 * andere (Nextcloud nicht erreichbar) ist ein Fehler. `connections`: ein Knopf zu den Verbindungen hilft.
 */
export function calendarProblem(error: unknown): { kind: 'setup' | 'error'; text: string; connections: boolean } {
  const status = error instanceof CalendarLoadError ? error.status : 0;
  if (status === 400) return { kind: 'setup', text: 'dashboard.calendar.problem.connection', connections: true };
  if (status === 403) return { kind: 'setup', text: 'dashboard.calendar.problem.shared', connections: false };
  if (status === 404) return { kind: 'setup', text: 'dashboard.calendar.problem.gone', connections: false };
  return { kind: 'error', text: 'dashboard.calendar.failed', connections: true };
}
