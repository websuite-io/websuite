/**
 * Die Phasen eines Leads - eine feste Liste, entschieden am 12.10.2026.
 *
 * Muss zu `Lead.STATUSES` in `modules/crm/backend/models.py` passen; der Server
 * lehnt alles andere ab. Die Farbe ist eine Badge-Variante, kein Farbwert -
 * so folgt sie dem Design. Der Name steht als Schlüssel da (`labelKey`), den
 * die Oberfläche mit `t()` liest; der Wert in der Datenbank bleibt, wie er ist.
 */

import type { BadgeVariant } from '#core/design/ui/badge/index.ts';

export const LEAD_STATUSES = [
  { value: 'lead', labelKey: 'crm.status.lead', variant: 'outline' },
  { value: 'quali_call', labelKey: 'crm.status.qualiCall', variant: 'info' },
  { value: 'quali_call_followup', labelKey: 'crm.status.qualiCallFollowup', variant: 'info' },
  { value: 'mehrwert_call', labelKey: 'crm.status.valueCall', variant: 'info' },
  { value: 'mehrwert_call_followup', labelKey: 'crm.status.valueCallFollowup', variant: 'info' },
  { value: 'closing_call', labelKey: 'crm.status.closingCall', variant: 'warning' },
  { value: 'closing_call_followup', labelKey: 'crm.status.closingCallFollowup', variant: 'warning' },
  { value: 'kunde', labelKey: 'crm.status.customer', variant: 'success' },
  { value: 'unqualifiziert', labelKey: 'crm.status.unqualified', variant: 'secondary' },
  { value: 'gekuendigt', labelKey: 'crm.status.cancelled', variant: 'destructive' },
  { value: 'doppelt', labelKey: 'crm.status.duplicate', variant: 'secondary' },
  { value: 'defekt', labelKey: 'crm.status.invalid', variant: 'destructive' },
  { value: 'partner', labelKey: 'crm.status.partner', variant: 'secondary' }
] as const satisfies readonly { value: string; labelKey: string; variant: BadgeVariant }[];

export type LeadStatus = (typeof LEAD_STATUSES)[number]['value'];

const BY_VALUE = new Map<string, (typeof LEAD_STATUSES)[number]>(LEAD_STATUSES.map((s) => [s.value, s]));

/**
 * Der Schlüssel für `t()` - der Name der Phase in der Sprache, die gilt. Ein
 * unbekannter Wert kommt selbst zurück; `t()` zeigt ihn dann so, wie er ist.
 */
export function statusLabelKey(value: string | null | undefined): string {
  return (value && BY_VALUE.get(value)?.labelKey) || value || '';
}

export function statusVariant(value: string | null | undefined): BadgeVariant {
  return (value && BY_VALUE.get(value)?.variant) || 'outline';
}

/** Phasen, in denen noch telefoniert wird - für „nächster Lead" und die Handy-Liste. */
export const OPEN_STATUSES: LeadStatus[] = [
  'lead',
  'quali_call',
  'quali_call_followup',
  'mehrwert_call',
  'mehrwert_call_followup',
  'closing_call',
  'closing_call_followup'
];
