/** Lesen und Schreiben der Projekte - alles über `/api/db` (gemeinsame Tabellen). */

import { db } from '#core/api/db.ts';
import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';
import { csrfToken } from '#core/api/csrf.ts';
import { applySteps, toSteps, type TableConfig, type TableState } from '#core/design/data-table/dataTable.ts';
import type { Milestone, NotifySettings, Project, ProjectTemplate, Task, TaskAttachment, TaskComment, TeamMember } from '../types';

function unwrap<T>(result: { data: T; error: { message: string } | null }): T {
  if (result.error) throw new Error(result.error.message);
  return result.data;
}

export async function loadTeam(): Promise<Map<number, TeamMember>> {
  const rows = unwrap(await db.from('team_members').select('*').order('username')) as TeamMember[];
  return new Map(rows.map((m) => [m.id, m]));
}

export async function loadProjectPage(state: TableState, config: TableConfig): Promise<{ rows: Project[]; total: number }> {
  const result = await applySteps(db.from('projekte_projects').select('*', { count: 'exact' }), toSteps(state, config));
  if (result.error) throw new Error(result.error.message);
  return { rows: result.data as Project[], total: result.count ?? result.data.length };
}

export async function loadOrganizationProjects(organizationId: string): Promise<Project[]> {
  return unwrap(
    await db.from('projekte_projects').select('*').eq('organization_id', organizationId).order('updated_at', { ascending: false })
  ) as Project[];
}

/** Nur `project_id` und `done` - für den Fortschritt in Listen. */
export async function loadTaskStates(projectIds: string[]): Promise<Pick<Task, 'project_id' | 'done'>[]> {
  if (!projectIds.length) return [];
  return unwrap(await db.from('projekte_tasks').select('*').in('project_id', projectIds)) as Task[];
}

export async function loadProject(id: string): Promise<{ project: Project; milestones: Milestone[]; tasks: Task[] } | null> {
  const [project, milestones, tasks] = await Promise.all([
    db.from('projekte_projects').select('*').eq('id', id).maybeSingle(),
    db.from('projekte_milestones').select('*').eq('project_id', id).order('position'),
    db.from('projekte_tasks').select('*').eq('project_id', id).order('position')
  ]);
  if (!project.data) return null;
  return { project: project.data as Project, milestones: unwrap(milestones) as Milestone[], tasks: unwrap(tasks) as Task[] };
}

export async function createProject(row: Partial<Project>): Promise<Project> {
  return (unwrap(await db.from('projekte_projects').insert(row).select()) as Project[])[0];
}

export async function updateProject(id: string, patch: Partial<Project>): Promise<Project> {
  return (unwrap(await db.from('projekte_projects').update(patch).eq('id', id).select()) as Project[])[0];
}

export async function deleteProject(id: string): Promise<void> {
  unwrap(await db.from('projekte_projects').delete().eq('id', id));
}

export async function createTask(row: Partial<Task>): Promise<Task> {
  return (unwrap(await db.from('projekte_tasks').insert(row).select()) as Task[])[0];
}

export async function updateTask(id: string, patch: Partial<Task>): Promise<Task> {
  return (unwrap(await db.from('projekte_tasks').update(patch).eq('id', id).select()) as Task[])[0];
}

export async function deleteTask(id: string): Promise<void> {
  unwrap(await db.from('projekte_tasks').delete().eq('id', id));
}

export async function createMilestone(row: Partial<Milestone>): Promise<Milestone> {
  return (unwrap(await db.from('projekte_milestones').insert(row).select()) as Milestone[])[0];
}

export async function updateMilestone(id: string, patch: Partial<Milestone>): Promise<Milestone> {
  return (unwrap(await db.from('projekte_milestones').update(patch).eq('id', id).select()) as Milestone[])[0];
}

export async function deleteMilestone(id: string): Promise<void> {
  unwrap(await db.from('projekte_milestones').delete().eq('id', id));
}

/** Organisationen zum Auswählen - gesucht am Server, höchstens acht. */
export async function searchOrganizations(text: string): Promise<{ id: string; name: string; display_id: string }[]> {
  return unwrap(await db.from('crm_organizations').select('*').search(text).order('name').limit(8)) as {
    id: string;
    name: string;
    display_id: string;
  }[];
}

/** Ein Aufruf von `/api/projekte/…` - der Fehlertext des Servers als `Error`. */
async function api<T = unknown>(path: string, init: RequestInit = {}): Promise<T> {
  const response = await apiFetch(path, {
    ...init,
    headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() }
  });
  const data = await readJson<T>(response);
  if (!response.ok) throw new Error(failureMessage(response, data));
  return data as T;
}

