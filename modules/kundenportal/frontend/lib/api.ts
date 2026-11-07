/** Die Endpunkte des Kunden-Portals - für Kunden (`/api/portal`) und für Admins (`/api/kundenportal`). */

import { csrfToken } from '#core/api/csrf.ts';
import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';
import type {
  ContactTeamChoice,
  ContactValues,
  InvitationCheck,
  PortalAccessEntry,
  PortalAccount,
  PortalAttachment,
  PortalContactCard,
  PortalEvent,
  PortalInvitation,
  PortalInvitee,
  PortalMe,
  PortalLogin,
  PortalProfile,
  PortalNotifications,
  PortalProjectChoice,
  PortalProjectFilter,
  PortalRights,
  PortalState,
  PortalTicket
} from '../types';

async function call<T>(url: string, method = 'GET', body?: unknown): Promise<T> {
  const init: RequestInit = { method };
  if (method !== 'GET') {
    init.headers = { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() };
    init.body = JSON.stringify(body ?? {});
  }
  const response = await apiFetch(url, init);
  const data = await readJson<T>(response);
  if (!response.ok || data === null) throw new Error(failureMessage(response, data));
  return data;
}

// --- Kunden ------------------------------------------------------------------

/** Eigene Daten als ZIP (Kunden-Portal 1.0) - frisch angemeldet; die Anmeldung fragt `apiFetch` selbst nach. */
export async function downloadOwnData(): Promise<{ blob: Blob; name: string }> {
  const response = await apiFetch('/api/portal/export', { method: 'POST', headers: { 'X-CSRFToken': csrfToken() } });
  if (!response.ok) throw new Error(failureMessage(response, await readJson(response)));
  const disposition = response.headers.get('Content-Disposition') ?? '';
  const name = /filename="([^"]+)"/.exec(disposition)?.[1] ?? 'meine-daten.zip';
  return { blob: await response.blob(), name };
}

export const loadMe = () => call<PortalMe>('/api/portal/me');

// Das eigene Konto (0.6): Benachrichtigungen, Aktivität, E-Mail ändern - Heikles fragt `apiFetch` nach der Anmeldung.
export const loadProfile = () => call<PortalProfile>('/api/portal/profile');
export const saveNotifications = (
  values: Partial<Omit<PortalNotifications, 'rating_available' | 'more'>> & { more?: Record<string, boolean> }
) =>
  call<PortalNotifications>('/api/portal/profile/notifications', 'PUT', values);
export const loadActivity = async () => (await call<{ logins: PortalLogin[] }>('/api/portal/profile/activity')).logins;
export const endOtherSessions = () => call<{ ended: number; logins: PortalLogin[] }>('/api/portal/profile/activity/others', 'POST');
export const endSession = (id: number) => call<{ ended: number; logins: PortalLogin[] }>(`/api/portal/profile/activity/${id}`, 'DELETE');
export const requestEmailChange = (email: string) => call<{ pending_email: string }>('/api/portal/profile/email', 'POST', { email });
export const confirmEmailChange = (secret: string) => call<{ email: string }>('/api/portal/profile/email/confirm', 'POST', { secret });
export const cancelEmailChange = () => call<{ pending_email: string }>('/api/portal/profile/email', 'DELETE');
/** `q` sucht in Betreff, Text, Nummer und öffentlichem Verlauf; `state` `open`/`done` (Kunden-Portal 1.0) - am Server. */
/** Die Anliegen und die Projekte zur Wahl (`projects`, leer ohne `kundenportal.projekte`). */
export async function loadTicketPage(q = '', state: '' | 'open' | 'done' = '', project = '') {
  const params = new URLSearchParams();
  if (q.trim()) params.set('q', q.trim());
  if (state) params.set('state', state);
  if (project) params.set('project', project);
  const query = params.toString();
  return call<{ tickets: PortalTicket[]; projects: PortalProjectFilter[] }>(`/api/portal/tickets${query ? `?${query}` : ''}`);
}
/** `q` sucht in Betreff, Text, Nummer und öffentlichem Verlauf; `state` `open`/`done`, `project` ein Projekt - am Server. */
export const loadTickets = async (q = '', state: '' | 'open' | 'done' = '', project = '') => (await loadTicketPage(q, state, project)).tickets;
export const loadTicket = (id: string) => call<PortalTicket & { history: PortalEvent[] }>(`/api/portal/tickets/${id}`);
/** `extra`: Felder von Erweiterungen (etwa `project_id`) - der Server reicht sie an sie weiter. */
export const createTicket = (title: string, description: string, extra: Record<string, string> = {}) =>
  call<PortalTicket>('/api/portal/tickets', 'POST', { ...extra, title, description });
