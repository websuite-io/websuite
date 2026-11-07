/**
 * Status und Priorität eines Tickets - müssen zu `Ticket.STATUSES`/`PRIORITIES` in
 * `backend/models.py` passen. Die Farbe ist eine Badge-Variante, der Name ein Schlüssel für `t()`.
 */

import type { BadgeVariant } from '#core/design/ui/badge/index.ts';

export const STATUSES = [
  { value: 'open', labelKey: 'tickets.status.open', variant: 'info' },
  { value: 'in_progress', labelKey: 'tickets.status.inProgress', variant: 'warning' },
  { value: 'waiting', labelKey: 'tickets.status.waiting', variant: 'secondary' },
  { value: 'done', labelKey: 'tickets.status.done', variant: 'success' }
] as const satisfies readonly { value: string; labelKey: string; variant: BadgeVariant }[];

export const PRIORITIES = [
  { value: 'low', labelKey: 'tickets.priority.low' },
  { value: 'normal', labelKey: 'tickets.priority.normal' },
  { value: 'high', labelKey: 'tickets.priority.high' }
] as const;

/** Was nicht erledigt ist - die Vorgabe der Liste. */
export const OPEN_STATUSES = ['open', 'in_progress', 'waiting'];

export function statusLabelKey(value: string): string {
  return STATUSES.find((s) => s.value === value)?.labelKey ?? value;
}

export function statusVariant(value: string): BadgeVariant {
  return STATUSES.find((s) => s.value === value)?.variant ?? 'outline';
}

export function priorityLabelKey(value: string): string {
  return PRIORITIES.find((p) => p.value === value)?.labelKey ?? value;
}

/** Name eines Kontos fürs Auge - Vor- und Nachname, sonst der Anmeldename. */
export function memberName(member: { username: string; first_name: string; last_name: string } | undefined): string {
  if (!member) return '';
  return [member.first_name, member.last_name].filter(Boolean).join(' ') || member.username;
}
