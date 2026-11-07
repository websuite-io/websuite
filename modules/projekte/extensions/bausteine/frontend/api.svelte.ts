/**
 * Lesen und Schreiben der Bausteine - Arten, Bausteine und Baustein am Meilenstein über `/api/db` (dieselben Rechte
 * wie überall), der Stand an Organisation und Projekt und die Dateien über `/api/projekte/bausteine`.
 *
 * `projectAssets` hält den Stand je Projekt für alle Beiträge der Seite (der Baustein an jedem
 * Meilenstein) - eine Abfrage je Projekt; `refreshProject` lädt ihn nach einer Änderung neu.
 * `addMilestoneWithAsset`: „+ Baustein“ im Projekt - ein Meilenstein mit dem Namen der Art und ihr als Baustein.
 */

import { db } from '#core/api/db.ts';
import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';
import { csrfToken } from '#core/api/csrf.ts';
import type { Answer, AssetState, Question, Section } from './logic';

export interface AssetType {
  id: string;
  name: string;
  description: string;
  questions: Question[];
  sections: Section[];
  valid_months: number | null;
  position: number;
  company_id: string;
  company_name?: string;
  updated_at: string;
}

export interface Asset {
  id: string;
  asset_type_id: string;
  asset_type_name: string;
  organization_id: string;
  organization_name: string;
  answers: Record<string, Answer>;
  status: 'draft' | 'done';
  done_at: string | null;
  valid_until: string | null;
  version: number;
  source_project_id: string | null;
  source_project_name: string | null;
  updated_at: string;
  company_id: string;
}

export interface AssetFile {
  id: string;
  asset_id: string;
  question_id: string;
  name: string;
  size: number;
  content_type: string;
  user_id: number | null;
  url: string;
}

export interface AssetSummary {
  id: string;
  status: 'draft' | 'done';
  state: AssetState;
  version: number;
  done_at: string | null;
  valid_until: string | null;
}

export interface ProjectLink {
  id: string;
  milestone_id: string;
  milestone_title: string;
  milestone_done: boolean;
  asset_type: { id: string; name: string };
  asset: AssetSummary | null;
  state: AssetState;
}

export interface ProjectOverview {
  organization_id: string | null;
  company_id: string | null;
  links: ProjectLink[];
}

export interface OrganizationType {
  asset_type: { id: string; name: string; company_id: string; valid_months: number | null };
  asset: AssetSummary | null;
  state: AssetState;
  projects: { project_id: string; project_name: string; project_display_id: string; milestone_title: string; milestone_done: boolean }[];
}

function unwrap<T>(result: { data: T; error: { message: string } | null }): T {
  if (result.error) throw new Error(result.error.message);
  return result.data;
}

async function api<T>(path: string): Promise<T> {
  const response = await apiFetch(path, { headers: { 'X-CSRFToken': csrfToken() } });
  const data = await readJson<T>(response);
  if (!response.ok) throw new Error(failureMessage(response, data));
  return data as T;
}

// --- Bausteinarten -------------------------------------------------------------------------------

export async function loadTypes(): Promise<AssetType[]> {
  const rows = unwrap(await db.from('projekte_asset_types').select('*').order('position')) as AssetType[];
  return rows.sort((a, b) => a.position - b.position || a.name.localeCompare(b.name));
}

export async function loadType(id: string): Promise<AssetType | null> {
  return ((unwrap(await db.from('projekte_asset_types').select('*').eq('id', id)) as AssetType[])[0] ?? null);
}

export async function saveType(id: string | null, row: Partial<AssetType>): Promise<AssetType> {
  const query = id ? db.from('projekte_asset_types').update(row).eq('id', id) : db.from('projekte_asset_types').insert(row);
  return (unwrap(await query.select()) as AssetType[])[0];
}

export async function deleteType(id: string): Promise<void> {
  unwrap(await db.from('projekte_asset_types').delete().eq('id', id));
}

// --- Bausteine -----------------------------------------------------------------------------------

export async function loadAssets(): Promise<Asset[]> {
  return unwrap(await db.from('projekte_assets').select('*').order('updated_at', { ascending: false }).limit(1000)) as Asset[];
}

