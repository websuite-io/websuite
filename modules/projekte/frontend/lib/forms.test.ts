import { describe, expect, it } from 'vitest';
import { render } from 'svelte/server';
import TemplateItemsEditor from '../components/TemplateItemsEditor.svelte';
import {
  copyItems,
  emptyMilestone,
  move,
  offsetOf,
  removeAt,
  suggestedTemplate,
  taskDateProblem,
  taskDraft,
  taskPatch,
  templatePayload
} from './forms';
import type { Task, TemplateItem } from '../types';

const task: Task = {
  id: 't1', project_id: 'p', milestone_id: 'm1', title: 'Entwurf', description: 'alt', done: false, done_at: null,
  assigned_to_id: 7, due_date: '2026-11-30', position: 0, status: 'in_progress', start_date: null, portal_visible: true
};

describe('Formular einer Aufgabe', () => {
  it('füllt den Entwurf aus der Aufgabe', () => {
    expect(taskDraft(task)).toEqual({
      title: 'Entwurf', description: 'alt', status: 'in_progress', assigned: '7', milestone: 'm1', start: '',
      due: '2026-11-30', portal: true
    });
  });

  it('schickt leere Felder als null und trimmt Text', () => {
    const draft = { ...taskDraft(task), title: '  Neu  ', description: ' x ', assigned: '', milestone: '', due: '' };
    expect(taskPatch(draft)).toEqual({
      title: 'Neu', description: 'x', status: 'in_progress', assigned_to_id: null, milestone_id: null,
      start_date: null, due_date: null, portal_visible: true
    });
  });

  it('speichert nicht ohne Titel', () => {
    expect(taskPatch({ ...taskDraft(task), title: '   ' })).toBeNull();
  });

  it('meldet eine Frist vor dem Beginn', () => {
    expect(taskDateProblem({ start: '2026-11-02', due: '2026-11-01' })).toBe('projekte.task.dueBeforeStart');
    expect(taskDateProblem({ start: '2026-11-01', due: '2026-11-01' })).toBeNull();
    expect(taskDateProblem({ start: '', due: '2026-11-01' })).toBeNull();
  });
});

const items = (): TemplateItem[] => [
  { title: 'Konzept', offset_days: 7, portal_visible: true, tasks: [
    { title: 'Briefing', description: '', offset_days: 1 }, { title: 'Skizze', description: '', offset_days: 3 }] },
  { title: 'Umsetzung', offset_days: 30, portal_visible: false, tasks: [] }
];

describe('Einträge einer Vorlage', () => {
  it('schiebt nach oben und unten, am Rand nicht weiter', () => {
    expect(move(['a', 'b', 'c'], 2, -1)).toEqual(['a', 'c', 'b']);
    expect(move(['a', 'b', 'c'], 0, 1)).toEqual(['b', 'a', 'c']);
    expect(move(['a', 'b'], 0, -1)).toEqual(['a', 'b']);
    expect(move(['a', 'b'], 1, 1)).toEqual(['a', 'b']);
  });

  it('löscht und legt an, ohne die geladene Vorlage zu ändern', () => {
    const original = items();
    const copy = copyItems(original);
    copy[0].tasks[0].title = 'Geändert';
    copy[0].tasks = removeAt(copy[0].tasks, 1);
    expect(original[0].tasks.map((x) => x.title)).toEqual(['Briefing', 'Skizze']);
    expect(copy[0].tasks.map((x) => x.title)).toEqual(['Geändert']);
    expect([...copy, emptyMilestone()]).toHaveLength(3);
  });

  it('liest Tage als ganze Zahl oder keine', () => {
    expect([offsetOf('5'), offsetOf(2.7), offsetOf(''), offsetOf(null), offsetOf('x'), offsetOf(-3)]).toEqual([5, 2, null, null, null, -3]);
  });

  it('speichert ohne leere Einträge, getrimmt', () => {
    const draft = [...items(), emptyMilestone(), { title: '', offset_days: null, portal_visible: true, tasks: [{ title: ' Lose ', description: ' d ', offset_days: null }] }];
    draft[0].tasks.push({ title: '   ', description: '', offset_days: 1 });
    draft[0].title = ' Konzept ';
    expect(templatePayload(draft)).toEqual([
      { title: 'Konzept', offset_days: 7, portal_visible: true, tasks: [
        { title: 'Briefing', description: '', offset_days: 1 }, { title: 'Skizze', description: '', offset_days: 3 }] },
      { title: 'Umsetzung', offset_days: 30, portal_visible: false, tasks: [] },
      { title: '', offset_days: null, portal_visible: true, tasks: [{ title: 'Lose', description: 'd', offset_days: null }] }
    ]);
  });

  it('zeigt jeden Meilenstein und jede Aufgabe zum Bearbeiten', () => {
    const html = render(TemplateItemsEditor, { props: { items: items() } }).body;
    expect(html).toContain('value="Konzept"');
    expect(html).toContain('value="Skizze"');
    expect(html.match(/projekte\.templates\.removeTask/g)?.length).toBeGreaterThanOrEqual(2);
    expect(html).toContain('projekte.templates.addMilestone');
  });
});

describe('Vorschlag je Produkt', () => {
  const choices = [
    { id: 'alt', product_id: 'web', updated_at: '2026-10-01T10:00:00Z' },
    { id: 'neu', product_id: 'web', updated_at: '2026-10-20T10:00:00Z' },
    { id: 'server', product_id: 'srv', updated_at: '2026-10-25T10:00:00Z' },
    { id: 'ohne', product_id: null, updated_at: '2026-10-29T10:00:00Z' }
  ];

  it('nimmt die zuletzt geänderte Vorlage des Produkts', () => {
    expect(suggestedTemplate(choices, 'web')).toBe('neu');
    expect(suggestedTemplate(choices, 'srv')).toBe('server');
  });

  it('schlägt ohne Produkt oder ohne passende Vorlage nichts vor', () => {
    expect(suggestedTemplate(choices, '')).toBe('');
    expect(suggestedTemplate(choices, 'shop')).toBe('');
  });
});
