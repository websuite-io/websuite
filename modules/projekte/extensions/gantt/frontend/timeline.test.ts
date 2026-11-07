import { describe, expect, it } from 'vitest';
import { MIN_DAYS, addDays, buildTimeline, daysBetween, dragDays, shifted, span } from './timeline';

const task = (id: string, start_date: string | null, due_date: string | null, extra = {}) => ({
  id, title: id, start_date, due_date, done: false, position: 0, ...extra
});

describe('projekte.gantt - Zeitplan', () => {
  it('rechnet Tage ohne Sommerzeit-Sprung', () => {
    expect(addDays('2026-10-24', 2)).toBe('2026-10-26');
    expect(daysBetween('2026-10-24', '2026-10-26')).toBe(2);
    expect(addDays('2026-03-01', -1)).toBe('2026-02-28');
  });

  it('nimmt für einen fehlenden Termin den anderen, für eine Frist vor dem Beginn den Beginn', () => {
    expect(span({ start_date: '2026-11-02', due_date: null })).toEqual({ start: '2026-11-02', end: '2026-11-02' });
    expect(span({ start_date: null, due_date: '2026-11-02' })).toEqual({ start: '2026-11-02', end: '2026-11-02' });
    expect(span({ start_date: '2026-11-05', due_date: '2026-11-02' })).toEqual({ start: '2026-11-05', end: '2026-11-05' });
    expect(span({ start_date: null, due_date: null })).toBeNull();
  });

  it('legt Balken, Meilensteine und heute in einen Zeitraum mit Luft', () => {
    const plan = buildTimeline(
      [task('b', '2026-11-10', '2026-11-20'), task('a', '2026-11-01', '2026-11-04'), task('ohne', null, null)],
      [{ id: 'm', title: 'Abnahme', due_date: '2026-11-25', done: false }],
      '2026-11-03'
    );
    expect(plan.from).toBe('2026-10-31');
    expect(plan.to).toBe('2026-11-26');
    expect(plan.days).toBe(27);
    expect(plan.bars.map((b) => b.task.id)).toEqual(['a', 'b']);
    expect(plan.bars[0].left).toBeCloseTo((1 / 27) * 100);
    expect(plan.bars[0].width).toBeCloseTo((4 / 27) * 100);
    expect(plan.marks[0].left).toBeCloseTo(((25 + 0.5) / 27) * 100);
    expect(plan.today).toBeCloseTo(((3 + 0.5) / 27) * 100);
    expect(plan.undated).toBe(1);
    // Wochen beginnen montags.
    expect(plan.ticks.map((x) => x.day)).toEqual(['2026-11-02', '2026-11-09', '2026-11-16', '2026-11-23']);
  });

  it('zeigt wenigstens zwei Wochen und markiert Überfälliges, nicht Erledigtes', () => {
    const plan = buildTimeline([task('x', '2026-11-01', '2026-11-02'), task('y', null, '2026-11-02', { done: true })], [], '2026-11-05');
    expect(plan.days).toBe(MIN_DAYS);
    expect(plan.bars.map((b) => b.overdue)).toEqual([true, false]);
  });

  it('ist leer ohne Termine', () => {
    const plan = buildTimeline([task('ohne', null, null)], [{ id: 'm', title: 'M', due_date: null, done: false }], '2026-11-05');
    expect(plan.bars).toEqual([]);
    expect(plan.marks).toEqual([]);
    expect(plan.undated).toBe(1);
  });

  it('verschiebt Beginn und Frist gemeinsam, nur die gesetzten', () => {
    expect(shifted({ start_date: '2026-11-01', due_date: '2026-11-04' }, 3)).toEqual({ start_date: '2026-11-04', due_date: '2026-11-07' });
    expect(shifted({ start_date: null, due_date: '2026-11-04' }, -2)).toEqual({ start_date: null, due_date: '2026-11-02' });
  });

  it('macht aus Pixeln ganze Tage', () => {
    expect(dragDays(50, 300, 30)).toBe(5);
    expect(dragDays(-14, 300, 30)).toBe(-1);
    expect(dragDays(4, 300, 30)).toBe(0);
    expect(dragDays(100, 0, 30)).toBe(0);
  });
});
