import { describe as group, expect, it } from 'vitest';
import type { Activity } from '../types';
import { translate } from '#core/i18n/translate.ts';
import { de, en } from '../messages';
import { byDay, describe, formatDuration, personName } from './chronicle';

function entry(over: Partial<Activity>): Activity {
  return {
    id: crypto.randomUUID(), user_id: 1, created_at: '', updated_at: '', external_id: '', synced_at: null,
    display_id: 'O1KH1', organization_id: 'o', contact_id: null, kind: 'note',
    occurred_at: '2026-10-12T10:00:00Z', reached: null, appointment: null, duration_seconds: null,
    call_type_id: null, call_type_name: '', not_reached_reason: '', outcomes: [],
    script_id: null, script_title: '', path: [], answers: [], status_from: '', status_to: '',
    changes: {}, summary: '', notes: '', contact_first_name: '', contact_last_name: '',
    ...over
  };
}

group('Chronik', () => {
  it('beschreibt einen Statuswechsel mit Namen statt Kennungen', () => {
    expect(describe(entry({ kind: 'status_change', status_from: 'lead', status_to: 'quali_call' }))).toBe(
      'Lead → Quali-Call'
    );
  });

  it('beschreibt Änderungen mit Feldnamen, Zuteilung mit Personen', () => {
    const people = new Map([[2, { id: 2, username: 'ben', first_name: 'Ben', last_name: 'B' }]]);
    const text = describe(
      entry({ kind: 'change', changes: { city: ['Berlin', 'Köln'], assigned_to_id: ['', '2'] } }),
      people
    );
    expect(text).toBe('Ort: Berlin → Köln · Zugeteilt an: niemand → Ben B');
  });

  it('beschreibt einen Anruf', () => {
    expect(
      describe(entry({ kind: 'call', reached: true, appointment: true, duration_seconds: 95, script_title: 'Erstanruf' }))
    ).toBe('erreicht · Termin vereinbart · 1:35 min · Skript: Erstanruf');
  });

  it('nennt Anruftyp und den Grund, wenn niemand dran war', () => {
    expect(
      describe(entry({ kind: 'call', reached: false, call_type_name: 'Kaltakquise', not_reached_reason: 'voicemail' }))
    ).toBe('Kaltakquise · nicht erreicht · Mailbox');
  });

  it('übersetzt gespeicherte Texte des Servers, lässt eigene stehen', () => {
    const english = (key: string, vars?: Record<string, string | number>) =>
      translate({ de, en }, 'en', key, vars);
    expect(describe(entry({ kind: 'created', summary: 'Lead angelegt' }), new Map(), english)).toBe('Lead created');
    expect(describe(entry({ kind: 'note', summary: 'Notiz' }), new Map(), english)).toBe('Note');
    expect(describe(entry({ kind: 'note', summary: 'Rückruf am Montag' }), new Map(), english)).toBe(
      'Rückruf am Montag'
    );
  });

  it('gruppiert nach Tag, neueste zuerst', () => {
    const groups = byDay([
      entry({ occurred_at: '2026-10-10T09:00:00' }),
      entry({ occurred_at: '2026-10-12T09:00:00' }),
      entry({ occurred_at: '2026-10-12T15:00:00' })
    ]);
    expect(groups.map((g) => [g.day, g.entries.length])).toEqual([
      ['2026-10-12', 2],
      ['2026-10-10', 1]
    ]);
    expect(groups[0].entries[0].occurred_at).toBe('2026-10-12T15:00:00');
  });

  it('Namen und Dauer', () => {
    expect(personName({ id: 1, username: 'anna', first_name: '', last_name: '' })).toBe('anna');
    expect(personName(undefined)).toBe('Unbekannt');
    expect(formatDuration(5)).toBe('0:05 min');
  });
});
