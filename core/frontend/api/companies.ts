import { csrfToken } from './csrf';
import { apiFetch, failureMessage, readJson } from './http';

/**
 * Mehrere Unternehmen (Core 1.3.5) - `/api/companies` (`platform/companies_api.py`).
 *
 * Die eigenen Unternehmen und die Wahl der Sitzung (Umschalter in der Kopfzeile), dazu die
 * Verwaltung unter Einstellungen → Unternehmen (nur Administratoren). Rein, ohne Runes.
 */

export const ALL = 'all';

export interface CompanyInfo {
  id: string;
  name: string;
  /** Kurzzeichen, 2–6 Zeichen A–Z0–9. */
  short: string;
  /** Ein Farb-Token (`series-1` … `series-8`) oder `#rrggbb`. */
  color: string;
  position: number;
  active: boolean;
  /** Nur in der Verwaltung: das Logo fürs Portal (Stufe 4) - `null` ohne. */
  logo?: string | null;
  /** Nur in der Verwaltung. */
  portal_host?: string;
  /** Nur in der Verwaltung: nimmt der Server Anfragen an diese Adresse an (`MODULSTACK_ALLOWED_HOSTS`)? */
  portal_host_allowed?: boolean;
  mail_from?: string;
  /** Nur in der Verwaltung: Zugänge ohne Passwort melden sich im Portal mit Code per Mail an (Kunden-Portal 0.5). */
  portal_code_login?: boolean;
  /** Nur in der Verwaltung: jeder Portal-Zugang braucht einen zweiten Faktor (Core 1.3.8). */
  portal_two_factor?: boolean;
  /** Nur in der Verwaltung: Kurzzeichen vor neue Nummern (Stufe 6) - `OM-O13418PR1T1`. */
  number_prefix?: boolean;
  groups?: string[];
  members?: string[];
}

export interface CompaniesOverview {
  companies: CompanyInfo[];
  /** `"all"` oder die Kennung des gewählten Unternehmens. */
  active: string;
  /** Das Haupt-Unternehmen: Vorgabe beim Anlegen unter „Alle“. */
  home: string | null;
}

export type CompanyDraft = Pick<CompanyInfo, 'name' | 'short' | 'color' | 'active'> & {
  number_prefix: boolean;
  portal_host: string;
  mail_from: string;
  groups: string[];
  members: string[];
};

/** Die Farben, aus denen man wählt - Tokens der Oberfläche (`app.css`). */
export const COMPANY_COLORS = ['series-1', 'series-2', 'series-3', 'series-4', 'series-5', 'series-6', 'series-7', 'series-8'] as const;

/** Wie am Server (`companies.SHORT`). */
export const SHORT_PATTERN = /^[A-Z0-9]{2,6}$/;
/** Wie am Server (`companies.clean_host`) - grob, der Server prüft genau. */
export const HOST_PATTERN = /^(?!-)[a-z0-9-]{1,63}(?<!-)(\.(?!-)[a-z0-9-]{1,63}(?<!-))+\.?$/;

