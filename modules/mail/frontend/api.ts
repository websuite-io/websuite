import { csrfToken } from '#core/api/csrf.ts';
import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';

/** Das Modul im Browser - Gegenstück: `modules/mail/backend/api.py`. */

export interface Mailbox {
  id: string;
  label: string;
  active: boolean;
  // Nur für Administratoren:
  connection_id?: string;
  connection?: string;
  address?: string;
  company_id?: string;
  company_name?: string;
  all_companies?: boolean;
  groups?: string[];
  folder?: string;
  mark_seen?: boolean;
  sender_check?: SenderCheck;
  /** Kennung des eigenen Mailservers in `Authentication-Results` (mehrere mit Komma). */
  authserv_id?: string;
  max_mb_per_day?: number;
  last_fetch_at?: string | null;
  last_fetch_ok?: boolean | null;
  last_error?: string;
  messages?: number;
}

export interface Address {
  name: string;
  addr: string;
}

export interface MailAttachment {
  id: string;
  name: string;
  size: number;
  content_type: string;
  url: string;
}

export interface MailLink {
  id: string;
  target: string;
  target_id: string;
  kind: string;
  label: string;
  href: string;
  auto: boolean;
}

export interface MailMessage {
  id: string;
  mailbox_id: string;
  mailbox: string;
  direction: 'in' | 'out';
  thread_key: string;
  subject: string;
  from_name: string;
  from_addr: string;
  to: Address[];
  date: string | null;
  preview: string;
  automatic: boolean;
  count?: number;
  cc?: Address[];
  reply_to?: string;
  /** Wohin eine Antwort geht - `Reply-To` nur zur Domain des Absenders. */
  reply_address?: string;
  reply_to_ignored?: boolean;
  /** Was der Mailserver über den Absender sagt: `pass`, `fail` oder leer. */
  sender_check?: '' | 'pass' | 'fail';
  text?: string;
  from_html?: boolean;
  /** Es gibt eine HTML-Ansicht (`loadHtml`). */
  has_html?: boolean;
  truncated?: boolean;
  sent_by?: string;
  attachments?: MailAttachment[];
  links?: MailLink[];
}

export interface Thread {
  subject: string;
  mailbox: string;
  mailbox_id: string;
  can_send: boolean;
  messages: MailMessage[];
}

export interface TargetGroup {
  target: string;
  kind: string;
  results: { id: string; label: string; detail: string }[];
}

export interface MailboxDraft {
  label: string;
  connection_id: string;
  company_id: string;
  all_companies: boolean;
  groups: string[];
  folder: string;
  mark_seen: boolean;
  sender_check: SenderCheck;
  authserv_id: string;
  max_mb_per_day: number;
  active: boolean;
}

/** Nur geprüfte Absender zuordnen: `auto` wenn der Server prüft, `require` immer, `off` aus. */
export type SenderCheck = 'auto' | 'require' | 'off';

async function call<T>(path: string, init: RequestInit = {}): Promise<T> {
  const response = await apiFetch(path, init);
  const data = await readJson<T>(response);
  if (!response.ok) throw new Error(failureMessage(response, data));
  return data as T;
}

/** Ändernde Aufrufe tragen Djangos CSRF-Zeichen - ohne lehnt der Server sie ab. */
const json = (method: string, body: unknown): RequestInit => ({
  method,
  headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
  body: JSON.stringify(body)
});
const remove = (): RequestInit => ({ method: 'DELETE', headers: { 'X-CSRFToken': csrfToken() } });

export const loadMailboxes = () => call<{ mailboxes: Mailbox[]; admin: boolean; can_send: boolean }>('/api/mail/mailboxes');
export const createMailbox = (draft: MailboxDraft) => call<Mailbox>('/api/mail/mailboxes', json('POST', draft));
export const updateMailbox = (id: string, draft: MailboxDraft) => call<Mailbox>(`/api/mail/mailboxes/${id}`, json('PUT', draft));
export const deleteMailbox = (id: string) => call<{ ok: boolean }>(`/api/mail/mailboxes/${id}`, remove());
export const fetchNow = (id: string) =>
  call<{ ok: boolean; new: number; detail: string }>(`/api/mail/mailboxes/${id}/fetch`, json('POST', {}));

export function loadThreads(params: { mailbox?: string; q?: string; filter?: string }) {
  const query = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) if (value) query.set(key, value);
  return call<{ threads: MailMessage[] }>(`/api/mail/threads?${query}`).then((d) => d.threads);
}

export const loadThread = (id: string) => call<Thread>(`/api/mail/threads/${id}`);
export const searchTargets = (q: string) =>
  call<{ groups: TargetGroup[] }>(`/api/mail/targets?q=${encodeURIComponent(q)}`).then((d) => d.groups);
export const addLink = (messageId: string, target: string, targetId: string) =>
  call<MailLink>(`/api/mail/messages/${messageId}/links`, json('POST', { target, target_id: targetId }));
export const removeLink = (messageId: string, linkId: string) =>
  call<{ ok: boolean }>(`/api/mail/messages/${messageId}/links/${linkId}`, remove());
export const sendReply = (messageId: string, body: string) =>
  call<MailMessage>(`/api/mail/messages/${messageId}/reply`, json('POST', { body }));
/** Die HTML-Ansicht: ein Dokument für `srcdoc` (bereinigt, mit CSP) und die Zahl der blockierten Bilder. */
export interface HtmlView {
  document: string;
  blocked: number;
}

export const loadHtml = (messageId: string) => call<HtmlView>(`/api/mail/messages/${messageId}/html`);
/** „Bilder laden“ - der Server holt sie und bettet sie ein. */
export const loadHtmlImages = (messageId: string) =>
  call<HtmlView>(`/api/mail/messages/${messageId}/html/images`, json('POST', {}));
export const loadMailSettings = () => call<{ interval_minutes: number }>('/api/mail/settings');
export const saveMailSettings = (minutes: number) =>
  call<{ interval_minutes: number }>('/api/mail/settings', json('PUT', { interval_minutes: minutes }));
