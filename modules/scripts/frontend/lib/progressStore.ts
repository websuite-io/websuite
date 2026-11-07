import { db } from '#core/api/db.ts';
import type { LearningMode, LearningProgress, PracticeChannel } from '#modules/scripts/frontend/types.ts';
import { calculateNewScoreWithPenalties, type ErrorPenalties, type WordError } from './errorDetection';
import { advanceCueLevel, clampCueLevel, easeCueLevel } from './cueLevels';
import { nextReview, weakestScore } from './review';

/**
 * One place where a practice run is written down.
 *
 * Three pages produce runs - typing, speaking, and the chain - and each of
 * them has to touch the score, the cue level, the appointment and the attempt
 * log in the same way. Keeping that here is what stops the three from drifting
 * apart, which is how the spoken exercise ended up scoring nothing at all.
 *
 * A visit to a passage writes at most two rows: a miss the first time it goes
 * wrong, and a hit when it finally comes out whole. The appointment is set
 * only by the hit, so a passage that is abandoned halfway keeps the one it
 * had rather than being pushed into the future for a run that never finished.
 */

const FIELD: Record<PracticeChannel, 'reliability_score' | 'speech_score'> = {
  typed: 'reliability_score',
  spoken: 'speech_score'
};

export function scoreOf(
  progress: Pick<LearningProgress, 'reliability_score' | 'speech_score'> | null,
  channel: PracticeChannel
): number {
  if (!progress) return 0;
  return Number(progress[FIELD[channel]] ?? 0) || 0;
}

export async function loadProgress(
  userId: string,
  sectionId: string
): Promise<LearningProgress | null> {
  const { data, error } = await db
    .from('learning_progress')
    .select('*')
    .eq('user_id', userId)
    .eq('section_id', sectionId)
    .maybeSingle();

  if (error) {
    console.error('[progressStore] loading progress failed:', error);
    return null;
  }
  return normalize(data);
}

/** Every passage of a script at once - the overview and the due queue need
 *  the whole set, and one request per passage would be absurd. */
export async function loadProgressMap(
  userId: string,
  sectionIds: string[]
): Promise<Map<string, LearningProgress>> {
  const map = new Map<string, LearningProgress>();
  if (sectionIds.length === 0) return map;

  const { data, error } = await db
    .from('learning_progress')
    .select('*')
    .eq('user_id', userId);

  if (error) {
    console.error('[progressStore] loading progress failed:', error);
    return map;
  }

  const wanted = new Set(sectionIds);
  for (const row of data ?? []) {
    const progress = normalize(row);
    if (progress && wanted.has(progress.section_id)) map.set(progress.section_id, progress);
  }
  return map;
}

/** The local client hands numbers back as they were stored; older rows may
 *  carry strings from the Supabase days, and none of them have the new
 *  fields. Everything downstream may then assume plain numbers. */
function normalize(row: any): LearningProgress | null {
  if (!row) return null;
  return {
    ...row,
    reliability_score: Number(row.reliability_score ?? 0) || 0,
    speech_score: Number(row.speech_score ?? 0) || 0,
    clean_streak: Number(row.clean_streak ?? 0) || 0,
    cue_level: (Number(row.cue_level ?? 1) || 1) as LearningMode,
    interval_min: Number(row.interval_min ?? 0) || 0,
    lapses: Number(row.lapses ?? 0) || 0
  };
}

async function write(
  userId: string,
  sectionId: string,
  patch: Partial<LearningProgress>
): Promise<void> {
  const { data: existing } = await db
    .from('learning_progress')
    .select('id')
    .eq('user_id', userId)
    .eq('section_id', sectionId)
    .maybeSingle();

  const row = { ...patch, last_practiced: new Date().toISOString() };

  if (existing) {
    await db.from('learning_progress').update(row).eq('id', existing.id);
  } else {
    await db
      .from('learning_progress')
      .insert({ user_id: userId, section_id: sectionId, reliability_score: 0, ...row });
  }
}

/**
 * Every check, right or wrong.
 *
 * Until now only flawless runs were logged, which made the attempt table
 * useless for the one question it could answer: which words keep going wrong.
 */
