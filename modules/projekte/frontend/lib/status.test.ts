import { describe, expect, it } from 'vitest';
import { boardColumns, milestoneState, moveTask, overdue, progressByProject, taskBucket, tasksByMilestone, templateCounts } from './status';
import type { Task } from '../types';

describe('Projekte', () => {
  it('zählt Aufgaben je Projekt', () => {
    const map = progressByProject([
      { project_id: 'a', done: true },
      { project_id: 'a', done: false },
      { project_id: 'b', done: true }
    ]);
    expect(map.get('a')).toEqual({ done: 1, total: 2 });
    expect(map.get('b')).toEqual({ done: 1, total: 1 });
  });

  it('ist überfällig nur, solange es offen ist', () => {
    const heute = new Date('2026-10-19T12:00:00');
    expect(overdue('2026-10-18', 'active', heute)).toBe(true);
    expect(overdue('2026-10-19', 'active', heute)).toBe(false);
    expect(overdue('2026-10-18', 'done', heute)).toBe(false);
    expect(overdue(null, 'active', heute)).toBe(false);
  });

  const task = (id: string, status: Task['status'], position: number): Task => ({
    id, status, position, project_id: 'p', milestone_id: null, title: id, description: '', done: status === 'done',
    done_at: null, assigned_to_id: null, due_date: null, start_date: null, portal_visible: false
  });

  it('ordnet das Board nach Status und Stelle', () => {
    const columns = boardColumns([task('b', 'open', 2), task('a', 'open', 1), task('c', 'waiting', 0)]);
    expect(columns.get('open')!.map((t) => t.id)).toEqual(['a', 'b']);
    expect(columns.get('waiting')!.map((t) => t.id)).toEqual(['c']);
    expect(columns.get('done')).toEqual([]);
  });

  it('verschiebt eine Karte und ändert nur, was sich ändert', () => {
    const tasks = [task('a', 'open', 0), task('b', 'open', 1), task('c', 'in_progress', 0)];
    // a vor c in „In Arbeit“: a bekommt Status und Stelle 0, c rückt auf 1; b bleibt.
    expect(moveTask(tasks, tasks[0], 'in_progress', tasks[2])).toEqual([
      { id: 'a', patch: { status: 'in_progress' } },
      { id: 'c', patch: { position: 1 } }
    ]);
    // Ans Ende derselben Spalte.
    expect(moveTask(tasks, tasks[0], 'open')).toEqual([
      { id: 'b', patch: { position: 0 } },
      { id: 'a', patch: { position: 1 } }
    ]);
    expect(moveTask(tasks, tasks[1], 'open')).toEqual([]);
  });

  it('teilt Meine Aufgaben nach Frist ein', () => {
    const heute = new Date('2026-10-29T10:00:00');
    expect(taskBucket({ due_date: '2026-10-28', done: false }, heute)).toBe('overdue');
    expect(taskBucket({ due_date: '2026-10-29', done: false }, heute)).toBe('today');
    expect(taskBucket({ due_date: '2026-11-05', done: false }, heute)).toBe('week');
    expect(taskBucket({ due_date: '2026-11-06', done: false }, heute)).toBe('later');
    expect(taskBucket({ due_date: null, done: false }, heute)).toBe('none');
    expect(taskBucket({ due_date: '2026-10-01', done: true }, heute)).toBe('done');
  });

  it('zählt Meilensteine und Aufgaben einer Vorlage', () => {
    expect(templateCounts({ items: [{ title: 'M', tasks: [1, 2] }, { title: '', tasks: [3] }] })).toEqual({ milestones: 1, tasks: 3 });
  });
});

describe('Meilensteine auf der Projektseite', () => {
  const heute = new Date('2026-10-30T12:00:00');
  const aufgabe = (id: string, milestone_id: string | null, done = false, position = 0, status: Task['status'] = done ? 'done' : 'open'): Task => ({
    id, status, position, project_id: 'p', milestone_id, title: id, description: '', done,
    done_at: null, assigned_to_id: null, due_date: null, start_date: null, portal_visible: false
  });

  it('Stand: erreicht, überfällig, in Arbeit, offen', () => {
    expect(milestoneState({ done: true, due_date: '2026-10-01' }, [], heute)).toBe('reached');
    expect(milestoneState({ done: false, due_date: '2026-10-29' }, [], heute)).toBe('overdue');
    expect(milestoneState({ done: false, due_date: '2026-10-30' }, [], heute)).toBe('open');
    expect(milestoneState({ done: false, due_date: null }, [aufgabe('a', 'm', true)], heute)).toBe('active');
    expect(milestoneState({ done: false, due_date: null }, [aufgabe('a', 'm', false, 0, 'in_progress')], heute)).toBe('active');
    expect(milestoneState({ done: false, due_date: null }, [aufgabe('a', 'm')], heute)).toBe('open');
  });

  it('Aufgaben je Meilenstein, offene zuerst; unbekannter Meilenstein zählt als ohne', () => {
    const groups = tasksByMilestone([{ id: 'm' }], [
      aufgabe('fertig', 'm', true, 0), aufgabe('zwei', 'm', false, 2), aufgabe('eins', 'm', false, 1),
      aufgabe('lose', null), aufgabe('weg', 'geloescht')
    ]);
    expect(groups.get('m')!.map((x) => x.id)).toEqual(['eins', 'zwei', 'fertig']);
    expect(groups.get('')!.map((x) => x.id)).toEqual(['lose', 'weg']);
  });
});
