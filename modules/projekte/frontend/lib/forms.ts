/**
 * Die Logik der Formulare (Projekt 0.9) - ohne DOM, damit Vitest sie prüft: Aufgabe (Entwurf und was
 * gespeichert wird), Einträge einer Vorlage (anlegen, ändern, sortieren, löschen) und der Vorschlag
 * einer Vorlage je Produkt. Der Server prüft alles noch einmal (`templates.clean_items`, `Task.save`).
 */
import type { ProjectTemplate, Task, TemplateItem, TemplateTask } from '../types';

export interface TaskDraft {
  title: string;
  description: string;
  status: string;
  assigned: string;
  milestone: string;
  start: string;
  due: string;
  portal: boolean;
}

export function taskDraft(task: Task): TaskDraft {
  return {
    title: task.title,
    description: task.description ?? '',
    status: task.status,
    assigned: task.assigned_to_id != null ? String(task.assigned_to_id) : '',
    milestone: task.milestone_id ?? '',
    start: task.start_date ?? '',
    due: task.due_date ?? '',
    portal: task.portal_visible
  };
}

/** Was „Speichern“ schickt - leere Felder als `null`, Text getrimmt; `null`, wenn der Titel fehlt. */
export function taskPatch(draft: TaskDraft): Partial<Task> | null {
  const title = draft.title.trim();
  if (!title) return null;
  return {
    title,
    description: draft.description.trim(),
    status: draft.status as Task['status'],
    assigned_to_id: draft.assigned ? Number(draft.assigned) : null,
    milestone_id: draft.milestone || null,
    start_date: draft.start || null,
    due_date: draft.due || null,
    portal_visible: draft.portal
  };
}

/** Eine Frist ist nicht vor dem Beginn - sonst der Schlüssel der Meldung. */
export function taskDateProblem(draft: Pick<TaskDraft, 'start' | 'due'>): string | null {
  return draft.start && draft.due && draft.due < draft.start ? 'projekte.task.dueBeforeStart' : null;
}

// --- Einträge einer Vorlage ---------------------------------------------------------------------

export const emptyTask = (): TemplateTask => ({ title: '', description: '', offset_days: null });
export const emptyMilestone = (): TemplateItem => ({ title: '', offset_days: null, portal_visible: true, tasks: [emptyTask()] });

/** Eine tiefe Kopie - der Editor ändert nie die geladene Vorlage. */
export function copyItems(items: TemplateItem[]): TemplateItem[] {
  return items.map((item) => ({ ...item, ext: item.ext ? { ...item.ext } : undefined, tasks: item.tasks.map((task) => ({ ...task })) }));
}

/** Ein Eintrag eine Stelle nach oben (`-1`) oder unten (`1`) - am Rand bleibt alles, wie es ist. */
export function move<T>(list: T[], index: number, direction: -1 | 1): T[] {
  const target = index + direction;
  if (index < 0 || index >= list.length || target < 0 || target >= list.length) return list;
  const next = [...list];
  [next[index], next[target]] = [next[target], next[index]];
  return next;
}

export function removeAt<T>(list: T[], index: number): T[] {
  return list.filter((_, n) => n !== index);
}

/** Tage als Zahl, leer oder nicht lesbar: `null` (keine Frist). */
export function offsetOf(value: unknown): number | null {
  if (value === null || value === undefined || value === '') return null;
  const number = Number(value);
  return Number.isFinite(number) ? Math.trunc(number) : null;
}

/**
 * Was gespeichert wird: Text getrimmt, Aufgaben ohne Titel weg, Meilensteine ohne Titel und ohne
 * Aufgaben weg (ein Eintrag ohne Titel steht für Aufgaben ohne Meilenstein).
 */
export function templatePayload(items: TemplateItem[]): TemplateItem[] {
  return items
    .map((item) => ({
      title: item.title.trim(),
      offset_days: offsetOf(item.offset_days),
      portal_visible: item.portal_visible !== false,
      tasks: item.tasks
        .map((task) => ({ title: task.title.trim(), description: (task.description ?? '').trim(), offset_days: offsetOf(task.offset_days) }))
        .filter((task) => task.title),
      // Teile von Erweiterungen (`ext`) gehen unverändert mit - geprüft wird am Server.
      ...(item.ext && Object.keys(item.ext).length ? { ext: item.ext } : {})
    }))
    .filter((item) => item.title || item.tasks.length);
}

// --- Vorschlag je Produkt -----------------------------------------------------------------------

/**
 * Die Vorlage zum gewählten Produkt (die zuletzt geänderte, wenn es mehrere gibt) - unter den Vorlagen,
 * die zur Wahl stehen. Ohne Produkt oder ohne passende Vorlage: `''`.
 */
export function suggestedTemplate(choices: Pick<ProjectTemplate, 'id' | 'product_id' | 'updated_at'>[], productId: string): string {
  if (!productId) return '';
  const fitting = choices.filter((x) => x.product_id === productId).sort((a, b) => b.updated_at.localeCompare(a.updated_at));
  return fitting[0]?.id ?? '';
}