export const resolveTicket = (id: string) => call<PortalTicket>(`/api/portal/tickets/${id}/resolve`, 'POST');
export const cancelTicket = (id: string) => call<PortalTicket>(`/api/portal/tickets/${id}/cancel`, 'POST');
export const reply = (id: string, body: string) => call<PortalEvent>(`/api/portal/tickets/${id}/replies`, 'POST', { body });

/** Dateien an das eigene Anliegen - an die eigene Antwort (`eventId`) oder ans Anlegen. */
export async function uploadAttachments(ticketId: string, files: File[], eventId = ''): Promise<PortalAttachment[]> {
  const form = new FormData();
  for (const file of files) form.append('files', file);
  if (eventId) form.append('event_id', eventId);
  const response = await apiFetch(`/api/portal/tickets/${ticketId}/attachments`, {
    method: 'POST',
    headers: { 'X-CSRFToken': csrfToken() },
    body: form
  });
  const data = await readJson<PortalAttachment[]>(response);
  if (!response.ok || data === null) throw new Error(failureMessage(response, data));
  return data;
}

// --- Zugänge im Portal (0.5): Portal-Admins und wer Zugänge verwalten darf ------

export interface PortalAccessList {
  accounts: PortalAccessEntry[];
  projects: PortalProjectChoice[];
  /** Der eigene Zugang und seine Rechte - mehr kann er nicht vergeben. */
  me: { id: number; rights: PortalRights };
  mail_ready: boolean;
}

export const loadPortalAccesses = () => call<PortalAccessList>('/api/portal/accounts');
/** Ein neuer Zugang - die Einladung mit Anmeldelink geht an seine Adresse (`invited`). */
export const createPortalAccess = (values: { first_name: string; last_name: string; email: string } & Partial<PortalRights>) =>
  call<{ account: PortalAccessEntry; invited: boolean }>('/api/portal/accounts', 'POST', values);
export const updatePortalAccess = (id: number, values: Partial<PortalRights> & { active?: boolean }) =>
  call<{ account: PortalAccessEntry }>(`/api/portal/accounts/${id}`, 'PUT', values);
export const deletePortalAccess = (id: number) => call<{ ok: boolean }>(`/api/portal/accounts/${id}`, 'DELETE');
/** Die Einladung erneut senden (Stufe 2): ein neuer Anmeldelink per Mail - der Verwalter sieht ihn nie. */
export const reinvitePortalAccess = (id: number) => call<{ ok: boolean }>(`/api/portal/accounts/${id}/invite`, 'POST');

// --- Einladungslink einlösen (ohne Anmeldung, Stufe 2) ----------------------------

/** Login-CSRF wie beim Anmeldelink: ohne Keks erst holen (`/api/auth/config` setzt ihn). */
async function publicCall<T>(url: string, body: unknown): Promise<T> {
  if (!csrfToken()) await apiFetch('/api/auth/config');
  return call<T>(url, 'POST', body);
}

/** Gilt der Link? Dann Organisation und Vorschläge - sonst wirft es mit der neutralen Meldung. */
export const checkInvitation = (secret: string) => publicCall<InvitationCheck>('/api/kundenportal/register/check', { secret });
/** Zugang anlegen und anmelden; der Link ist danach verbraucht. */
export const redeemInvitation = (values: {
  secret: string;
  email: string;
  first_name: string;
  last_name: string;
  password: string;
  password2: string;
}) => publicCall<{ ok: boolean }>('/api/kundenportal/register', values);

// --- Admins ------------------------------------------------------------------

export interface TeamAccountList {
  accounts: PortalAccount[];
  mail_ready: boolean;
  projects: PortalProjectChoice[];
  /** Offene Einladungslinks (Stufe 2). */
  invitations: PortalInvitation[];
  /** Wen ein neuer Link vorschlägt - `null`, wenn es die Organisation nicht gibt. */
  invitee: PortalInvitee | null;
  portal_state: PortalState;
  /** Das Unternehmen, in dem neue Zugänge und Einladungen entstehen (Core 1.3.5, Stufe 4). */
  company_id: string;
}

/** `companyId`: unter „Alle“ das gewählte Unternehmen fürs Anlegen - leer: das, in dem das Konto gerade arbeitet. */
const companyQuery = (companyId: string) => (companyId ? `company_id=${encodeURIComponent(companyId)}` : '');

export const loadAccounts = (organizationId: string, companyId = '') =>
  call<TeamAccountList>(
    `/api/kundenportal/accounts?organization_id=${encodeURIComponent(organizationId)}${companyId ? '&' + companyQuery(companyId) : ''}`
  );
/** Ein Einladungslink - frisch angemeldet; der Link nur jetzt im Klartext, mit `send` auch per Mail. */
export const createInvitation = (
  organizationId: string,
  values: { email: string; first_name: string; last_name: string; contact_id: string; send: boolean } & Partial<PortalRights>,
  companyId = ''
) =>
  call<{ invitation: PortalInvitation; link: string; sent: boolean }>('/api/kundenportal/invitations', 'POST', {
    organization_id: organizationId,
    ...(companyId ? { company_id: companyId } : {}),
    ...values
  });
