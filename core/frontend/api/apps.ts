import { csrfToken } from './csrf';
import { apiFetch, failureMessage, readJson } from './http';

/**
 * Die Apps des Systems (`platform/apps_api.py`): eigene Programme neben modulstack.app -
 * eingetragen (`link`) oder aus einem Modul (`libreworkspace`). Verbindungen sind keine Apps.
 */
export interface SystemApp {
  /** `link.<id>` oder `<quelle>.<id>` - auch die Kennung für Einstellungen → Module und Apps. */
  id: string;
  label: string;
  url: string;
  origin: string;
  description: string;
  /** Ein Name aus `ICON_NAMES` oder leer. */
  icon: string;
  image: string;
  /** Fenster-Symbol zeigen: darf in einem Fenster (Rahmen) laufen. Ein Klick öffnet immer die Seite. */
  in_window: boolean;
  /** Wie es der App geht - nur, wo eine Quelle es weiss (Libre Workspace); sonst leer. */
  state: '' | 'running' | 'degraded' | 'stopped' | 'failed';
  /** Nur bei Links: für alle (`true`) oder nur für das eigene Konto. */
  shared?: boolean;
  /** Nur bei Links: darf dieses Konto ihn ändern und löschen. */
  can_edit?: boolean;
  /** Nur bei Links: erlaubt die Seite einen Rahmen? `null`: nicht prüfbar. */
  frameable?: boolean | null;
  frame_detail?: string;
}

export interface LinkInput {
  /** Leer: der Titel der Seite. */
  label?: string;
  url: string;
  icon?: string;
  description?: string;
  in_window?: boolean;
  /** Für alle - nur Administratoren. */
  shared?: boolean;
}

/** Was die Prüfung einer Adresse sagt (`POST /api/apps/links/check`). */
export interface LinkCheck {
  reachable: boolean;
  frameable: boolean | null;
  detail: string;
  title: string;
}

async function parsed(response: Response): Promise<SystemApp[]> {
  const body = await readJson<{ apps: SystemApp[] }>(response);
  if (!response.ok || !body) throw new Error(failureMessage(response, body));
  return body.apps;
}

const json = () => ({ 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() });

export const loadApps = async () => parsed(await apiFetch('/api/apps'));

/** Anlegen - mit `created`, der Kennung des neuen Links (`link.<id>`), etwa für eine Kachel. */
export async function createLink(input: LinkInput): Promise<{ apps: SystemApp[]; created: string }> {
  const response = await apiFetch('/api/apps/links', { method: 'POST', headers: json(), body: JSON.stringify(input) });
  const body = await readJson<{ apps: SystemApp[]; created: string }>(response);
  if (!response.ok || !body) throw new Error(failureMessage(response, body));
  return body;
}

export async function checkLink(url: string): Promise<LinkCheck> {
  const response = await apiFetch('/api/apps/links/check', { method: 'POST', headers: json(), body: JSON.stringify({ url }) });
  const body = await readJson<LinkCheck>(response);
  if (!response.ok || !body) throw new Error(failureMessage(response, body));
  return body;
}

export const updateLink = async (linkId: string, input: Partial<LinkInput>) =>
  parsed(await apiFetch(`/api/apps/links/${linkId}`, { method: 'PUT', headers: json(), body: JSON.stringify(input) }));

export const deleteLink = async (linkId: string) =>
  parsed(await apiFetch(`/api/apps/links/${linkId}`, { method: 'DELETE', headers: { 'X-CSRFToken': csrfToken() } }));

/**
 * Eine App-Vorlage eines Moduls (`/api/apps/templates/<id>`, nur Administratoren): kann dieser
 * Server sie installieren (`installer`, heute über Libre Workspace), und wie weit ist sie.
 */
export interface AppTemplateState {
  id: string;
  installer: boolean;
  state: 'missing' | 'installing' | 'installed' | 'failed';
  error?: string;
}

/** Scheitert das Installieren, sagt `code`, was die Oberfläche anbieten kann (`hardware`: trotzdem). */
export class AppInstallFailed extends Error {
  constructor(message: string, readonly code: string) {
    super(message);
  }
}

export async function loadAppTemplate(id: string): Promise<AppTemplateState> {
  const response = await apiFetch(`/api/apps/templates/${encodeURIComponent(id)}`);
  const body = await readJson<AppTemplateState>(response);
  if (!response.ok || !body) throw new Error(failureMessage(response, body));
  return body;
}

export async function installAppTemplate(id: string, force = false): Promise<AppTemplateState> {
  const response = await apiFetch(`/api/apps/templates/${encodeURIComponent(id)}/install`, {
    method: 'POST',
    headers: json(),
    body: JSON.stringify({ force })
  });
  const body = await readJson<AppTemplateState & { code?: string }>(response);
  if (!response.ok || !body) throw new AppInstallFailed(failureMessage(response, body), body?.code ?? '');
  return body;
}
