import { describe, expect, it } from 'vitest';
import { CalendarLoadError, calendarProblem, dayKey, eventsByDay, monthGrid, monthKey } from './month';

describe('Monat im Kalender', () => {
  it('beginnt die Woche am Montag und füllt mit Nachbartagen', () => {
    const weeks = monthGrid(2026, 9); // Oktober 2026: der 1. ist ein Donnerstag
    expect(weeks).toHaveLength(5);
    expect(dayKey(weeks[0][0])).toBe('2026-09-28');
    expect(dayKey(weeks[4][6])).toBe('2026-11-01');
  });

  it('hat sechs Wochen, wenn der Monat sie braucht', () => {
    expect(monthGrid(2026, 7)).toHaveLength(6); // August 2026 beginnt an einem Samstag
    expect(monthGrid(2027, 1)).toHaveLength(4); // Februar 2027 beginnt an einem Montag
  });

  it('legt ganztägige Termine auf jeden Tag, das Ende zählt nicht mit', () => {
    const map = eventsByDay([
      { title: 'Messe', start: '2026-10-30', end: '2026-11-01', allDay: true },
      { title: 'Team', start: new Date(2026, 9, 27, 10).toISOString(), end: new Date(2026, 9, 27, 11).toISOString(), allDay: false }
    ]);
    expect([...map.keys()].sort()).toEqual(['2026-10-27', '2026-10-30', '2026-10-31']);
  });

  it('nennt den Monat', () => {
    expect(monthKey(new Date(2026, 0, 31))).toBe('2026-01');
  });
});

describe('Hinweis im Kalender, wenn die Quelle fehlt (Dashboard 1.0)', () => {
  it('Verbindung weg, nicht freigegeben, Kalender weg: einrichten; sonst ein Fehler', () => {
    expect(calendarProblem(new CalendarLoadError('', 400))).toEqual({ kind: 'setup', text: 'dashboard.calendar.problem.connection', connections: true });
    expect(calendarProblem(new CalendarLoadError('', 403))).toMatchObject({ kind: 'setup', connections: false });
    expect(calendarProblem(new CalendarLoadError('', 404))).toMatchObject({ kind: 'setup', text: 'dashboard.calendar.problem.gone' });
    expect(calendarProblem(new CalendarLoadError('', 502))).toMatchObject({ kind: 'error', text: 'dashboard.calendar.failed' });
    expect(calendarProblem(new Error('Netz'))).toMatchObject({ kind: 'error' });
  });
});
