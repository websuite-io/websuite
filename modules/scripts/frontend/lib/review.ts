import type { LearningProgress, PracticeChannel } from '#modules/scripts/frontend/types.ts';
import { MAX_SCORE, levelFor, type ProgressLevel } from './progressLevels';

/**
 * When a passage is worth practising again.
 *
 * The ladder starts inside the day. The first hours after learning something
 * are where most of it is lost, so a smallest interval of one day would throw
 * away the three repetitions that matter most - right away, after twenty
 * minutes, after a few hours. Only then does it stretch into days.
 *
 * The rung is not climbed by a single clean run. A passage moves on after two
 * clean runs in a row: one correct recall can be luck, and the cue level that
 * follows from it would then drop too early. Practising to a criterion and
 * only then spacing the next attempt is what makes repetition stick.
 */

/** Minutes until the next review, per rung. */
export const LADDER_MIN = [0, 20, 180, 1440, 4320, 10080, 30240];

export const CLEAN_RUNS_TO_ADVANCE = 2;

/**
 * Where a slip drops the passage back to. Not to the very bottom: it has to
 * come back soon, but a mistake on a three-week passage does not mean it is
 * unknown again.
 */
const LAPSE_RUNG = 1;

/**
 * How far up the ladder a passage may climb at all, by how well it is known.
 * Without this an unknown passage that happened to go well twice would
 * disappear for three weeks.
 */
const MAX_RUNG: Record<ProgressLevel, number> = {
  new: 3,        // at most one day
  started: 3,
  advanced: 5,   // at most a week
  mastered: LADDER_MIN.length - 1
};

export interface ReviewState {
  /** The weaker of the two scores - a passage is only as safe as its weak side. */
  score: number;
  intervalMin?: number;
  cleanStreak?: number;
  lapses?: number;
}

export interface ReviewOutcome {
  intervalMin: number;
  dueAt: string;
  cleanStreak: number;
  lapses: number;
  /** The criterion was just met, so the cue level may move on. */
  advanced: boolean;
}

function rungOf(intervalMin: number | undefined): number {
  if (!intervalMin) return 0;
  const index = LADDER_MIN.indexOf(intervalMin);
  if (index !== -1) return index;

  // An interval that is not on the ladder (an older row, or a ladder that has
  // since been changed) is placed on the highest rung it reaches.
  let rung = 0;
  for (let i = 0; i < LADDER_MIN.length; i++) {
    if (LADDER_MIN[i] <= intervalMin) rung = i;
  }
  return rung;
}

function at(now: Date, minutes: number): string {
  return new Date(now.getTime() + minutes * 60_000).toISOString();
}

/**
 * The next appointment after one run.
 *
 * While the criterion is not met the passage stays due now - that is the
 * drilling inside the session. The ladder only applies once it is met.
 */
export function nextReview(
  state: ReviewState,
  hadErrors: boolean,
  now: Date = new Date()
): ReviewOutcome {
  const lapses = state.lapses ?? 0;
  const rung = rungOf(state.intervalMin);

  if (hadErrors) {
    return {
      intervalMin: LADDER_MIN[LAPSE_RUNG],
      dueAt: at(now, 0),
      cleanStreak: 0,
      lapses: lapses + 1,
      advanced: false
    };
  }

  const streak = (state.cleanStreak ?? 0) + 1;

  if (streak < CLEAN_RUNS_TO_ADVANCE) {
    return {
      intervalMin: LADDER_MIN[rung],
      dueAt: at(now, 0),
      cleanStreak: streak,
      lapses,
      advanced: false
    };
  }

  const nextRung = Math.min(rung + 1, MAX_RUNG[levelFor(state.score)]);
  return {
    intervalMin: LADDER_MIN[nextRung],
    dueAt: at(now, LADDER_MIN[nextRung]),
    cleanStreak: 0,
    lapses,
    advanced: true
  };
}

/** The score that decides how urgent a passage is - the weaker of the two. */
export function weakestScore(progress: Pick<LearningProgress, 'reliability_score' | 'speech_score'>): number {
  return Math.min(progress.reliability_score ?? 0, progress.speech_score ?? 0);
}

/** Which side is behind, and therefore what to practise next. */
export function nextChannel(
  progress: Pick<LearningProgress, 'reliability_score' | 'speech_score'>
): PracticeChannel {
  return (progress.reliability_score ?? 0) < MAX_SCORE ? 'typed' : 'spoken';
}

/** A row without an appointment has never been scheduled, so it is due. */
export function isDue(progress: Pick<LearningProgress, 'due_at'>, now: Date = new Date()): boolean {
  if (!progress.due_at) return true;
  const due = Date.parse(progress.due_at);
  return Number.isNaN(due) || due <= now.getTime();
}

/** Whole days a passage is past its appointment; 0 when it is not overdue. */
export function overdueDays(progress: Pick<LearningProgress, 'due_at'>, now: Date = new Date()): number {
  if (!progress.due_at) return 0;
  const due = Date.parse(progress.due_at);
  if (Number.isNaN(due)) return 0;
  return Math.max(0, Math.floor((now.getTime() - due) / 86_400_000));
}

/**
 * Rotates between groups while keeping each group's own order.
 *
 * A session should not work through one script and then the next: switching
 * between them forces the learner to tell them apart, which is most of what
 * makes a passage retrievable outside the run it was learnt in. Inside a
 * script the order stays, because for a linear script the order is the point.
 */
export function interleave<T>(groups: T[][]): T[] {
  const out: T[] = [];
  const longest = Math.max(0, ...groups.map((group) => group.length));

  for (let i = 0; i < longest; i++) {
    for (const group of groups) {
      if (i < group.length) out.push(group[i]);
    }
  }

  return out;
}

/**
 * Everything that is due, longest overdue first, so a session works off the
 * most urgent passages even when it is cut short.
 */
export function dueQueue<T extends Pick<LearningProgress, 'due_at'>>(
  rows: T[],
  now: Date = new Date()
): T[] {
  const key = (row: T) => {
    if (!row.due_at) return 0;
    const due = Date.parse(row.due_at);
    return Number.isNaN(due) ? 0 : due;
  };

  return rows.filter((row) => isDue(row, now)).sort((a, b) => key(a) - key(b));
}
