import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';
import { csrfToken } from '#core/api/csrf.ts';
import type { ModuleJob } from '#core/api/modules.ts';
import type { StoreItem } from '#core/shell/store.ts';

/** Gegenstück: `modules/store/backend/api.py`. */
export interface CatalogResponse {
  items: (StoreItem & { enabled?: boolean | null; inCatalog: boolean; builtin?: boolean; community?: boolean; source?: string | null })[];
  core: string;
  /** Ist ein Katalog eingestellt (`MODULSTACK_STORE_CATALOG`)? */
  configured: boolean;
  /** Warum der Katalog fehlt oder kaputt ist - leer, wenn alles gut ist. */
  error: string;
  /** Je Quelle, die sich nicht laden ließ, ein Satz (Store 0.2). */
  problems?: string[];
  /** Gültig signiert (`core/keys/allowed_signers`)? Nur dann spielt der Server nachts von selbst ein. */
  signed: boolean;
  /** Gibt es den Katalog des Betreibers (`MODULSTACK_STORE_CATALOG`)? */
  operator?: boolean;
  can_manage: boolean;
}

export async function loadCatalog(refresh = false): Promise<CatalogResponse> {
  const response = await apiFetch(`/api/store/catalog${refresh ? '?refresh=true' : ''}`);
  const parsed = await readJson<CatalogResponse>(response);
  if (!response.ok || !parsed) throw new Error(failureMessage(response, parsed));
  return parsed;
}

/** Installieren oder aktualisieren - die Adresse und Prüfsumme kennt der Server aus der Quelle. */
export async function installFromCatalog(key: string, source?: string | null): Promise<ModuleJob> {
  return send<ModuleJob>('POST', '/api/store/install', source ? { key, source } : { key });
}

/** Ein deinstalliertes Modul der WebSuite wieder einrichten - der Code liegt im Baum (Core 1.3.9). */
export async function setupBuiltin(name: string): Promise<ModuleJob> {
  return send<ModuleJob>('POST', `/api/store/builtin/${encodeURIComponent(name)}/setup`, {});
}

/** Eine Community-Quelle (Store 0.2) - Gegenstück: `modules/store/backend/sources.py` `Source.public`. */
export interface StoreSourceEntry {
  id: string;
  kind: 'catalog' | 'git';
  url: string;
  label: string;
  forge: '' | 'forgejo' | 'github' | 'gitlab';
  requireSignature: boolean;
  signer: string;
  auto: boolean;
  added: string;
  /** Aus der Umgebung des Servers (`MODULSTACK_STORE_CATALOG`) - hier nicht änderbar. */
  operator: boolean;
}

export interface NewSource {
  kind: 'catalog' | 'git';
  url: string;
  label?: string;
  forge?: string;
  require_signature?: boolean;
  signer?: string;
  auto?: boolean;
}

async function send<T>(method: string, path: string, body?: unknown): Promise<T> {
  const response = await apiFetch(path, {
    method,
    headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
    body: body === undefined ? undefined : JSON.stringify(body)
  });
  const parsed = await readJson<T>(response);
  if (!response.ok || !parsed) throw new Error(failureMessage(response, parsed));
  return parsed;
}

export async function loadSources(): Promise<StoreSourceEntry[]> {
  const response = await apiFetch('/api/store/sources');
  const parsed = await readJson<{ sources: StoreSourceEntry[] }>(response);
  if (!response.ok || !parsed) throw new Error(failureMessage(response, parsed));
  return parsed.sources;
}

/** Eine Quelle hinterlegen - der Server lädt sie einmal und speichert sie nur, wenn das geht. */
export function addSource(source: NewSource): Promise<StoreSourceEntry> {
  return send<StoreSourceEntry>('POST', '/api/store/sources', source);
}

export function changeSource(id: string, change: Partial<Omit<NewSource, 'kind' | 'url'>>): Promise<StoreSourceEntry> {
  return send<StoreSourceEntry>('PUT', `/api/store/sources/${encodeURIComponent(id)}`, change);
}

export function removeSource(id: string): Promise<{ ok: boolean }> {
  return send<{ ok: boolean }>('DELETE', `/api/store/sources/${encodeURIComponent(id)}`);
}

/** Kanal eines Moduls ändern - `null` folgt wieder dem Server (Einzel-Updates, Core 1.3.2). */
export async function setModuleChannel(key: string, channel: string | null): Promise<{ channel: string; ownChannel: boolean }> {
  const response = await apiFetch(`/api/store/channel/${encodeURIComponent(key)}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
    body: JSON.stringify({ channel })
  });
  const parsed = await readJson<{ channel: string; ownChannel: boolean }>(response);
  if (!response.ok || !parsed) throw new Error(failureMessage(response, parsed));
  return parsed;
}

/** Ein Update eines installierten Moduls (`backend/updates.py`). */
export interface ModuleUpdate {
  key: string;
  label: string;
  installed: string;
  version: string;
  stage: 'release' | 'beta' | 'alpha';
  channel: string;
  testedCore: string;
  untested: boolean;
  changes: string;
  /** „Neu in dieser Version“ aus der Roadmap des Moduls (`catalog.news`). */
  news: { kind: 'new' | 'changed' | 'fixed' | 'security'; text: string }[];
}

export interface UpdatesState {
  updates: ModuleUpdate[];
  queue: string[];
  busy: boolean;
  last: { key: string; at: string; result: string } | null;
  error: string;
}

export async function loadUpdates(): Promise<UpdatesState> {
  const response = await apiFetch('/api/store/updates');
  const parsed = await readJson<UpdatesState>(response);
  if (!response.ok || !parsed) throw new Error(failureMessage(response, parsed));
  return parsed;
}

/** Einreihen und das erste gleich starten - `keys` oder alle. */
export async function startUpdates(keys: string[] | 'all'): Promise<UpdatesState> {
  const response = await apiFetch('/api/store/updates', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
    body: JSON.stringify(keys === 'all' ? { all: true } : { keys })
  });
  const parsed = await readJson<UpdatesState>(response);
  if (!response.ok || !parsed) throw new Error(failureMessage(response, parsed));
  return parsed;
}
