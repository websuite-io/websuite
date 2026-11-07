import { describe, expect, it } from 'vitest';
import { groupByProject, overviewGroups, progress, type ServiceProject } from './groups';

const project = (id: string, status = 'active', done = 0, total = 0): ServiceProject => ({
  id,
  number: `O1PR${id}`,
  name: `Projekt ${id}`,
  status,
  tasks_total: total,
  tasks_done: done
});
const service = (id: string, project_id: string | null, status = 'active') => ({ id, project_id, status });

describe('groupByProject', () => {
  it('ordnet Leistungen ihren Projekten zu, in der Reihenfolge der Projekte', () => {
    const groups = groupByProject([service('a', '2'), service('b', '1'), service('c', '2')], [project('1'), project('2')]);
    expect(groups.map((g) => [g.project?.id, g.services.map((s) => s.id)])).toEqual([
      ['1', ['b']],
      ['2', ['a', 'c']]
    ]);
  });

  it('Projekte ohne Leistung bleiben als Gruppe nur mit Kopf', () => {
    const groups = groupByProject([service('a', '1')], [project('1'), project('2')]);
    expect(groups[1]).toEqual({ project: project('2'), services: [] });
  });

  it('ohne oder mit unbekanntem Projekt zuletzt in „Ohne Projekt“', () => {
    const groups = groupByProject([service('a', null), service('b', 'fremd'), service('c', '1')], [project('1')]);
    expect(groups.map((g) => g.project?.id ?? null)).toEqual(['1', null]);
    expect(groups[1].services.map((s) => s.id)).toEqual(['a', 'b']);
  });

  it('ohne Leistungen ohne Projekt keine leere Gruppe', () => {
    expect(groupByProject([], [])).toEqual([]);
    expect(groupByProject([service('a', '1')], [project('1')])).toHaveLength(1);
  });
});

describe('overviewGroups', () => {
  it('nur laufende Leistungen und Gruppen, die gerade zählen', () => {
    const { groups, more } = overviewGroups(
      [service('a', '1', 'ended'), service('b', '2'), service('c', null, 'cancelled')],
      [project('1', 'done'), project('2', 'paused'), project('3', 'active')],
      3
    );
    // 1: abgeschlossen, ohne laufende Leistung - fällt weg; 2: pausiert, aber mit laufender; 3: in Arbeit.
    expect(groups.map((g) => [g.project?.id ?? null, g.services.map((s) => s.id)])).toEqual([
      ['2', ['b']],
      ['3', []]
    ]);
    expect(more).toBe(true);
  });

  it('höchstens `limit` Gruppen, „Alle anzeigen“ nur, wenn die Seite mehr hat', () => {
    const projects = [project('1'), project('2'), project('3')];
    const services = [service('a', '1'), service('b', '2'), service('c', '3')];
    expect(overviewGroups(services, projects, 2).groups).toHaveLength(2);
    expect(overviewGroups(services, projects, 2).more).toBe(true);
    expect(overviewGroups(services, projects, 3).more).toBe(false);
  });

  it('nichts, was zählt - leer', () => {
    expect(overviewGroups([service('a', null, 'ended')], [project('1', 'done')], 3).groups).toEqual([]);
  });
});

describe('progress', () => {
  it('in Prozent, ohne Aufgaben kein Wert', () => {
    expect(progress(project('1', 'active', 1, 3))).toBe(33);
    expect(progress(project('1'))).toBeNull();
  });
});
