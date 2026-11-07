/**
 * The four stages a section moves through. The thresholds mirror the learning
 * modes: below 6 the full text is shown, from 6 only the first words, from 11
 * nothing, and 15 is the top score.
 */
export type ProgressLevel = 'new' | 'started' | 'advanced' | 'mastered';

export const MAX_SCORE = 15;

export interface LevelCounts {
  new: number;
  started: number;
  advanced: number;
  mastered: number;
}

export interface ScriptProgress {
  counts: LevelCounts;
  total: number;
  /** 0-100, from the summed scores - so every practice run moves it, not only
   *  the moment a section reaches the top. */
  percent: number;
}

export function levelFor(score: number): ProgressLevel {
  if (score >= MAX_SCORE) return 'mastered';
  if (score >= 11) return 'advanced';
  if (score >= 6) return 'started';
  return 'new';
}

/** Schlüssel für `t()` - die Stufen in der Sprache der Oberfläche. */
export const LEVEL_LABELS: Record<ProgressLevel, string> = {
  new: 'scripts.level.new',
  started: 'scripts.level.started',
  advanced: 'scripts.level.advanced',
  mastered: 'scripts.level.mastered'
};

/**
 * Welche Bedeutung eine Stufe trägt - und damit, welche Token-Familie sie
 * einfärbt.
 *
 * Nur der Name der Familie, keine Klassen: sonst stünde das Aussehen wieder
 * in einer Hilfsdatei statt im Design. Wer die Farben ändern will, ändert
 * `app.css`; wer die Bedeutung ändern will, ändert diese Zuordnung.
 */
export type LevelTone = 'destructive' | 'warning' | 'info' | 'success';

export const LEVEL_TONE: Record<ProgressLevel, LevelTone> = {
  new: 'destructive',
  started: 'warning',
  advanced: 'info',
  mastered: 'success'
};

/** Stages in the order they are reached - the meter stacks them this way. */
export const FILLED_LEVELS: ProgressLevel[] = ['started', 'advanced', 'mastered'];

/**
 * Both sides of a passage: being able to type it and being able to say it.
 *
 * They are counted together because a script is learnt when it can be spoken,
 * and a passage that types perfectly but has never been said out loud is half
 * done - which is exactly what the old single score hid.
 */
export interface SectionScores {
  typed: number;
  spoken: number;
}

const clamp = (score: number) => Math.max(0, Math.min(score || 0, MAX_SCORE));

export function summarizeProgress(scores: SectionScores[]): ScriptProgress {
  const counts: LevelCounts = { new: 0, started: 0, advanced: 0, mastered: 0 };
  let sum = 0;

  for (const score of scores) {
    const typed = clamp(score.typed);
    const spoken = clamp(score.spoken);
    sum += typed + spoken;
    // A passage is only as far along as its weaker side.
    counts[levelFor(Math.min(typed, spoken))]++;
  }

  const total = scores.length;
  return {
    counts,
    total,
    percent: total > 0 ? Math.round((sum / (total * 2 * MAX_SCORE)) * 100) : 0
  };
}

/** True once both sides of every passage are at the top. */
export function isMastered(scores: SectionScores[]): boolean {
  return (
    scores.length > 0 &&
    scores.every((score) => clamp(score.typed) >= MAX_SCORE && clamp(score.spoken) >= MAX_SCORE)
  );
}
