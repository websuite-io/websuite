import type { PortalLook } from '#core/api/brand.ts';
/** Was `/api/portal` und `/api/kundenportal` liefern (`backend/api.py`). */

export interface PortalTicket {
  id: string;
  number: string;
  title: string;
  description: string;
  status: string;
  created_at: string;
  updated_at: string;
  closed_at: string | null;
  /** Neu für diesen Zugang: das Team hat seit dem letzten Öffnen geantwortet oder den Status geändert (nur in der Liste). */
  unread?: boolean;
}

export interface PortalEvent {
  id: string;
  kind: 'created' | 'comment' | 'status_change' | 'cancelled';
  created_at: string;
  body: string;
  status_from: string;
  status_to: string;
  from_customer: boolean;
  author: string;
  /** Angehängte Dateien (Kunden-Portal 0.4) - nur an Einträgen, die der Kunde sieht. */
  attachments: PortalAttachment[];
}

export interface PortalAttachment {
  id: string;
  name: string;
  size: number;
  content_type: string;
  url: string;
}

/** Rechnungen eines Zugangs: keine, die an Leistungen seiner Projekte, alle. */
export type InvoiceLevel = 'none' | 'projects' | 'all';

/** Was ein Zugang im Portal darf (Kunden-Portal 0.5, `backend/access.py`) - geprüft wird am Server. */
export interface PortalRights {
  /** Portal-Admin: sieht alles, verwaltet Zugänge. */
  admin: boolean;
  /** `'all'` oder die Kennungen der erlaubten Projekte. */
  projects: 'all' | string[];
  invoices: InvoiceLevel;
  read_only: boolean;
  manage_accounts: boolean;
}

/** Ein Projekt, das man einem Zugang geben kann - „Support“ auch ohne Freigabe fürs Portal. */
export interface PortalProjectChoice {
  id: string;
  number: string;
  name: string;
  support: boolean;
}

export interface PortalMe {
  /** `id` nur in der Kundenansicht des Teams - der Kunde bekommt die Kennung nicht. */
  organization: { name: string; id?: string } | null;
  user: { first_name: string; last_name: string; username: string };
  /** Das Team sieht das Portal in der Kundenansicht (nur lesen). */
  preview?: boolean;
  /** Was dieser Zugang darf - in der Kundenansicht wie ein Admin, aber nur lesen. */
  access: PortalRights;
}

/** Ein Zugang, wie ihn ein Portal-Admin sieht (`/api/portal/accounts`) - ohne Benutzername und Anmeldelink. */
export interface PortalAccessEntry {
  id: number;
  email: string;
  first_name: string;
  last_name: string;
  active: boolean;
  created_at: string;
  last_login: string | null;
  rights: PortalRights;
  contact_id: string;
}

export interface PortalAccount {
  id: number;
  username: string;
  email: string;
  first_name: string;
  last_name: string;
  active: boolean;
  created_at: string;
  last_login: string | null;
  /** Hat der Kunde ein eigenes Passwort - sonst meldet er sich nur über den Anmeldelink an. */
  password_set: boolean;
  /** Gibt es einen gültigen Anmeldelink? */
  link_active: boolean;
  /** Was der Zugang im Portal darf (0.5). */
  rights: PortalRights;
  /** Der Kontakt der Organisation im CRM. */
  contact_id: string;
  /** Das Unternehmen des Zugangs (Core 1.3.5, Stufe 4) - nur in der Liste des Teams. */
  company_id?: string;
  /** Zweiter Faktor eingerichtet (Core 1.3.8). */
  two_factor?: boolean;
}

/** Ein offener Einladungslink (Stufe 2) - wie ihn das Team im CRM sieht; das Geheimnis nie. */
export interface PortalInvitation {
  id: string;
  email: string;
  first_name: string;
  last_name: string;
  created_at: string;
  expires_at: string;
  /** Name dessen, der eingeladen hat. */
  created_by: string;
  /** Vorgegebene Rechte - `null`: die Vorgabe (der Erste wird ohnehin Portal-Admin). */
  rights: PortalRights | null;
}

/** Wen ein neuer Einladungslink vorschlägt: der Ansprechpartner, sonst die Mail der Organisation. */
export interface PortalInvitee {
  email: string;
  first_name: string;
  last_name: string;
  contact_id: string;
}

/** Stand einer Organisation im Portal - auch die Spalte „Portal“ in der Liste des CRM. */
export type PortalState = 'registered' | 'invited' | '';

/** Was die Seite hinter dem Einladungslink über einen gültigen Link erfährt. */
export interface InvitationCheck {
  organization: string;
  email: string;
  first_name: string;
  last_name: string;
  /** Das Aussehen des Unternehmens, zu dem eingeladen wird (Core 1.3.5, Stufe 4) - `null` bei nur einem. */
  company: PortalLook | null;
}

/** Was die Karte „Ihr Ansprechpartner“ zeigt (`/api/portal/contact`, 0.5) - Links baut der Server. */
export interface PortalContactCard {
  name: string;
  role: string;
  phone: string;
  email: string;
  /** Adresse des Fotos (Profilbild eines Kontos des Teams) - `null`: Initialen. */
  photo: string | null;
  links: { tel: string; whatsapp: string; mailto: string };
}

/** Die Felder eines Ansprechpartners im Formular des Teams. */
export interface ContactValues {
  name: string;
  role: string;
  phone: string;
  /** Leer: dieselbe Nummer wie `phone`. */
  whatsapp: string;
  whatsapp_text: string;
  email: string;
  /** Das Konto des Teams, dessen Profilbild das Foto ist. */
  photo_user_id: number | null;
}

/** Ein Konto des Teams zur Wahl des Fotos. */
export interface ContactTeamChoice {
  id: number;
  name: string;
  photo: string | null;
}

/** Ein Projekt im Filter der Anliegen (0.6). */
export interface PortalProjectFilter {
  id: string;
  number: string;
  name: string;
}

/** Welche Mails der Zugang bekommt (0.6) - `rating_available`: nur mit `tickets.zufriedenheit`. */
export interface PortalNotifications {
  replies: boolean;
  status: boolean;
  rating: boolean;
  rating_available: boolean;
  /** Mails, die Erweiterungen anmelden - `kind` ist die Kennung der Erweiterung, ihr Text `<kind>.mail`. */
  more: { kind: string; on: boolean }[];
}

export interface PortalProfile {
  email: string;
  /** Eine neue Adresse, die noch bestätigt werden muss - leer ohne. */
  pending_email: string;
  notifications: PortalNotifications;
  mail_ready: boolean;
}

/** Eine Anmeldung (0.6) - gekürzte Adresse, Browser und System, nie die volle IP. */
export interface PortalLogin {
  id: number;
  at: string;
  device: string;
  origin: string;
  /** Diese Sitzung. */
  current: boolean;
  /** Noch angemeldet. */
  active: boolean;
}
