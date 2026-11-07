/**
 * Rechnen für den Zeitplan (`projekte.gantt`): welche Tage er zeigt, wo jeder Balken steht, wohin ein
 * Verschieben die Termine legt. Ohne Oberfläche, damit es sich testen lässt.
 *
 * Tage sind ISO-Daten (`2026-10-30`) wie in `/api/db`; gerechnet wird in UTC, damit Sommerzeit keinen
 * Tag verschluckt.
 */

/** Was der Zeitplan von einer Aufgabe braucht - passt zu `Task` der Projekte. */
export interface TimelineTask {
  id: string;
  title: string;
  start_date: string | null;
  due_date: string | null;
  done: boolean;
  position: number;
}

export interface TimelineMilestone {
  id: string;
  title: string;
  due_date: string | null;
  done: boolean;
}

export interface Bar<T extends TimelineTask = TimelineTask> {
  task: T;
  start: string;
  end: string;
  /** Prozent der Breite. */
  left: number;
  width: number;
  overdue: boolean;
}

export interface Mark {
  milestone: TimelineMilestone;
  day: string;
  left: number;
}

export interface Tick {
  day: string;
  left: number;
}

export interface Timeline<T extends TimelineTask = TimelineTask> {
  from: string;
  to: string;
  days: number;
  bars: Bar<T>[];
  marks: Mark[];
  ticks: Tick[];
  /** Wo heute steht - `null`, wenn heute nicht im Zeitraum liegt. */
  today: number | null;
  /** Aufgaben ohne Beginn und ohne Frist - sie haben keinen Balken. */
  undated: number;
}

/** Wenigstens so viele Tage zeigt der Zeitplan, damit ein einzelner Balken nicht die ganze Breite füllt. */
export const MIN_DAYS = 14;

const DAY = 86_400_000;
const toTime = (iso: string) => Date.UTC(Number(iso.slice(0, 4)), Number(iso.slice(5, 7)) - 1, Number(iso.slice(8, 10)));
const toIso = (time: number) => new Date(time).toISOString().slice(0, 10);

export function addDays(iso: string, days: number): string {
  return toIso(toTime(iso) + days * DAY);
}

/** Tage von `a` bis `b` (gleicher Tag: 0). */
export function daysBetween(a: string, b: string): number {
  return Math.round((toTime(b) - toTime(a)) / DAY);
}

/** Beginn und Ende des Balkens: fehlt eines, ist es ein Tag; steht die Frist vor dem Beginn, gilt der Beginn. */
export function span(task: Pick<TimelineTask, 'start_date' | 'due_date'>): { start: string; end: string } | null {
  const start = task.start_date ?? task.due_date;
  const end = task.due_date ?? task.start_date;
  if (!start || !end) return null;
  return end < start ? { start, end: start } : { start, end };
}

/** Wochen (Montag) bis gut zwei Monate, darüber Monatsanfänge. */
function ticks(from: string, days: number): Tick[] {
  const out: Tick[] = [];
  const weekly = days <= 62;
  for (let i = 0; i < days; i++) {
    const day = addDays(from, i);
    const start = weekly ? new Date(toTime(day)).getUTCDay() === 1 : day.endsWith('-01');
    if (start) out.push({ day, left: (i / days) * 100 });
  }
  return out;
}

export function buildTimeline<T extends TimelineTask>(tasks: T[], milestones: TimelineMilestone[], today: string): Timeline<T> {
  const spans = tasks.map((task) => ({ task, span: span(task) }));
  const dated = spans.filter((x): x is { task: T; span: { start: string; end: string } } => x.span !== null);
  const marksIn = milestones.filter((m): m is TimelineMilestone & { due_date: string } => !!m.due_date);
  const all = [...dated.flatMap((x) => [x.span.start, x.span.end]), ...marksIn.map((m) => m.due_date)].sort();
  const undated = tasks.length - dated.length;
  if (!all.length) return { from: today, to: today, days: 0, bars: [], marks: [], ticks: [], today: null, undated };

  // Einen Tag Luft an beiden Seiten; zu kurze Zeiträume wachsen nach hinten.
  const from = addDays(all[0], -1);
  let to = addDays(all[all.length - 1], 1);
  if (daysBetween(from, to) + 1 < MIN_DAYS) to = addDays(from, MIN_DAYS - 1);
  const days = daysBetween(from, to) + 1;
  const at = (day: string) => (daysBetween(from, day) / days) * 100;

  const bars = dated
    .sort((a, b) => a.span.start.localeCompare(b.span.start) || a.task.position - b.task.position)
    .map(({ task, span: s }) => ({
      task,
      start: s.start,
      end: s.end,
      left: at(s.start),
      width: ((daysBetween(s.start, s.end) + 1) / days) * 100,
      overdue: !task.done && s.end < today
    }));
  const marks = marksIn.map((milestone) => ({ milestone, day: milestone.due_date, left: at(milestone.due_date) + 50 / days }));
  const inside = today >= from && today <= to;
  return { from, to, days, bars, marks, ticks: ticks(from, days), today: inside ? at(today) + 50 / days : null, undated };
}

/** Um `days` Tage verschoben - Beginn und Frist gemeinsam, nur die, die gesetzt sind. */
export function shifted(task: Pick<TimelineTask, 'start_date' | 'due_date'>, days: number): { start_date: string | null; due_date: string | null } {
  return {
    start_date: task.start_date ? addDays(task.start_date, days) : null,
    due_date: task.due_date ? addDays(task.due_date, days) : null
  };
}

/** Wie viele Tage ein Ziehen um `pixels` bei `width` Pixeln für `days` Tage bedeutet. */
export function dragDays(pixels: number, width: number, days: number): number {
  if (width <= 0 || days <= 0) return 0;
  return Math.round((pixels / width) * days) || 0;
}
