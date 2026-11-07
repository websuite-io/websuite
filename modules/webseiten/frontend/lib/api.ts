/**
 * Lesen und Schreiben der Webseiten. Seiten über `/api/db`; „Jetzt prüfen“ und das Plugin
 * über `/api/webseiten` (`backend/api.py`).
 */

import { db } from '#core/api/db.ts';
import { csrfToken } from '#core/api/csrf.ts';
import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';
import { applySteps, toSteps, type TableConfig, type TableState } from '#core/design/data-table/dataTable.ts';
import type { Analytics, MetricRow, Site, SiteCheck, UmamiWebsite } from '../types';

function unwrap<T>(result: { data: T; error: { message: string } | null }): T {
  if (result.error) throw new Error(result.error.message);
  return result.data;
}

export async function loadSitePage(state: TableState, config: TableConfig): Promise<{ rows: Site[]; total: number }> {
  const result = await applySteps(db.from('webseiten_sites').select('*', { count: 'exact' }), toSteps(state, config));
  if (result.error) throw new Error(result.error.message);
  return { rows: result.data as Site[], total: result.count ?? result.data.length };
}

export async function loadAllSites(): Promise<Site[]> {
  return unwrap(await db.from('webseiten_sites').select('*').order('name')) as Site[];
}

export async function loadSite(id: string): Promise<Site | null> {
  const result = await db.from('webseiten_sites').select('*').eq('id', id).maybeSingle();
  if (result.error) throw new Error(result.error.message);
  return (result.data as Site | null) ?? null;
}

/** Die Prüfungen der letzten Tage, neueste zuerst. */
export async function loadChecks(siteId: string, limit = 96): Promise<SiteCheck[]> {
  return unwrap(
    await db.from('webseiten_checks').select('*').eq('website_id', siteId).order('created_at', { ascending: false }).limit(limit)
  ) as SiteCheck[];
}

export async function createSite(row: Partial<Site>): Promise<Site> {
  return (unwrap(await db.from('webseiten_sites').insert(row).select()) as Site[])[0];
}

export async function updateSite(id: string, patch: Partial<Site>): Promise<Site> {
  return (unwrap(await db.from('webseiten_sites').update(patch).eq('id', id).select()) as Site[])[0];
}

export async function deleteSite(id: string): Promise<void> {
  unwrap(await db.from('webseiten_sites').delete().eq('id', id));
}

/** Erreichbarkeit, Zertifikat und Plugin jetzt prüfen - dauert ein paar Sekunden. */
export async function checkNow(id: string): Promise<{ status: Site['status']; wordpress_error: string }> {
  const response = await apiFetch(`/api/webseiten/${id}/check`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
    body: '{}'
  });
  const parsed = await readJson<{ status: Site['status']; wordpress_error: string }>(response);
  if (!response.ok || !parsed) throw new Error(failureMessage(response, parsed));
  return parsed;
}

async function getJson<T>(path: string): Promise<T> {
  const response = await apiFetch(path);
  const parsed = await readJson<T>(response);
  if (!response.ok || !parsed) throw new Error(failureMessage(response, parsed));
  return parsed;
}

/** Die Websites in Umami - mit Vorschlag nach der Domain der Seite. */
export const loadUmamiWebsites = (connectionId: string, url: string) =>
  getJson<{ websites: UmamiWebsite[]; suggested: string }>(
    `/api/webseiten/umami/${encodeURIComponent(connectionId)}/websites?url=${encodeURIComponent(url)}`
  );

export const loadAnalytics = (siteId: string, days: number) =>
  getJson<Analytics>(`/api/webseiten/${siteId}/analytics?days=${days}`);

export const loadMetric = (siteId: string, group: string, days: number) =>
  getJson<{ group: string; rows: MetricRow[] }>(`/api/webseiten/${siteId}/analytics/${group}?days=${days}`);

export const PLUGIN_URL = '/api/webseiten/plugin.zip';

/** Ohne Anmeldung: Ist das WordPress, und antwortet das Plugin schon? `admin` ist die Adresse von wp-admin. */
export interface PluginProbe {
  wordpress: boolean;
  plugin: boolean;
  admin: string;
}

export const probePlugin = (url: string) => getJson<PluginProbe>(`/api/webseiten/probe?url=${encodeURIComponent(url)}`);
