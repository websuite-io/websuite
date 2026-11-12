/**
 * Module verwalten - Gegenstück: `core/backend/platform/modules_api.py`.
 */

import { csrfToken } from './csrf';
import { apiFetch, failureMessage, readJson } from './http';
import type { ExtensionInfo } from './info';

/** Eine Erweiterung, wie `/api/modules` sie meldet - mit Schalter. */
export interface ManagedExtension extends ExtensionInfo {
  /** `<modul>.<name>` - so heisst sie in der Registry und in `modules.json`. */
  id: string;
  summary?: string;
  /** Englisch aus `extension.json` - `inLanguage(ext, 'summary')` wählt. */
  summary_en?: string;
  /** Weitere Module, die sie braucht (`depends_on` in `extension.json`). */
  depends_on?: string[];
  /** Davon die, die fehlen oder aus sind - dann ruht sie, und der Schalter sagt es. */
  missing?: string[];
  /** `beta` aus `extension.json`, sonst `release`. */
  stage?: 'beta' | 'release';
  /** Nur auf einer Demo-Instanz (`demo_only` in `extension.json`) - sonst fehlt sie in der Liste. */
  demo_only?: boolean;
  /** Vorab-Funktion (`"preview": true`): nur mit Business-Edition, von Haus aus aus. */
  preview?: boolean;
  /** Sie selbst und ihr Modul sind eingeschaltet. */
  enabled: boolean;
}

/** Eine Aufgabe nach Zeitplan (`platform/schedules.py`) mit ihrem letzten Lauf. */
export interface ModuleSchedule {
  name: string;
  /** Schlüssel für `t()`. */
  label: string;
  /** 0 = nur von Hand. */
  every_minutes: number;
  /** Fehlt, solange sie nie gelaufen ist. */
  state?: 'running' | 'done' | 'failed';
  started_at?: string;
  finished_at?: string;
  result?: string;
  error?: string;
  by?: string;
}

export interface ManagedModule {
  name: string;
  label: string;
  label_en?: string;
  version: string;
  requires_core: string;
  /** `system`: Teil der Hülle (etwa das Dashboard), keine App. */
  kind: 'app' | 'system';
  depends_on: string[];
  /** Installierte Module, die dieses brauchen. */
  required_by: string[];
  permissions: string[];
  enabled: boolean;
  /** `false`: Pflicht im Produkt (`required`) - abschaltbar, nicht deinstallierbar. */
  removable: boolean;
  /**
   * Freigegeben für diese Gruppen (`registry/access.py`); leer = Vorgabe des Moduls (`access`),
   * `*` = alle, `@admin` = nur Administratoren.
   */
  groups: string[];
  /** Vorgabe aus `module.json`: `all` oder `admin` (nur Administratoren, etwa der Server). */
  access?: 'all' | 'admin';
  /** Darf das angemeldete Konto das Modul sehen? Administratoren immer. */
  allowed: boolean;
  extensions: ManagedExtension[];
  /** Nur für Administratoren gefüllt. */
  schedules: ModuleSchedule[];
}

/** Die Erweiterungen des Core (`core/extensions/`, `core.<name>`) - schaltbar, nicht deinstallierbar. */
export interface ManagedCore {
  name: 'core';
  extensions: ManagedExtension[];
}

/** Die Erweiterungen des Produkts (`products/<p>/extensions/`) - Pflicht, immer an, ohne Schalter. */
export interface ManagedProduct {
  name: string;
  extensions: { id: string; name: string; label: string; version: string; enabled: true; required: true }[];
}

export interface ModuleOverview {
  modules: ManagedModule[];
  core?: ManagedCore;
  product?: ManagedProduct;
  /** Darf dieses Konto schalten, installieren, deinstallieren? */
  can_manage: boolean;
}

async function overview(response: Response): Promise<ModuleOverview> {
  const parsed = await readJson<ModuleOverview>(response);
  if (!response.ok || !parsed) throw new Error(failureMessage(response, parsed));
  return parsed;
}

export async function loadModules(): Promise<ModuleOverview> {
  return overview(await apiFetch('/api/modules'));
}

/** Nur die Kennungen, die an sind - für Portal-Konten, die `/api/modules` nicht sehen dürfen. */
export async function loadEnabledIds(): Promise<string[]> {
  const response = await apiFetch('/api/modules/enabled');
  const parsed = await readJson<{ enabled: string[] }>(response);
  if (!response.ok || !parsed) throw new Error(failureMessage(response, parsed));
  return parsed.enabled;
}