export const revokeInvitation = (id: string) => call<{ ok: boolean }>(`/api/kundenportal/invitations/${encodeURIComponent(id)}`, 'DELETE');
export const createAccount = (
  organizationId: string,
  values: Partial<Omit<PortalAccount, 'rights'>> & Partial<PortalRights>,
  companyId = ''
) =>
  call<{ account: PortalAccount; link: string }>('/api/kundenportal/accounts', 'POST', {
    organization_id: organizationId,
    ...(companyId ? { company_id: companyId } : {}),
    ...values
  });
export const invite = (id: number) => call<{ ok: boolean }>(`/api/kundenportal/accounts/${id}/invite`, 'POST');
/** Ein neuer Anmeldelink - der alte gilt danach nicht mehr; nur jetzt im Klartext. */
export const newLink = (id: number) => call<{ account: PortalAccount; link: string }>(`/api/kundenportal/accounts/${id}/link`, 'POST');
export const resetPassword = (id: number) => call<{ account: PortalAccount; password: string }>(`/api/kundenportal/accounts/${id}/password`, 'POST');
export const resetTwoFactor = (id: number) => call<{ account: PortalAccount }>(`/api/kundenportal/accounts/${id}/two-factor`, 'DELETE');
export const setActive = (id: number, active: boolean) => call<{ account: PortalAccount }>(`/api/kundenportal/accounts/${id}`, 'PUT', { active });
/** Rechte eines Zugangs ändern (0.5) - frisch angemeldet; der letzte Portal-Admin bleibt. */
export const setRights = (id: number, rights: PortalRights) => call<{ account: PortalAccount }>(`/api/kundenportal/accounts/${id}`, 'PUT', rights);
/** Die Kundenansicht einer Organisation öffnen / beenden (nur Team, nur Sitzung, nur lesen). */
export const startPreview = (organizationId: string) =>
  call<{ ok: boolean; organization: { id: string; name: string } }>('/api/kundenportal/preview', 'POST', { organization_id: organizationId });
export const endPreview = () => call<{ ok: boolean }>('/api/kundenportal/preview', 'DELETE');
export const deleteAccount = (id: number) => call<{ ok: boolean }>(`/api/kundenportal/accounts/${id}`, 'DELETE');

// --- Ansprechpartner im Portal (0.5) ---------------------------------------------

/** Für den Kunden: der eigene Ansprechpartner oder die Vorgabe - `null`, wenn aus. */
export const loadPortalContact = async () => (await call<{ contact: PortalContactCard | null }>('/api/portal/contact')).contact;

export interface DefaultContact {
  contact: ContactValues & { active: boolean; photo: string | null };
  team: ContactTeamChoice[];
  /** Das Unternehmen, dessen Vorgabe das ist (Core 1.3.5, Stufe 4). */
  company_id: string;
}

/** Die Vorgabe für alle Kunden eines Unternehmens - nur Admins. `companyId` leer: das gewählte. */
export const loadDefaultContact = (companyId = '') =>
  call<DefaultContact>(`/api/kundenportal/contact${companyId ? '?' + companyQuery(companyId) : ''}`);
export const saveDefaultContact = (values: ContactValues & { active: boolean }, companyId = '') =>
  call<DefaultContact>('/api/kundenportal/contact', 'PUT', { ...values, ...(companyId ? { company_id: companyId } : {}) });

export interface OrganizationContactState {
  /** Der eigene Ansprechpartner der Organisation - `null`: es gilt die Vorgabe. */
  own: (ContactValues & { photo: string | null }) | null;
  /** Ist die Karte im Portal an? */
  active: boolean;
  /** Wen der Kunde gerade sieht - `own`: den eigenen. */
  shown: (PortalContactCard & { own: boolean }) | null;
  can_edit: boolean;
  team: ContactTeamChoice[];
  company_id: string;
}

/** Je Organisation **und** Unternehmen (Stufe 4) - `companyId` leer: das gewählte. */
const organizationContactUrl = (id: string, companyId = '') =>
  `/api/kundenportal/contact/organizations/${encodeURIComponent(id)}${companyId ? '?' + companyQuery(companyId) : ''}`;
export const loadOrganizationContact = (organizationId: string, companyId = '') =>
  call<OrganizationContactState>(organizationContactUrl(organizationId, companyId));
export const saveOrganizationContact = (organizationId: string, values: ContactValues, companyId = '') =>
  call<OrganizationContactState>(organizationContactUrl(organizationId), 'PUT', { ...values, ...(companyId ? { company_id: companyId } : {}) });
export const deleteOrganizationContact = (organizationId: string, companyId = '') =>
  call<OrganizationContactState>(organizationContactUrl(organizationId, companyId), 'DELETE');
