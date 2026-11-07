/**
 * Leistungen nach Projekten (gewünscht am 25.10.2026) - reine Funktionen ohne Imports, damit sie
 * ohne Svelte und Browser prüfbar sind (`groups.test.ts`).
 *
 * Je Projekt eine Gruppe in der Reihenfolge des Servers (laufende zuerst), darin seine Leistungen;
 * Leistungen ohne (sichtbares) Projekt zuletzt in einer Gruppe ohne Projekt. Ein Projekt ohne
 * Leistung ist eine Gruppe nur mit Kopf.
 */

/** Was der Kopf einer Gruppe braucht - so liefert es `/api/portal/services` unter `projects`. */
export interface ServiceProject {
  id: string;
  number: string;
  name: string;
  status: string;
  tasks_total: number;
  tasks_done: number;
}

/** Was die Gruppierung von einer Leistung braucht. */
export interface Groupable {
  status: string;
  project_id?: string | null;
}

export interface ServiceGroup<S extends Groupable = Groupable> {
  /** `null`: die Gruppe „Ohne Projekt“. */
  project: ServiceProject | null;
  services: S[];
}

export function groupByProject<S extends Groupable>(services: S[], projects: ServiceProject[]): ServiceGroup<S>[] {
  const groups: ServiceGroup<S>[] = projects.map((project) => ({ project, services: [] }));
  const byId = new Map(groups.map((group) => [group.project!.id, group]));
  const rest: S[] = [];
  for (const service of services) {
    const group = service.project_id ? byId.get(service.project_id) : undefined;
    if (group) group.services.push(service);
    else rest.push(service);
  }
  return rest.length ? [...groups, { project: null, services: rest }] : groups;
}

/**
 * Was die Übersicht zeigt: nur laufende Leistungen und nur Gruppen, die gerade zählen - mit
 * laufender Leistung oder einem Projekt in Arbeit (`active`) -, höchstens `limit`. `more`: auf der
 * Seite „Leistungen“ steht mehr (weitere Gruppen oder Leistungen), dann „Alle anzeigen“.
 */
export function overviewGroups<S extends Groupable>(
  services: S[],
  projects: ServiceProject[],
  limit: number
): { groups: ServiceGroup<S>[]; more: boolean } {
  const all = groupByProject(services, projects);
  const current = groupByProject(
    services.filter((service) => service.status === 'active'),
    projects
  ).filter((group) => group.services.length || group.project?.status === 'active');
  const groups = current.slice(0, Math.max(0, limit));
  const count = (list: ServiceGroup<S>[]) => list.reduce((sum, group) => sum + group.services.length, 0);
  return { groups, more: all.length > groups.length || count(all) > count(groups) };
}

/** Der Fortschritt eines Projekts in Prozent - ohne Aufgaben `null` (dann kein Balken). */
export const progress = (project: ServiceProject) =>
  project.tasks_total ? Math.round((project.tasks_done / project.tasks_total) * 100) : null;