export async function setModuleEnabled(name: string, enabled: boolean): Promise<ModuleOverview> {
  const response = await apiFetch(`/api/modules/${encodeURIComponent(name)}/${enabled ? 'enable' : 'disable'}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
    body: '{}'
  });
  return overview(response);
}

export async function setExtensionEnabled(
  module: string,
  extension: string,
  enabled: boolean
): Promise<ModuleOverview> {
  const response = await apiFetch(
    `/api/modules/${encodeURIComponent(module)}/extensions/${encodeURIComponent(extension)}/${enabled ? 'enable' : 'disable'}`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
      body: '{}'
    }
  );
  return overview(response);
}

/**
 * Was eingeschaltet ist: die Module beim Namen, die Erweiterungen als `<modul>.<name>`, dazu die
 * eingeschalteten Erweiterungen des Core (`core.<name>`) und die des Produkts (`<produkt>.<name>`).
 */
export function enabledIds(list: ManagedModule[], core?: ManagedCore, product?: ManagedProduct): string[] {
  // Nicht freigegeben zählt wie abgeschaltet: die App verschwindet aus Menü und
  // Übersicht, die Tür am Server (403) ist die eigentliche Sperre.
  const own = [...(core?.extensions ?? []), ...(product?.extensions ?? [])].filter((e) => e.enabled).map((e) => e.id);
  return own.concat(
    list.flatMap((m) =>
      m.enabled && m.allowed !== false ? [m.name, ...m.extensions.filter((e) => e.enabled).map((e) => e.id)] : []
    )
  );
}

/** Für welche Gruppen ein Modul freigegeben ist; leer = für alle. */
export async function setModuleGroups(name: string, groups: string[]): Promise<ModuleOverview> {
  const response = await apiFetch(`/api/modules/${encodeURIComponent(name)}/groups`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
    body: JSON.stringify({ groups })
  });
  return overview(response);
}

/** „Jetzt ausführen“ - die Aufgabe startet in einem eigenen Prozess auf dem Server. */
export async function runSchedule(module: string, schedule: string): Promise<ModuleOverview> {
  const response = await apiFetch(
    `/api/modules/${encodeURIComponent(module)}/schedules/${encodeURIComponent(schedule)}/run`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
      body: '{}'
    }
  );
  return overview(response);
}

// --- Installieren und Deinstallieren -----------------------------------------

export type StepState = 'pending' | 'running' | 'done' | 'failed' | 'skipped';

export interface JobStep {
  key: string;
  label: string;
  state: StepState;
  detail: string;
}

export interface ModuleJob {
  id: string;
  kind: 'install' | 'update' | 'uninstall';
  /** Bei `update`: die neue und die vorige Version. */
  module: string;
  /** `restarting`: alles erledigt, der Server startet neu. */
  status: 'queued' | 'running' | 'restarting' | 'done' | 'failed';
  steps: JobStep[];
  error: string;
  options: { drop_tables?: boolean; version?: string; previous?: string };
}

async function job(response: Response): Promise<ModuleJob> {
  const parsed = await readJson<ModuleJob>(response);
  if (!response.ok || !parsed) throw new Error(failureMessage(response, parsed));
  return parsed;
}

/** Bei `FormData` kein `Content-Type` - den setzt der Browser samt Boundary. */
export async function installModule(file: File): Promise<ModuleJob> {
  const form = new FormData();
  form.append('file', file, file.name);
  return job(
    await apiFetch('/api/modules/install', {
      method: 'POST',
      headers: { 'X-CSRFToken': csrfToken() },
      body: form
    })
  );
}

export async function uninstallModule(
  name: string,
  options: { dropTables: boolean; confirm?: string }
): Promise<ModuleJob> {
  return job(
    await apiFetch(`/api/modules/${encodeURIComponent(name)}/uninstall`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
      body: JSON.stringify({ drop_tables: options.dropTables, confirm: options.confirm ?? '' })
    })
  );
}

/** Eine Erweiterung deinstallieren - wie ein Modul, mit `<modul>.<name>` als Bestätigung. */
export async function uninstallExtension(
  module: string,
  extension: string,
  options: { dropTables: boolean; confirm?: string }
): Promise<ModuleJob> {
  return job(
    await apiFetch(
      `/api/modules/${encodeURIComponent(module)}/extensions/${encodeURIComponent(extension)}/uninstall`,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
        body: JSON.stringify({ drop_tables: options.dropTables, confirm: options.confirm ?? '' })
      }
    )
  );
}

export async function loadJob(id: string): Promise<ModuleJob> {
  return job(await apiFetch(`/api/modules/jobs/${encodeURIComponent(id)}`));
}

export async function latestJob(): Promise<ModuleJob | null> {
  const response = await apiFetch('/api/modules/jobs/latest');
  const parsed = await readJson<{ job: ModuleJob | null }>(response);
  if (!response.ok || !parsed) throw new Error(failureMessage(response, parsed));
  return parsed.job;
}

/** Wer ein Modul sieht - aus Freigabe und Vorgabe des Moduls. */
export type AccessMode = 'all' | 'admin' | 'groups';

export const EVERYONE = '*';
export const ADMINS = '@admin';

export function accessMode(module: Pick<ManagedModule, 'groups' | 'access'>): AccessMode {
  if (module.groups.includes(EVERYONE)) return 'all';
  if (module.groups.includes(ADMINS)) return 'admin';
  if (module.groups.length) return 'groups';
  return module.access === 'admin' ? 'admin' : 'all';
}

/** Was gespeichert wird: die Vorgabe des Moduls leer, sonst Merker oder Gruppen. */
export function accessGroups(mode: AccessMode, groups: string[], fallback: 'all' | 'admin' = 'all'): string[] {
  if (mode === 'all') return fallback === 'all' ? [] : [EVERYONE];
  if (mode === 'admin') return fallback === 'admin' ? [] : [ADMINS];
  return groups;
}

/** Der Datenkatalog eines Moduls oder einer Erweiterung (`platform/data_catalog.py`). */
export interface ModuleData {
  events: { name: string; label: string; fields: string[]; example: Record<string, unknown>; count: number; last_at: string | null }[];
  tables: { name: string; columns: string[]; read_only: boolean; shared: boolean }[];
  connections: { kind: string; label: string; fields: { name: string; label: string; type: string }[] }[];
  schedules: { name: string; label: string; every_minutes: number }[];
  apis: string[];
}

export async function loadModuleData(id: string): Promise<ModuleData> {
  const response = await apiFetch(`/api/modules/${encodeURIComponent(id)}/data`);
  const parsed = await readJson<ModuleData>(response);
  if (!response.ok || !parsed) throw new Error(failureMessage(response, parsed));
  return parsed;
}
