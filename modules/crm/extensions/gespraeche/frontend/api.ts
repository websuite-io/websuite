import { csrfToken } from '#core/api/csrf.ts';
import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';

/**
 * Gespräche (`crm.gespraeche`) am Server - `/api/crm/gespraeche` (alle mit Zugang zum CRM) und
 * `/api/crm/gespraeche/einstellungen` (nur Administratoren). Geprüft wird alles dort.
 */

const BASE = '/api/crm/gespraeche';

export interface Kind {
  key: string;
  label: string;
  enabled: boolean;
  /** 1–5: die Farben `chart-*` des Designs. */
  tone: number;
  /** Ein Status, den das Speichern vorschlägt (nach dem Closing „Kunde“) - leer: keiner. */
  suggest_status: string;
}

export interface Options {
  kinds: Kind[];
  max_mb: number;
  storage: 'nextcloud' | 'local';
  extensions: string[];
  placeholders: string[];
  /** Nur mit `organization_id`: wohin Dateien dieser Organisation gehen. */
  target?: { storage: 'nextcloud' | 'local'; path: string };
}

export interface ConversationFile {
  id: string;
  name: string;
  size: number;
  content_type: string;
  kind: 'transcript' | 'video' | 'audio';
  storage: 'local' | 'nextcloud';
  url: string;
  nextcloud_url: string;
  has_text: boolean;
  text_length: number;
  created_at: string;
  user_id: number | null;
}

export interface Conversation {
  id: string;
  organization_id: string;
  organization_name: string;
  organization_display_id: string;
  company_id: string;
  kind: string;
  kind_label: string;
  tone: number;
  occurred_at: string;
  duration_minutes: number | null;
  location: string;
  link: string;
  outcome: string;
  next_step: string;
  /** Der Anfang der Notizen. */
  snippet: string;
  /** Bei einer Suche: die Stelle, an der sie traf (Notizen oder Transkript). */
  match: string;
  contacts: { id: string; name: string; role: string }[];
  participants: { id: number; name: string }[];
  user_id: number | null;
  user_name: string;
  created_at: string;
  updated_at: string;
  files: ConversationFile[];
  activity_id: string | null;
  /** Nur in der Einzelansicht und nach dem Speichern. */
  notes?: string;
  /** Nach dem Speichern: der Status, der gesetzt wurde. */
  status_set?: string;
}

export interface Draft {
  organization_id?: string;
  kind: string;
  occurred_at: string;
  duration_minutes: number | null;
  location: string;
  link: string;
  notes: string;
  outcome: string;
  next_step: string;
  contact_ids: string[];
  participant_ids: number[];
  set_status?: boolean;
}

export interface Template {
  id: string;
  kind: string;
  name: string;
  body: string;
  position: number;
  is_default: boolean;
  company_id: string | null;
}

export interface Settings {
  kinds: Kind[];
  storage: 'nextcloud' | 'local';
  max_mb: number;
  hard_max_mb: number;
}

async function parsed<T>(response: Response): Promise<T> {
  const body = await readJson<T>(response);
  if (!response.ok || body === null) throw new Error(failureMessage(response, body));
  return body;
}

const json = (method: string, body?: unknown): RequestInit => ({
  method,
  headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
  body: body === undefined ? undefined : JSON.stringify(body)
});

const id = (value: string) => encodeURIComponent(value);

export const loadOptions = async (organizationId = '') =>
  parsed<Options>(await apiFetch(`${BASE}/options${organizationId ? `?organization_id=${id(organizationId)}` : ''}`));

export interface Filter {
  organization_id?: string;
  kind?: string;
  from?: string;
  to?: string;
  participant?: string;
  q?: string;
  limit?: number;
  offset?: number;
}

export async function loadConversations(filter: Filter = {}): Promise<{ total: number; items: Conversation[] }> {
  const query = new URLSearchParams();
  for (const [key, value] of Object.entries(filter)) if (value !== undefined && value !== '') query.set(key, String(value));
  return parsed(await apiFetch(`${BASE}/conversations?${query}`));
}

export const loadConversation = async (conversationId: string) =>
  parsed<Conversation>(await apiFetch(`${BASE}/conversations/${id(conversationId)}`));
export const createConversation = async (draft: Draft) =>
  parsed<Conversation>(await apiFetch(`${BASE}/conversations`, json('POST', draft)));