async function logAttempt(input: {
  userId: string;
  sectionId: string;
  mode: LearningMode;
  channel: PracticeChannel;
  text: string;
  errorCount: number;
  scriptVersion: string;
}): Promise<void> {
  const { error } = await db.from('practice_attempts').insert({
    user_id: input.userId,
    section_id: input.sectionId,
    mode: input.mode,
    channel: input.channel,
    error_count: input.errorCount,
    typed_text: input.text,
    script_version: input.scriptVersion
  });

  // A lost attempt costs a line of statistics, never the run in progress.
  if (error) console.error('[progressStore] logging the attempt failed:', error);
}

export interface RunInput {
  userId: string;
  sectionId: string;
  channel: PracticeChannel;
  mode: LearningMode;
  /** What was typed or recognised, kept for the mistake statistics. */
  text: string;
  /**
   * Die Fassung des Skripts in diesem Moment (`script.current_version`).
   *
   * Pflicht und nicht optional: `current_version` wandert mit jedem Import
   * weiter, und ein Versuch, der ohne sie geschrieben wird, ist später nicht mehr
   * zuzuordnen. Als Pflichtfeld meldet der Typprüfer jede Seite, die sie vergisst.
   */
  scriptVersion: string;
  penalties: ErrorPenalties;
  current: LearningProgress | null;
}

/**
 * The passage came out wrong. The score drops, and a cue comes back - failing
 * with too little on screen teaches nothing. No appointment is set here; that
 * waits until the passage is whole.
 */
export async function recordMiss(
  input: RunInput & { errors: WordError[] }
): Promise<LearningProgress | null> {
  const before = scoreOf(input.current, input.channel);
  const { newScore } = calculateNewScoreWithPenalties(before, input.errors, input.penalties);
  const cueLevel = easeCueLevel(input.current?.cue_level);

  await logAttempt({ ...input, errorCount: input.errors.length });
  await write(input.userId, input.sectionId, {
    [FIELD[input.channel]]: newScore,
    cue_level: cueLevel,
    clean_streak: 0
  } as Partial<LearningProgress>);

  return loadProgress(input.userId, input.sectionId);
}

/**
 * A further attempt in the same visit. The score has already been docked once
 * - a passage should not get cheaper to fail the more often it is tried - but
 * the attempt is still worth logging: which words go wrong on the second and
 * third try is exactly what the mistake statistics are about.
 */
export async function recordRetry(
  input: RunInput & { errors: WordError[] }
): Promise<void> {
  await logAttempt({ ...input, errorCount: input.errors.length });
}

/**
 * The passage came out whole. The score rises, and the next appointment is
 * set from the ladder.
 *
 * `cleanVisit` is false when it took a retry to get here. The score is still
 * rewarded - that is the existing economy - but the streak is not, because
 * the criterion is two clean runs in a row and a corrected run is not one.
 */
export async function recordHit(
  input: RunInput & { cleanVisit: boolean }
): Promise<LearningProgress | null> {
  const before = scoreOf(input.current, input.channel);
  const { newScore } = calculateNewScoreWithPenalties(before, [], input.penalties);

  const after = {
    reliability_score: input.current?.reliability_score ?? 0,
    speech_score: input.current?.speech_score ?? 0,
    [FIELD[input.channel]]: newScore
  };

  const review = nextReview(
    {
      score: weakestScore(after),
      intervalMin: input.current?.interval_min,
      cleanStreak: input.current?.clean_streak,
      lapses: input.current?.lapses
    },
    !input.cleanVisit
  );

  const cueLevel = review.advanced
    ? advanceCueLevel(input.current?.cue_level, newScore)
    : clampCueLevel(input.current?.cue_level, newScore);

  await logAttempt({ ...input, errorCount: 0 });
  await write(input.userId, input.sectionId, {
    [FIELD[input.channel]]: newScore,
    cue_level: cueLevel,
    clean_streak: review.cleanStreak,
    lapses: review.lapses,
    interval_min: review.intervalMin,
    due_at: review.dueAt
  } as Partial<LearningProgress>);

  return loadProgress(input.userId, input.sectionId);
}
