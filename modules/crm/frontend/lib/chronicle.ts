/**
 * Die Chronik als Text: was ein Eintrag sagt, und wie die Einträge sich ordnen.
 *
 * Statuswechsel, Änderungen und „angelegt" schreibt der Server selbst
 * (`modules/crm/backend/signals.py`); hier wird nur gelesen.
 */

import { translate } from '#core/i18n/translate.ts';
import type { Activity, ActivityKind, TeamMember } from '../types';
import { de, en } from '../messages';
import { statusLabelKey } from './status';

/**
 * Wer übersetzt: in der Oberfläche `t` aus `#core/i18n/i18n.svelte.ts`, damit der
 * Text beim Sprachwechsel neu gezeichnet wird. Ohne Angabe Deutsch - so bleibt
 * diese Datei ohne `$state` und unter `environment: 'node'` prüfbar.
 */
export type Translate = (key: string, vars?: Record<string, string | number>) => string;

const german: Translate = (key, vars) => translate({ de, en }, 'de', key, vars);

/** Die Art eines Eintrags als Schlüssel für `t()`. */
export const KIND_LABELS: Record<ActivityKind, string> = {
  call: 'crm.kind.call',
  email: 'crm.kind.email',
  note: 'crm.kind.note',
  status_change: 'crm.kind.statusChange',
  change: 'crm.kind.change',
  created: 'crm.kind.created',
  followup: 'crm.kind.followup',
  merged: 'crm.kind.merged'
};

/** Die Feldnamen der Server-Seite, wie ein Mensch sie liest - als Schlüssel für `t()`. */
const FIELD_LABELS: Record<string, string> = {
  name: 'crm.field.name',
  kind: 'crm.field.kind',
  street: 'crm.field.street',
  postal_code: 'crm.field.postalCode',
  city: 'crm.field.city',
  country: 'crm.field.country',
  website: 'crm.field.website',
  email: 'crm.field.email',
  phone_country: 'crm.field.phoneCountry',
  phone_area: 'crm.field.phoneArea',
  phone_number: 'crm.field.phoneNumber',
  phone_extension: 'crm.field.phoneExtension',
  first_name: 'crm.field.firstName',
  last_name: 'crm.field.lastName',
  role: 'crm.field.role',
  title: 'crm.field.title',
  source: 'crm.field.source',
  contact_id: 'crm.field.contact',
  assigned_to_id: 'crm.field.assignedTo'
};

export function personName(member: TeamMember | undefined | null, tr: Translate = german): string {
  if (!member) return tr('crm.person.unknown');
  const full = [member.first_name, member.last_name].filter(Boolean).join(' ');
  return full || member.username;
}

/** Die Zeile unter dem Titel eines Eintrags. */
/** `not_reached_reason` -> Teil des Schlüssels `crm.call.reason.*`. */
const REASON_KEYS: Record<string, string> = {
  voicemail: 'voicemail',
  busy: 'busy',
  wrong_number: 'wrongNumber',
  call_later: 'callLater'
};

export function describe(
  activity: Activity,
  people: Map<number, TeamMember> = new Map(),
  tr: Translate = german
): string {
  switch (activity.kind) {
    case 'status_change':
      return `${tr(statusLabelKey(activity.status_from))} → ${tr(statusLabelKey(activity.status_to))}`;
    case 'change':
      return Object.entries(activity.changes ?? {})
        .map(([field, [before, after]]) => {
          const label = FIELD_LABELS[field] ? tr(FIELD_LABELS[field]) : field;
          if (field === 'assigned_to_id') {
            const who = (id: string) => (id ? personName(people.get(Number(id)), tr) : tr('crm.person.nobody'));
            return `${label}: ${who(before)} → ${who(after)}`;
          }
          if (field === 'contact_id') return tr('crm.chronicle.fieldSwitched', { field: label });
          return `${label}: ${before || '–'} → ${after || '–'}`;
        })
        .join(' · ');
    case 'call': {
      const parts: string[] = [];
      if (activity.call_type_name) parts.push(activity.call_type_name);
      parts.push(tr(activity.reached ? 'crm.chronicle.reached' : 'crm.chronicle.notReached'));
      if (!activity.reached && activity.not_reached_reason) parts.push(tr(`crm.call.reason.${REASON_KEYS[activity.not_reached_reason] ?? activity.not_reached_reason}`));
      if (activity.appointment) parts.push(tr('crm.chronicle.appointment'));
      if (activity.duration_seconds) parts.push(formatDuration(activity.duration_seconds));
      if (activity.script_title) parts.push(tr('crm.chronicle.script', { title: activity.script_title }));
      return parts.join(' · ');
    }
    default:
      return tr(STORED_SUMMARIES[activity.summary] ?? activity.summary);
  }
}

/**
 * Was der Server und die Erfassung als `summary` speichern - auf Deutsch, weil
 * es gespeicherte Daten sind (`backend/signals.py`, `ActivityComposer`, MCP).
 * Beim Zeigen wird daraus die Sprache der Oberfläche; anderes steht, wie es ist.
 */
const STORED_SUMMARIES: Record<string, string> = {
  'Organisation angelegt': 'crm.chronicle.created.organization',
  'Kontakt angelegt': 'crm.chronicle.created.contact',
  'Lead angelegt': 'crm.chronicle.created.lead',
  'Organisation geändert': 'crm.chronicle.changed.organization',
  'Kontakt geändert': 'crm.chronicle.changed.contact',
  'Lead geändert': 'crm.chronicle.changed.lead',
  Notiz: 'crm.chronicle.stored.note',
  'E-Mail': 'crm.chronicle.stored.email',
  Anruf: 'crm.chronicle.stored.call',
  Gespräch: 'crm.chronicle.stored.conversation',
  'Nicht erreicht': 'crm.chronicle.stored.notReached'
};

export function formatDuration(seconds: number): string {
  const m = Math.floor(seconds / 60);
  const s = Math.floor(seconds % 60);
  return `${m}:${String(s).padStart(2, '0')} min`;
}

/** Einträge nach Kalendertag, neueste zuerst - für die Zwischenüberschriften. */
export function byDay(
  activities: Activity[],
  locale = 'de'
): { day: string; label: string; entries: Activity[] }[] {
  const sorted = [...activities].sort((a, b) =>
    a.occurred_at < b.occurred_at ? 1 : a.occurred_at > b.occurred_at ? -1 : 0
  );
  const groups: { day: string; label: string; entries: Activity[] }[] = [];
  for (const entry of sorted) {
    const date = new Date(entry.occurred_at);
    const day = date.toLocaleDateString('sv-SE'); // YYYY-MM-DD in Ortszeit
    let group = groups.at(-1);
    if (!group || group.day !== day) {
      group = {
        day,
        label: date.toLocaleDateString(locale, { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' }),
        entries: []
      };
      groups.push(group);
    }
    group.entries.push(entry);
  }
  return groups;
}
