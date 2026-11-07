import { csrfToken } from '#core/api/csrf.ts';
import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';
import { recentErrors } from './errorLog';

/** „Fehler melden“ - offen ja/nein, und was die App anhängt (`platform/bugreport_api.py`). */
export const bugReport = $state({ open: false });

export function openBugReport(): void {
  bugReport.open = true;
}

export interface BugContext {
  page: string;
  versions: Record<string, string>;
  browser: string;
  language: string;
  screen: string;
  errors: { time: string; message: string }[];
  time: string;
}

/** Was mitgeht - sichtbar im Dialog, bevor man absendet. */
export function collectContext(versions: Record<string, string>): BugContext {
  return {
    page: location.pathname + location.search,
    versions,
    browser: navigator.userAgent,
    language: navigator.language,
    screen: `${window.innerWidth}×${window.innerHeight}`,
    errors: recentErrors(),
    time: new Date().toISOString()
  };
}

export async function sendBugReport(what: string, expected: string, context: BugContext, screenshot: File | null) {
  const form = new FormData();
  form.append('what', what);
  form.append('expected', expected);
  form.append('context', JSON.stringify(context));
  if (screenshot) form.append('screenshot', screenshot);
  const response = await apiFetch('/api/bugreports', { method: 'POST', headers: { 'X-CSRFToken': csrfToken() }, body: form });
  const body = await readJson<{ id: string; delivered: string }>(response);
  if (!response.ok || !body) throw new Error(failureMessage(response, body));
  return body;
}

export interface BugReportInfo {
  id: string;
  user: string;
  created_at: string;
  what: string;
  expected: string;
  page: string;
  context: Partial<BugContext>;
  screenshot: string | null;
  state: 'open' | 'done';
  delivered: string;
}

async function parsed<T>(response: Response): Promise<T> {
  const body = await readJson<T>(response);
  if (!response.ok || !body) throw new Error(failureMessage(response, body));
  return body;
}

const json = (method: string, body: unknown): RequestInit => ({
  method,
  headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
  body: JSON.stringify(body)
});

export const loadBugReports = async () =>
  parsed<{ reports: BugReportInfo[]; settings: { email: string }; mail_ready: boolean }>(await apiFetch('/api/bugreports'));
export const setBugReportState = async (id: string, state: 'open' | 'done') =>
  parsed<BugReportInfo>(await apiFetch(`/api/bugreports/${encodeURIComponent(id)}`, json('PUT', { state })));
export const saveBugReportSettings = async (email: string) =>
  parsed<{ settings: { email: string }; mail_ready: boolean }>(await apiFetch('/api/bugreports/settings', json('PUT', { email })));
