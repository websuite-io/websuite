import type { LearningProgress, ScriptSection } from '#modules/scripts/frontend/types.ts';
import { leadingPath, type ScriptTree } from './scriptTree';
import { textToType } from './scriptMarkup';

/**
 * Reciting the chain.
 *
 * Passages are learnt one at a time and the whole script was only ever asked
 * for once, right at the end. Between the two there was nothing - and the
 * step from "I know every passage" to "I can say the whole thing" is exactly
 * where a script falls apart, because the joins were never practised.
 *
 * So the chain grows with the passages: secure A and recite A; secure B and
 * recite A+B; secure C and recite A+B+C. Each run is one passage longer than
 * the last, and the join that was just added is the only new thing in it.
 */

/** A passage counts as secure enough to be chained from this score. */
export const SECURE_SCORE = 11;

export interface ChainState {
  /** The passages the next run covers. */
  path: ScriptSection[];
  /** How many passages have already been recited in one go. */
  done: number;
  /** How many leading passages are secure enough to be asked for. */
  reach: number;
  /** Nothing to recite yet - not one passage is secure. */
  locked: boolean;
  /** This run would cover the whole script. */
  complete: boolean;
}

/**
 * How far the chain reaches: the leading passages that are secure, counted
 * from the start. A gap stops the count - a chain with a hole in it is not a
 * chain, and asking for it would only teach the hole.
 */
export function chainReach(
  path: ScriptSection[],
  progress: Map<string, LearningProgress>
): number {
  let reach = 0;
  for (const section of path) {
    const score = progress.get(section.id)?.reliability_score ?? 0;
    if (score < SECURE_SCORE) break;
    reach++;
  }
  return reach;
}

export function chainState(
  tree: ScriptTree,
  progress: Map<string, LearningProgress>,
  chainProgress: number,
  totalSections: number
): ChainState {
  const full = leadingPath(tree, totalSections);
  const reach = chainReach(full, progress);
  const done = Math.max(0, Math.min(chainProgress, reach));

  // One more than has been managed so far, but never more than is secure.
  const length = Math.min(Math.max(done + 1, 1), reach);
  const path = full.slice(0, length);

  return {
    path,
    done,
    reach,
    locked: reach === 0,
    complete: length > 0 && length >= full.length && full.length === totalSections
  };
}

/** The text of a chain run, joined the way the passages follow each other. */
export function chainText(path: ScriptSection[]): string {
  return path
    .map((section) => textToType(section.section_text))
    .filter((text) => text.length > 0)
    .join(' ');
}