export const updateConversation = async (conversationId: string, draft: Partial<Draft>) =>
  parsed<Conversation>(await apiFetch(`${BASE}/conversations/${id(conversationId)}`, json('PUT', draft)));
export const deleteConversation = async (conversationId: string) =>
  parsed<{ ok: boolean }>(await apiFetch(`${BASE}/conversations/${id(conversationId)}`, json('DELETE')));

export const loadText = async (fileId: string) =>
  parsed<{ id: string; name: string; text: string }>(await apiFetch(`${BASE}/files/${id(fileId)}/text`));
export const deleteFile = async (fileId: string) =>
  parsed<{ ok: boolean }>(await apiFetch(`${BASE}/files/${id(fileId)}`, json('DELETE')));

/** So viele Dateien nimmt der Server je Anfrage (`files.MAX_PER_REQUEST`); mehr gehen nacheinander. */
export const FILES_PER_REQUEST = 5;

/**
 * Dateien hochladen - mit `XMLHttpRequest`, weil nur das den Fortschritt beim Senden meldet
 * (`onprogress` von 0 bis 1). Grosse Aufnahmen dauern; ohne Balken sähe es aus wie hängengeblieben.
 * Je Anfrage höchstens `FILES_PER_REQUEST` Dateien; der Fortschritt zählt über alle.
 */
export async function uploadFiles(conversationId: string, files: File[], onprogress?: (share: number) => void): Promise<ConversationFile[]> {
  const total = files.reduce((sum, file) => sum + file.size, 0) || 1;
  const stored: ConversationFile[] = [];
  let done = 0;
  for (let start = 0; start < files.length; start += FILES_PER_REQUEST) {
    const batch = files.slice(start, start + FILES_PER_REQUEST);
    const size = batch.reduce((sum, file) => sum + file.size, 0);
    stored.push(...(await uploadBatch(conversationId, batch, (share) => onprogress?.((done + share * size) / total))));
    done += size;
  }
  return stored;
}

function uploadBatch(conversationId: string, files: File[], onprogress?: (share: number) => void): Promise<ConversationFile[]> {
  return new Promise((resolve, reject) => {
    const form = new FormData();
    for (const file of files) form.append('files', file, file.name);
    const request = new XMLHttpRequest();
    request.open('POST', `${BASE}/conversations/${id(conversationId)}/files`);
    request.setRequestHeader('X-CSRFToken', csrfToken());
    request.withCredentials = true;
    request.upload.onprogress = (event) => {
      if (event.lengthComputable) onprogress?.(event.loaded / event.total);
    };
    request.onerror = () => reject(new Error('network'));
    request.onload = () => {
      let body: unknown = null;
      try {
        body = JSON.parse(request.responseText);
      } catch {
        body = null;
      }
      if (request.status >= 200 && request.status < 300) resolve(body as ConversationFile[]);
      else {
        const detail = (body as { detail?: string } | null)?.detail;
        reject(new Error(typeof detail === 'string' ? detail : `HTTP ${request.status}`));
      }
    };
    request.send(form);
  });
}

export const loadTemplates = async (kind = '') =>
  parsed<Template[]>(await apiFetch(`${BASE}/templates${kind ? `?kind=${id(kind)}` : ''}`));
export const createTemplate = async (template: Partial<Template>) =>
  parsed<Template>(await apiFetch(`${BASE}/templates`, json('POST', template)));
export const updateTemplate = async (templateId: string, change: Partial<Template>) =>
  parsed<Template>(await apiFetch(`${BASE}/templates/${id(templateId)}`, json('PUT', change)));
export const deleteTemplate = async (templateId: string) =>
  parsed<{ ok: boolean }>(await apiFetch(`${BASE}/templates/${id(templateId)}`, json('DELETE')));
export const renderTemplate = async (templateId: string, draft: Partial<Draft>) =>
  parsed<{ text: string }>(await apiFetch(`${BASE}/templates/${id(templateId)}/render`, json('POST', draft)));

export const loadSettings = async () => parsed<Settings>(await apiFetch(`${BASE}/einstellungen`));
export const saveSettings = async (change: Partial<Settings>) =>
  parsed<Settings>(await apiFetch(`${BASE}/einstellungen`, json('PUT', change)));
