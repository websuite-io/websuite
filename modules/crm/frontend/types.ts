/**
 * Die Begriffe des CRM - Organisation (mit Status in der Pipeline), Kontakt, Chronik-Eintrag.
 *
 * Spiegelt die Spalten in `modules/crm/backend/tables.py`. Alle vier Tabellen
 * sind gemeinsam: `user_id` heisst hier „angelegt von", nicht „gehört".
 */

import type { LeadStatus } from './lib/status';

export interface PhoneParts {
  phone_country: string;
  phone_area: string;
  phone_number: string;
  phone_extension: string;
}

interface Synced {
  id: string;
  /** Das Unternehmen (CRM 0.8) - bei der Organisation das, in dem sie angelegt wurde. */
  company_id?: string;
  company_name?: string;
  user_id: number | null;
  created_at: string;
  updated_at: string;
  external_id: string;
  synced_at: string | null;
}

export interface Organization extends Synced, PhoneParts {
  display_id: string;
  name: string;
  kind: string;
  industry: string;
  street: string;
  postal_code: string;
  city: string;
  country: string;
  website: string;
  email: string;
  notes: string;
  // Seit CRM 0.7 führt die Organisation den Status; ihre Leads werden abgeglichen. Seit CRM 0.8 der
  // des Unternehmens, in dem man arbeitet - leer: dort ohne Status (gemeinsame Kundenkartei).
  status: LeadStatus | '';
  source: string;
  assigned_to_id: number | null;
  last_contacted_at: string | null;
  /** Der Ansprechpartner - ein Kontakt dieser Organisation. */
  contact_id: string | null;
  /** Merkmale anderer Module, `<modul>.<name>` (Stufe 2) - nur lesbar, etwa `kampagnen.utm_campaign`. */
  attributes: Record<string, string>;
  // Abgeleitet, nur lesbar.
  assigned_to_username: string;
  contact_first_name: string;
  contact_last_name: string;
  contact_email: string;
  contact_role: string;
  contact_phone_country: string;
  contact_phone_area: string;
  contact_phone_number: string;
  contact_phone_extension: string;
}

export interface Contact extends Synced, PhoneParts {
  display_id: string;
  organization_id: string;
  first_name: string;
  last_name: string;
  role: string;
  email: string;
  linkedin_url: string;
  /** Sprache der Mails an den Kontakt (Ticket 0.7) - leer, `de`, `en`. */
  language?: string;
  /** Adresse aus dem Kunden-Portal, nicht bestätigt (Kunden-Portal 1.0) - ordnet keine Mails zu. */
  email_unconfirmed?: boolean;
  notes: string;
  /** Abgeleitet, nur lesbar. */
  organization_name: string;
}

export type ActivityKind = 'call' | 'email' | 'note' | 'status_change' | 'change' | 'created' | 'followup' | 'merged';

export interface Activity extends Synced {
  display_id: string;
  organization_id: string;
  contact_id: string | null;
  kind: ActivityKind;
  occurred_at: string;
  reached: boolean | null;
  call_type_id: string | null;
  call_type_name: string;
  not_reached_reason: string;
  outcomes: string[];
  appointment: boolean | null;
  duration_seconds: number | null;
  script_id: string | null;
  script_title: string;
  path: string[];
  answers: { section_id: string; text: string }[];
  status_from: string;
  status_to: string;
  changes: Record<string, [string, string]>;
  summary: string;
  notes: string;
  contact_first_name: string;
  contact_last_name: string;
}

/** Ein Konto aus `team_members` - nur Name, nichts sonst. */
export interface TeamMember {
  id: number;
  username: string;
  first_name: string;
  last_name: string;
}

/** Eine Wiedervorlage (CRM 0.8) - `crm_followups`. */
export interface FollowUp {
  id: string;
  user_id: number | null;
  created_at: string;
  updated_at: string;
  organization_id: string;
  contact_id: string | null;
  kind: 'call' | 'email' | 'task';
  title: string;
  notes: string;
  due_at: string;
  assigned_to_id: number | null;
  done_at: string | null;
  done_by_id: number | null;
  organization_name: string;
  organization_display_id: string;
  contact_first_name: string;
  contact_last_name: string;
}