/** „Meine Aufgaben“: die Aufgaben des Kontos über alle Projekte, offene zuerst, nach Frist. */
export async function loadMyTasks(userId: number, withDone = false): Promise<Task[]> {
  let query = db.from('projekte_tasks').select('*').eq('assigned_to_id', userId);
  if (!withDone) query = query.eq('done', false);
  return unwrap(await query.order('due_date', { ascending: true }).limit(500)) as Task[];
}

export async function loadComments(taskId: string): Promise<TaskComment[]> {
  return unwrap(await db.from('projekte_task_comments').select('*').eq('task_id', taskId).order('created_at')) as TaskComment[];
}

export async function addComment(taskId: string, body: string): Promise<TaskComment> {
  return api<TaskComment>(`/api/projekte/tasks/${taskId}/comments`, { method: 'POST', body: JSON.stringify({ body }) });
}

export async function deleteComment(id: string): Promise<void> {
  await api(`/api/projekte/comments/${id}`, { method: 'DELETE' });
}

export async function loadTemplates(): Promise<ProjectTemplate[]> {
  return unwrap(await db.from('projekte_templates').select('*').order('name')) as ProjectTemplate[];
}

export async function createTemplate(row: Partial<ProjectTemplate>): Promise<ProjectTemplate> {
  return (unwrap(await db.from('projekte_templates').insert(row).select()) as ProjectTemplate[])[0];
}

export async function updateTemplate(id: string, patch: Partial<ProjectTemplate>): Promise<ProjectTemplate> {
  return (unwrap(await db.from('projekte_templates').update(patch).eq('id', id).select()) as ProjectTemplate[])[0];
}

export async function deleteTemplate(id: string): Promise<void> {
  unwrap(await db.from('projekte_templates').delete().eq('id', id));
}

/** Die Meilensteine und Aufgaben einer Vorlage am Projekt anlegen. */
export async function applyTemplate(projectId: string, templateId: string): Promise<{ milestones: number; tasks: number }> {
  return api(`/api/projekte/projects/${projectId}/template`, { method: 'POST', body: JSON.stringify({ template_id: templateId }) });
}

export async function saveAsTemplate(projectId: string, name: string): Promise<{ id: string; name: string }> {
  return api(`/api/projekte/projects/${projectId}/save-template`, { method: 'POST', body: JSON.stringify({ name }) });
}

// --- Anhänge an Aufgaben (Projekt 0.9) ---

export async function loadAttachments(taskId: string): Promise<TaskAttachment[]> {
  return api<TaskAttachment[]>(`/api/projekte/tasks/${taskId}/attachments`);
}

/** Dateien hochladen - ohne `Content-Type`, den setzt der Browser fürs Formular. */
export async function uploadAttachments(taskId: string, files: File[]): Promise<TaskAttachment[]> {
  const form = new FormData();
  for (const file of files) form.append('files', file);
  const response = await apiFetch(`/api/projekte/tasks/${taskId}/attachments`, {
    method: 'POST',
    headers: { 'X-CSRFToken': csrfToken() },
    body: form
  });
  const data = await readJson<TaskAttachment[]>(response);
  if (!response.ok) throw new Error(failureMessage(response, data));
  return data as TaskAttachment[];
}

export async function setAttachmentPortal(id: string, portalVisible: boolean): Promise<TaskAttachment> {
  return api<TaskAttachment>(`/api/projekte/attachments/${id}`, { method: 'PATCH', body: JSON.stringify({ portal_visible: portalVisible }) });
}

export async function deleteAttachment(id: string): Promise<void> {
  await api(`/api/projekte/attachments/${id}`, { method: 'DELETE' });
}

// --- Meldungen je Konto (Projekt 0.9) ---

export const loadNotifySettings = () => api<NotifySettings>('/api/projekte/notifications');

export const saveNotifySettings = (settings: Partial<NotifySettings>) =>
  api<NotifySettings>('/api/projekte/notifications', { method: 'PUT', body: JSON.stringify(settings) });

// --- Verbindungen in der Seitenleiste ---

/** Der Nextcloud-Ordner der Organisation des Projekts (über `crm.nextcloud`) - `null` ohne Ordner. */
export const loadProjectFolder = (projectId: string) =>
  api<{ folder: { path: string; url: string } | null }>(`/api/projekte/projects/${encodeURIComponent(projectId)}/folder`);
