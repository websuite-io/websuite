/**
 * Der Zähler „x von 100": wie oft ein Skript vom Anfang bis zum Ende durchgegangen wurde.
 *
 * Das Ziel ist, jedes Skript hundertmal durchzugehen. Es zählt jeder vollständige
 * Durchgang - getippt, gesprochen oder als Kette, mit oder ohne Fehler: die
 * Bewertung läuft getrennt, hier geht es um Wiederholung.
 *
 * Hier steht nur das Rechenbare. Das Schreiben und das Halten des Zählerstands
 * steht in `scriptRunCount.ts`.
 */

export const RUN_GOAL = 100;

/** `talk` ist die Gesprächsübung: ein Durchgang ist dort eine Variante des Gesprächs. */
export type RunChannel = 'typed' | 'spoken' | 'chain' | 'talk';

export interface RunProgress {
  count: number;
  goal: number;
  /** 0-100, gedeckelt: über das Ziel hinaus bleibt der Balken voll. */
  percent: number;
  reached: boolean;
}

export function runProgress(count: number, goal = RUN_GOAL): RunProgress {
  const safe = Number.isFinite(count) ? Math.max(0, Math.floor(count)) : 0;
  return {
    count: safe,
    goal,
    percent: Math.min(100, Math.round((safe / goal) * 100)),
    reached: safe >= goal
  };
}

/**
 * Der Satz nach einem Durchgang, als Schluessel fuer `t(key, vars)` - uebersetzt wird beim
 * Anzeigen. Über das Ziel hinaus wird weitergezählt.
 */
export function runMessage(count: number, goal = RUN_GOAL): { key: string; vars: { count: number; goal: number } } {
  const vars = { count, goal };
  if (count === goal) return { key: 'scripts.runs.goalReached', vars };
  if (count > goal) return { key: 'scripts.runs.beyondGoal', vars };
  return { key: 'scripts.runs.progress', vars };
}

/**
 * War ein gesprochener Lauf ein ganzer Durchgang?
 *
 * Die Sprechübung wertet bei jedem Anhalten aus, auch mittendrin, und man kann
 * per Klick auf ein Wort in der Mitte beginnen. Ein Durchgang ist es nur, wenn
 * der Lauf beim ersten Wort begann, beim letzten ankam - und dort keine
 * Verzweigung mehr offen ist, der Weg durch den Gesprächsbaum also zu Ende ist.
 */
export function isFullSpokenRun(input: {
  startCursor: number;
  cursor: number;
  totalWords: number;
  openBranches: number;
}): boolean {
  return (
    input.totalWords > 0 &&
    input.startCursor === 0 &&
    input.cursor >= input.totalWords &&
    input.openBranches === 0
  );
}
