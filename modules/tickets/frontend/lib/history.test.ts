import { describe, expect, it } from 'vitest';
import { describeEvent, splitLink } from './history';
import { de } from '../messages';
import type { TicketEvent } from '../types';

const t = (key: string, params: Record<string, string | number> = {}) =>
  (de[key as keyof typeof de] ?? key).replace(/\{(\w+)\}/g, (_, name) => String(params[name] ?? ''));
const team = new Map([[2, { id: 2, username: 'ben', first_name: 'Ben', last_name: 'Berg' }]]);
const base: TicketEvent = {
  id: '1', user_id: 1, created_at: '', ticket_id: 't', kind: 'created', body: '', status_from: '', status_to: '', changes: {}, public: false, from_customer: false
};

describe('Verlauf eines Tickets', () => {
  it('nennt Statuswechsel mit den Namen der Status', () => {
    expect(describeEvent({ ...base, kind: 'status_change', status_from: 'open', status_to: 'done' }, team, t)).toEqual([
      'Status: Offen → Erledigt'
    ]);
  });

  it('nennt die Zuteilung mit dem Namen und die Priorität übersetzt', () => {
    const event = { ...base, kind: 'change' as const, changes: { assigned_to_id: ['', '2'] as [string, string], priority: ['normal', 'high'] as [string, string] } };
    expect(describeEvent(event, team, t)).toEqual(['Zugeteilt an: – → Ben Berg', 'Priorität: Normal → Hoch']);
  });

  it('nennt Zusammenführen und Kategorien mit Namen (Ticket 0.6)', () => {
    expect(describeEvent({ ...base, kind: 'merged', merged_from: 'O5T2' }, team, t)).toEqual(['hat O5T2 hierher zusammengeführt']);
    const event = { ...base, kind: 'change' as const, changes: { category: ['', 'druck'] as [string, string] } };
    expect(describeEvent(event, team, t, { druck: 'Drucker' })).toEqual(['Kategorie: – → Drucker']);
  });

  it('nennt Aufteilen in beide Richtungen und verweist auf das andere Ticket (Ticket 0.7)', () => {
    const to = { ...base, kind: 'split' as const, changes: { split_to: ['neu-id', 'O5T9'] as [string, string] } };
    const from = { ...base, kind: 'split' as const, changes: { split_from: ['alt-id', 'O5T2'] as [string, string] } };
    expect(describeEvent(to, team, t)).toEqual(['hat Kommentare nach O5T9 aufgeteilt']);
    expect(describeEvent(from, team, t)).toEqual(['aufgeteilt aus O5T2']);
    expect([splitLink(to), splitLink(from), splitLink(base)]).toEqual(['neu-id', 'alt-id', null]);
  });
});
