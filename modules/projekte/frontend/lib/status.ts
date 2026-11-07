/**
 * Status eines Projekts - muss zu `Project.STATUSES` in `backend/models.py` passen. Die Farbe
 * ist eine Badge-Variante, der Name ein Schlüssel für `t()`.
 */

import type { BadgeVariant } from '#core/design/ui/badge/index.ts';
import type { Milestone, Progress, Task, TaskStatus } from '../types';

export const STATUSES = [
  { value: 'planned', labelKey: 'projekte.status.planned', variant: 'secondary' },
  { value: 'active', labelKey: 'projekte.status.active', variant: 'info' },
  { value: 'paused', labelKey: 'projekte.status.paused', variant: 'warning' },
  { value: 'done', labelKey: 'projekte.status.done', variant: 'success' },
  { value: 'cancelled', labelKey: 'projekte.status.cancelled', variant: 'outline' }
] as const satisfies readonly { value: string; labelKey: string; variant: BadgeVariant }[];

/** Was nicht abgeschlossen ist. */
export const OPEN_STATUSES = ['planned', 'active', 'paused'];

export function statusLabelKey(value: string): string {
  return STATUSES.find((s) => s.value === value)?.labelKey ?? value;
}

export function statusVariant(value: string): BadgeVariant {
  return STATUSES.find((s) => s.value === value)?.variant ?? 'outline';
}

/** Name eines Kontos fürs Auge - Vor- und Nachname, sonst der Anmeldename. */
export function memberName(member: { username: string; first_name: string; last_name: string } | undefined): string {
  if (!member) return '';
  return [member.first_name, member.last_name].filter(Boolean).join(' ') || member.username;
}

/** Erledigte und alle Aufgaben je Projekt. */
export function progressByProject(tasks: Pick<Task, 'project_id' | 'done'>[]): Map<string, Progress> {
  const out = new Map<string, Progress>();
  for (const task of tasks) {
    const entry = out.get(task.project_id) ?? { done: 0, total: 0 };
    entry.total += 1;
    if (task.done) entry.done += 1;
    out.set(task.project_id, entry);
  }
  return out;
}

/** Ist das Datum vorbei (und das Projekt nicht abgeschlossen)? */
export function overdue(date: string | null, status: string, today = new Date()): boolean {
  if (!date || !OPEN_STATUSES.includes(status)) return false;
  return new Date(`${date}T23:59:59`) < today;
}

/**
 * Status einer Aufgabe - die Spalten im Board, in dieser Reihenfolge. Muss zu `Task.STATUSES` passen.
 * `dot`: die Farbe des Punkts (Tokens), der Name steht im Tooltip.
 */
export const TASK_STATUSES = [
  { value: 'open', labelKey: 'projekte.task.status.open', dot: 'bg-muted-foreground' },
  { value: 'in_progress', labelKey: 'projekte.task.status.in_progress', dot: 'bg-info' },
  { value: 'waiting', labelKey: 'projekte.task.status.waiting', dot: 'bg-warning' },
  { value: 'done', labelKey: 'projekte.task.status.done', dot: 'bg-success' }
] as const satisfies readonly { value: TaskStatus; labelKey: string; dot: string }[];

export function taskStatus(value: string) {
  return TASK_STATUSES.find((s) => s.value === value) ?? TASK_STATUSES[0];
}

/** Die Aufgaben je Spalte des Boards, jede nach `position`. */
export function boardColumns(tasks: Task[]): Map<TaskStatus, Task[]> {
  const out = new Map<TaskStatus, Task[]>(TASK_STATUSES.map((s) => [s.value, []]));
  for (const task of tasks) (out.get(task.status) ?? out.get('open')!).push(task);
  for (const list of out.values()) list.sort((a, b) => a.position - b.position || a.title.localeCompare(b.title));
  return out;
}

/**
 * Die Änderungen, wenn `task` in der Spalte `status` vor `before` landet (ohne: ans Ende) - jede Aufgabe
 * der Spalte bekommt ihre neue Stelle; nur, wer sich ändert, steht in der Liste.
 */