export async function loadAsset(id: string): Promise<Asset | null> {
  return ((unwrap(await db.from('projekte_assets').select('*').eq('id', id)) as Asset[])[0] ?? null);
}

/** Der Baustein dieser Art an diesem Kunden - oder keiner. */
export async function findAsset(typeId: string, organizationId: string): Promise<Asset | null> {
  const rows = unwrap(await db.from('projekte_assets').select('*').eq('asset_type_id', typeId).eq('organization_id', organizationId)) as Asset[];
  return rows[0] ?? null;
}

export async function createAsset(row: Partial<Asset>): Promise<Asset> {
  return (unwrap(await db.from('projekte_assets').insert(row).select()) as Asset[])[0];
}

export async function updateAsset(id: string, patch: Partial<Asset>): Promise<Asset> {
  return (unwrap(await db.from('projekte_assets').update(patch).eq('id', id).select()) as Asset[])[0];
}

export async function deleteAsset(id: string): Promise<void> {
  unwrap(await db.from('projekte_assets').delete().eq('id', id));
}

export async function loadFiles(assetId: string): Promise<AssetFile[]> {
  return api<AssetFile[]>(`/api/projekte/bausteine/assets/${assetId}/files`);
}

export async function uploadFiles(assetId: string, questionId: string, files: File[]): Promise<AssetFile[]> {
  const form = new FormData();
  form.append('question_id', questionId);
  for (const file of files) form.append('uploads', file);
  const response = await apiFetch(`/api/projekte/bausteine/assets/${assetId}/files`, {
    method: 'POST',
    headers: { 'X-CSRFToken': csrfToken() },
    body: form
  });
  const data = await readJson<AssetFile[]>(response);
  if (!response.ok) throw new Error(failureMessage(response, data));
  return data as AssetFile[];
}

export async function deleteFile(file: AssetFile): Promise<void> {
  const response = await apiFetch(file.url, { method: 'DELETE', headers: { 'X-CSRFToken': csrfToken() } });
  if (!response.ok) throw new Error(failureMessage(response, await readJson(response)));
}

// --- Stand an Organisation und Projekt ---------------------------------------------------------

export async function loadOrganization(organizationId: string): Promise<OrganizationType[]> {
  return (await api<{ types: OrganizationType[] }>(`/api/projekte/bausteine/organizations/${organizationId}`)).types;
}

/**
 * Ein neuer Meilenstein mit dem Namen der Art, die Art als sein Baustein. Scheitert die Verknüpfung, geht
 * der Meilenstein wieder weg - beides über `/api/db`, mit denselben Rechten wie von Hand.
 */
export async function addMilestoneWithAsset(projectId: string, type: { id: string; name: string }, position: number): Promise<void> {
  const [milestone] = unwrap(
    await db.from('projekte_milestones').insert({ project_id: projectId, title: type.name, position }).select()
  ) as { id: string }[];
  try {
    unwrap(await db.from('projekte_milestone_assets').insert({ milestone_id: milestone.id, asset_type_id: type.id }).select());
  } catch (error) {
    await db.from('projekte_milestones').delete().eq('id', milestone.id);
    throw error;
  }
}

/** Der Stand je Projekt - geteilt zwischen den Meilensteinen der Seite. */
export const projectAssets = $state<Record<string, ProjectOverview>>({});
const pending = new Map<string, Promise<void>>();

export function ensureProject(projectId: string): Promise<void> {
  if (projectAssets[projectId]) return Promise.resolve();
  return refreshProject(projectId);
}

export function refreshProject(projectId: string): Promise<void> {
  const running = pending.get(projectId);
  if (running) return running;
  const load = api<ProjectOverview>(`/api/projekte/bausteine/projects/${projectId}`)
    .then((overview) => {
      projectAssets[projectId] = overview;
    })
    .catch(() => {
      projectAssets[projectId] = { organization_id: null, company_id: null, links: [] };
    })
    .finally(() => pending.delete(projectId));
  pending.set(projectId, load);
  return load;
}
