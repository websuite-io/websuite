/** Projektstand im Portal - Endpunkte (`/api/portal/projects`), Typ und Status eines Projekts. */

import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';
import type { BadgeVariant } from '#core/design/ui/badge/index.ts';

/**
 * Ein Projekt, wie ein Kunde es sieht (`modules/projekte/public/`) - ohne Personen; Meilensteine und
 * Aufgaben nur, wenn das Team sie freigegeben hat (Projekt 0.8), Aufgaben nur mit Titel, Stand und Frist.
 */
export interface PortalProject {
  id: string;
  number: string;
  name: string;
  description: string;
  status: string;
  start_date: string | null;
  due_date: string | null;
  closed_at: string | null;
  updated_at: string;
  tasks_total: number;
  tasks_done: number;
  milestones?: { id?: string; title: string; done: boolean; due_date: string | null }[];
  tasks?: {
    id: string;
    title: string;
    status: string;
    done: boolean;
    due_date: string | null;
    milestone_id: string | null;
    /** Projekt 0.9: nur Dateien, die das Team eigens fürs Portal freigegeben hat. */
    attachments?: { id: string; name: string; size: number; content_type: string }[];
  }[];
  /** Die Anliegen an diesem Projekt. */
  tickets?: { id: string; number: string; title: string; status: string }[];
}

async function get<T>(url: string): Promise<T> {
  const response = await apiFetch(url);
  const data = await readJson<T>(response);
  if (!response.ok || data === null) throw new Error(failureMessage(response, data));
  return data;
}

export const loadProjects = async () => (await get<{ projects: PortalProject[] }>('/api/portal/projects')).projects;
export const loadProject = (id: string) => get<PortalProject>(`/api/portal/projects/${id}`);

/** Laufend: nicht erledigt und nicht abgebrochen - nur solche stehen bei einem neuen Anliegen zur Wahl. */
export const isOpen = (project: PortalProject) => project.status !== 'done' && project.status !== 'cancelled';

/** Status eines Projekts - die Werte aus `modules/projekte` (`Project.STATUSES`). */
const PROJECT_STATUS: Record<string, { key: string; variant: BadgeVariant }> = {
  planned: { key: 'kundenportal.project.status.planned', variant: 'secondary' },
  active: { key: 'kundenportal.project.status.active', variant: 'info' },
  paused: { key: 'kundenportal.project.status.paused', variant: 'warning' },
  done: { key: 'kundenportal.project.status.done', variant: 'success' },
  cancelled: { key: 'kundenportal.project.status.cancelled', variant: 'outline' }
};

export const projectStatusKey = (value: string) => PROJECT_STATUS[value]?.key ?? value;
export const projectStatusVariant = (value: string): BadgeVariant => PROJECT_STATUS[value]?.variant ?? 'outline';