export function moveTask(
  tasks: Task[],
  task: Task,
  status: TaskStatus,
  before: Task | null = null
): { id: string; patch: Partial<Task> }[] {
  const column = (boardColumns(tasks).get(status) ?? []).filter((t) => t.id !== task.id);
  const at = before ? column.findIndex((t) => t.id === before.id) : -1;
  column.splice(at < 0 ? column.length : at, 0, task);
  const changes: { id: string; patch: Partial<Task> }[] = [];
  column.forEach((row, index) => {
    const patch: Partial<Task> = {};
    if (row.position !== index) patch.position = index;
    if (row.id === task.id && row.status !== status) patch.status = status;
    if (Object.keys(patch).length) changes.push({ id: row.id, patch });
  });
  return changes;
}

export type TaskBucket = 'overdue' | 'today' | 'week' | 'later' | 'none' | 'done';

/** Für „Meine Aufgaben“: überfällig, heute, diese Woche (7 Tage), später, ohne Frist - nach dem Datum des Browsers. */
export function taskBucket(task: Pick<Task, 'due_date' | 'done'>, today = new Date()): TaskBucket {
  if (task.done) return 'done';
  if (!task.due_date) return 'none';
  const day = (d: Date) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
  const now = day(today);
  if (task.due_date < now) return 'overdue';
  if (task.due_date === now) return 'today';
  const week = new Date(today);
  week.setDate(week.getDate() + 7);
  return task.due_date <= day(week) ? 'week' : 'later';
}

/** Meilensteine (mit Titel) und Aufgaben einer Vorlage. */
export function templateCounts(template: { items: { title: string; tasks: unknown[] }[] }): { milestones: number; tasks: number } {
  return {
    milestones: template.items.filter((item) => item.title).length,
    tasks: template.items.reduce((sum, item) => sum + item.tasks.length, 0)
  };
}

/** Stand eines Meilensteins in der Liste der Projektseite - der Punkt vor dem Namen. */
export type MilestoneState = 'open' | 'active' | 'overdue' | 'reached';

export const MILESTONE_STATES: Record<MilestoneState, { labelKey: string; dot: string }> = {
  open: { labelKey: 'projekte.milestone.state.open', dot: 'bg-muted-foreground' },
  active: { labelKey: 'projekte.milestone.state.active', dot: 'bg-info' },
  overdue: { labelKey: 'projekte.milestone.state.overdue', dot: 'bg-destructive' },
  reached: { labelKey: 'projekte.milestone.state.reached', dot: 'bg-success' }
};

/**
 * Erreicht (abgehakt), überfällig (Frist vorbei, nach dem Datum des Browsers), in Arbeit (eine Aufgabe ist
 * erledigt oder in Arbeit), sonst offen. Gespeichert ist nur `done` - der Rest ergibt sich.
 */
export function milestoneState(
  milestone: Pick<Milestone, 'done' | 'due_date'>,
  tasks: Pick<Task, 'done' | 'status'>[],
  today = new Date()
): MilestoneState {
  if (milestone.done) return 'reached';
  const day = `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, '0')}-${String(today.getDate()).padStart(2, '0')}`;
  if (milestone.due_date && milestone.due_date < day) return 'overdue';
  return tasks.some((x) => x.done || x.status === 'in_progress') ? 'active' : 'open';
}

/** Die Aufgaben je Meilenstein (`''`: ohne oder mit einem Meilenstein, den es nicht mehr gibt), offene vor erledigten. */
export function tasksByMilestone(milestones: Pick<Milestone, 'id'>[], tasks: Task[]): Map<string, Task[]> {
  const known = new Set(milestones.map((m) => m.id));
  const out = new Map<string, Task[]>([...milestones.map((m) => [m.id, []] as [string, Task[]]), ['', []]]);
  for (const task of tasks) out.get(task.milestone_id && known.has(task.milestone_id) ? task.milestone_id : '')!.push(task);
  for (const list of out.values()) list.sort((a, b) => Number(a.done) - Number(b.done) || a.position - b.position);
  return out;
}