/** Die CSS-Farbe zu einer Angabe am Unternehmen: ein Token als `var(--…)`, sonst der Hex-Wert. */
export function companyColor(color: string | undefined): string {
  if (color && /^series-[1-8]$/.test(color)) return `var(--${color})`;
  if (color && /^#[0-9a-fA-F]{6}$/.test(color)) return color;
  return 'var(--series-1)';
}

/** Wie am Server (`companies.COLOR`): ein Token `series-1` … `series-8` oder `#rrggbb`. */
export const COLOR_PATTERN = /^(?:series-[1-8]|#[0-9a-fA-F]{6})$/;

/**
 * Die Farben fürs Portal eines Unternehmens (Core 1.3.5, Stufe 4) - als CSS-Variablen, nie als
 * freier Text: `--brand`/`--brand-dark` (daraus macht `app.css` `--primary`) und eine lesbare Schrift
 * darauf. `null` für alles, was kein Token und kein `#rrggbb` ist.
 */
export function portalColors(color: string | undefined | null): Record<'--brand' | '--brand-dark' | '--primary-foreground', string> | null {
  if (!color || !COLOR_PATTERN.test(color)) return null;
  if (color.startsWith('series-')) {
    const token = `var(--${color})`;
    return { '--brand': token, '--brand-dark': token, '--primary-foreground': 'oklch(1 0 0)' };
  }
  const light = luminance(color) > 0.4;
  // Weiße Schrift auf einer mittleren Farbe braucht oft etwas mehr Dunkel (WCAG AA) - wie die Marke
  // des Produkts (`core/tools/brand.mjs`, `readableBrand`); der dunkle Modus behält die Farbe.
  const fill = light ? color.toLowerCase() : readableOnWhite(color.toLowerCase());
  return { '--brand': fill, '--brand-dark': color.toLowerCase(), '--primary-foreground': light ? 'oklch(0.21 0.034 264.665)' : 'oklch(1 0 0)' };
}

/** Relative Helligkeit nach WCAG 2.x von `#rrggbb`. */
function luminance(hex: string): number {
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255).map((c) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

/** Abdunkeln, bis Weiß darauf 4.75 : 1 erreicht (Barrierefreiheit, Core 1.3.8). */
export function readableOnWhite(hex: string, target = 4.75): string {
  const ratio = (h: string) => 1.05 / (luminance(h) + 0.05);
  if (ratio(hex) >= target) return hex;
  const channels = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16));
  for (let factor = 0.98; factor > 0.3; factor -= 0.02) {
    const out = '#' + channels.map((c) => Math.round(c * factor).toString(16).padStart(2, '0')).join('');
    if (ratio(out) >= target) return out;
  }
  return hex;
}

/** Ein Kurzzeichen aus einem Namen - wie am Server (`companies.short_of`). */
export function shortOf(name: string): string {
  const letters = name.replace(/ä/g, 'ae').replace(/ö/g, 'oe').replace(/ü/g, 'ue').replace(/[^A-Za-z0-9]/g, '');
  const capitals = [...letters].filter((c) => /[A-Z0-9]/.test(c)).join('');
  const short = capitals.length >= 2 && capitals.length <= 6 ? capitals : letters.slice(0, 3).toUpperCase();
  return SHORT_PATTERN.test(short) ? short : '';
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

export async function loadCompanies(): Promise<CompaniesOverview> {
  return parsed<CompaniesOverview>(await apiFetch('/api/companies'));
}

export async function chooseCompany(company: string): Promise<CompaniesOverview> {
  return parsed<CompaniesOverview>(await apiFetch('/api/companies/active', json('PUT', { company })));
}

export interface CompaniesAdmin {
  companies: CompanyInfo[];
  /** Die Konten des Teams (ohne Kunden) - zum Zuordnen. */
  accounts: { id: string; username: string; is_staff: boolean }[];
  groups: string[];
}

export async function loadAllCompanies(): Promise<CompaniesAdmin> {
  return parsed<CompaniesAdmin>(await apiFetch('/api/companies/admin'));
}

export async function createCompany(draft: CompanyDraft): Promise<CompanyInfo> {
  return parsed<CompanyInfo>(await apiFetch('/api/companies/admin', json('POST', draft)));
}

export async function updateCompany(id: string, patch: Partial<CompanyDraft> & { portal_code_login?: boolean; portal_two_factor?: boolean }): Promise<CompanyInfo> {
  return parsed<CompanyInfo>(await apiFetch(`/api/companies/admin/${encodeURIComponent(id)}`, json('PATCH', patch)));
}

/** Das Logo fürs Portal - PNG, JPEG oder WebP bis 2 MB; der Server prüft den Inhalt (kein SVG). */
export async function uploadCompanyLogo(id: string, file: File): Promise<CompanyInfo> {
  const form = new FormData();
  form.append('file', file);
  return parsed<CompanyInfo>(
    await apiFetch(`/api/companies/admin/${encodeURIComponent(id)}/logo`, { method: 'POST', headers: { 'X-CSRFToken': csrfToken() }, body: form })
  );
}

export async function deleteCompanyLogo(id: string): Promise<CompanyInfo> {
  return parsed<CompanyInfo>(await apiFetch(`/api/companies/admin/${encodeURIComponent(id)}/logo`, json('DELETE')));
}

export async function deleteCompany(id: string): Promise<void> {
  await parsed(await apiFetch(`/api/companies/admin/${encodeURIComponent(id)}`, json('DELETE')));
}
