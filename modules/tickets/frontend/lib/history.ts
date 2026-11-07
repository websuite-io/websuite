/** Ein Eintrag im Verlauf als Satz - ohne Markup, damit er sich prüfen lässt. */

import { memberName, priorityLabelKey, statusLabelKey } from './status';
import type { TeamMember, TicketEvent } from '../types';

type Translate = (key: string, params?: Record<string, string | number>) => string;

const FIELD_KEYS: Record<string, string> = {
  title: 'tickets.field.title',
  priority: 'tickets.field.priority',
  assigned_to_id: 'tickets.field.assignedTo',
  organization_id: 'tickets.field.organization',
  contact_id: 'tickets.field.contact',
  category: 'tickets.field.category',
  queue: 'tickets.field.queue'
};

/** Wohin der Verweis eines Eintrags „aufgeteilt“ führt (Ticket 0.7) - die Kennung des anderen Tickets. */
export function splitLink(event: TicketEvent): string | null {
  if (event.kind !== 'split') return null;
  return (event.changes?.split_to ?? event.changes?.split_from)?.[0] ?? null;
}

/**
 * `categories`: Schlüssel → Name der Kategorien (Ticket 0.6) - sonst steht der Schlüssel da.
 */
export function describeEvent(
  event: TicketEvent,
  team: Map<number, TeamMember>,
  t: Translate,
  categories: Record<string, string> = {}
): string[] {
  if (event.kind === 'created') return [t('tickets.history.created')];
  if (event.kind === 'merged') return [t('tickets.history.merged', { number: event.merged_from ?? '' })];
  if (event.kind === 'cancelled') return [t('tickets.history.cancelled')];
  if (event.kind === 'split') {
    const to = event.changes?.split_to;
    if (to) return [t('tickets.history.splitTo', { number: to[1] ?? '' })];
    return [t('tickets.history.splitFrom', { number: event.changes?.split_from?.[1] ?? '' })];
  }
  if (event.kind === 'status_change') {
    return [t('tickets.history.status', { from: t(statusLabelKey(event.status_from)), to: t(statusLabelKey(event.status_to)) })];
  }
  if (event.kind === 'change') {
    return Object.entries(event.changes ?? {})
      // Organisation und Kontakt sind Kennungen - der Name stünde nicht im Verlauf, nur dass sich etwas geändert hat.
      .map(([field, [before, after]]) => {
        const show = (value: string) => {
          if (!value) return '–';
          if (field === 'assigned_to_id') return memberName(team.get(Number(value))) || value;
          if (field === 'priority') return t(priorityLabelKey(value));
          if (field === 'category') return categories[value] ?? value;
          if (field === 'organization_id' || field === 'contact_id') return '…';
          return value;
        };
        return t('tickets.history.changed', { field: t(FIELD_KEYS[field] ?? field), from: show(before), to: show(after) });
      });
  }
  return [];
}
