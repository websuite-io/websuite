/**
 * Dokumente im Portal (Kunden-Portal 1.0) - Endpunkte für Kunden (`/api/portal/documents`) und das
 * Team (`/api/kundenportal-dokumente`), Typ eines Dokuments und kleine Helfer.
 */

import { csrfToken } from '#core/api/csrf.ts';
import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';

export interface PortalDocument {
  id: string;
  title: string;
  name: string;
  size: number;
  content_type: string;
  created_at: string;
  from_customer: boolean;
  project_id: string;
  admins_only: boolean;
  /** Nur fürs Team. */
  company_id?: string;
  uploaded_by?: string;
  /** Nur im Portal: selbst hochgeladen - darf man wieder löschen. */
  mine?: boolean;
  /** Nur im Portal: `nextcloud` - aus dem Ordner der Organisation in Nextcloud. */
  source?: 'local' | 'nextcloud';
}

/** Was ein Administrator je Unternehmen einstellt. */
export interface DocumentSettings {
  customer_upload: boolean;
  nextcloud: boolean;
  nextcloud_folder: string;
  nextcloud_upload_folder: string;
  company_id: string;
}

async function call<T>(url: string, init: RequestInit = {}): Promise<T> {
  const method = init.method ?? 'GET';
  const headers: Record<string, string> = method === 'GET' ? {} : { 'X-CSRFToken': csrfToken() };
  if (typeof init.body === 'string') headers['Content-Type'] = 'application/json';
  const response = await apiFetch(url, { ...init, headers });
  const data = await readJson<T>(response);
  if (!response.ok || data === null) throw new Error(failureMessage(response, data));
  return data;
}

function form(file: File, fields: Record<string, string>): FormData {
  const body = new FormData();
  body.append('file', file);
  for (const [key, value] of Object.entries(fields)) body.append(key, value);
  return body;
}

// Kunden
export const loadDocuments = () =>
  call<{ documents: PortalDocument[]; upload: boolean; complete?: boolean }>('/api/portal/documents');
export const uploadDocument = (file: File, title = '') =>
  call<PortalDocument>('/api/portal/documents', { method: 'POST', body: form(file, { title }) });
export const deleteOwnDocument = (id: string) => call<{ ok: boolean }>(`/api/portal/documents/${id}`, { method: 'DELETE' });
export const documentUrl = (id: string, download = false) => `/api/portal/documents/${id}/file${download ? '?download=true' : ''}`;

// Team
export const loadOrganizationDocuments = (organizationId: string, companyId = '') =>
  call<{ documents: PortalDocument[]; company_id: string; may_edit: boolean; customer_upload: boolean }>(
    `/api/kundenportal-dokumente/organizations/${organizationId}${companyId ? `?company_id=${encodeURIComponent(companyId)}` : ''}`
  );
export const shareDocument = (organizationId: string, file: File, fields: { title: string; admins_only: boolean; company_id?: string }) =>
  call<PortalDocument>(`/api/kundenportal-dokumente/organizations/${organizationId}`, {
    method: 'POST',
    body: form(file, { title: fields.title, admins_only: String(fields.admins_only), company_id: fields.company_id ?? '' })
  });
export const deleteDocument = (id: string) => call<{ ok: boolean }>(`/api/kundenportal-dokumente/documents/${id}`, { method: 'DELETE' });
export const teamDocumentUrl = (id: string) => `/api/kundenportal-dokumente/documents/${id}/file`;
export const loadDocumentSettings = (companyId = '') =>
  call<DocumentSettings>(`/api/kundenportal-dokumente/settings${companyId ? `?company_id=${encodeURIComponent(companyId)}` : ''}`);
/** Nur, was sich ändert - der Rest bleibt. */
export const saveDocumentSettings = (changes: Partial<Omit<DocumentSettings, 'company_id'>>, company_id = '') =>
  call<DocumentSettings>('/api/kundenportal-dokumente/settings', {
    method: 'PUT',
    body: JSON.stringify({ ...changes, company_id })
  });

/** Größe in Worten: 812 B, 14 KB, 3,2 MB. */
export function formatSize(bytes: number, locale = 'de'): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${Math.round(bytes / 1024)} KB`;
  return `${(bytes / (1024 * 1024)).toLocaleString(locale, { maximumFractionDigits: 1 })} MB`;
}
