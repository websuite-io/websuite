import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';
import { csrfToken } from '#core/api/csrf.ts';

/** Links und Support der Instanz - Gegenstück: `modules/desktop/backend/api.py`. */
export interface FooterLink {
  label: string;
  url: string;
}

export interface Support {
  label: string;
  contact: string;
  email: string;
  phone: string;
  hours: string;
  url: string;
}

export interface Footer {
  links: FooterLink[];
  support: Support;
  can_edit: boolean;
}

const URL = '/api/desktop/footer';

export async function loadFooter(): Promise<Footer> {
  const response = await apiFetch(URL);
  const parsed = await readJson<Footer>(response);
  if (!response.ok || !parsed) throw new Error(failureMessage(response, parsed));
  return parsed;
}

export async function saveFooter(footer: Pick<Footer, 'links' | 'support'>): Promise<Footer> {
  const response = await apiFetch(URL, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
    body: JSON.stringify(footer)
  });
  const parsed = await readJson<Footer>(response);
  if (!response.ok || !parsed) throw new Error(failureMessage(response, parsed));
  return parsed;
}

/** Steht etwas drin, das man zeigen kann? */
export function hasContent(footer: Footer): boolean {
  const s = footer.support;
  return footer.links.length > 0 || Boolean(s.label || s.contact || s.email || s.phone || s.hours || s.url);
}

/** Ein Link der eigenen App (`/docs`) bleibt im Tab, ein fremder geht in einen neuen. */
export function isExternal(url: string): boolean {
  return !(url.startsWith('/') && !url.startsWith('//'));
}
