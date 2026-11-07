import { db } from '#core/api/db.ts';
import type { RuleResult, RuleSeries } from './deliveryRules';

/**
 * One completed run, reduced to the numeric value of each rule. Stored per
 * run rather than per recording, because a run is measured whether or not its
 * take was saved.
 */
export interface DeliveryRun {
  createdAt: string;
  values: Record<string, number>;
}

const VERSION = 1;
const HISTORY_LIMIT = 20;

export async function saveDeliveryRun(
  userId: string,
  scriptId: string,
  /** Die Fassung, in der vorgetragen wurde - `script.current_version`. */
  scriptVersion: string,
  rules: RuleResult[]
): Promise<void> {
  const values: Record<string, number> = {};
  for (const rule of rules) {
    if (typeof rule.metric === 'number' && Number.isFinite(rule.metric)) {
      values[rule.id] = Math.round(rule.metric * 100) / 100;
    }
  }
  if (Object.keys(values).length === 0) return;

  const { error } = await db
    .from('delivery_runs')
    .insert({
      user_id: userId,
      script_id: scriptId,
      script_version: scriptVersion,
      metrics: { v: VERSION, values }
    });

  // A missing trend must never break the run that was just finished.
  if (error) console.error('[deliveryRuns] insert failed:', error);
}

export async function loadDeliveryRuns(userId: string, scriptId: string): Promise<DeliveryRun[]> {
  const { data, error } = await db
    .from('delivery_runs')
    .select('created_at, metrics')
    .eq('user_id', userId)
    .eq('script_id', scriptId)
    .order('created_at', { ascending: false })
    .limit(HISTORY_LIMIT);

  if (error) {
    console.error('[deliveryRuns] load failed:', error);
    return [];
  }

  // Oldest first, so the trend reads left to right.
  return (data ?? [])
    .map((row) => ({
      createdAt: row.created_at as string,
      values: (row.metrics?.values ?? {}) as Record<string, number>
    }))
    .reverse();
}

/** Builds the trend curve for one rule out of the stored runs. */
export function trendSeries(
  runs: DeliveryRun[],
  ruleId: string,
  unit: string,
  band?: { from: number; to: number }
): RuleSeries | undefined {
  const points = runs
    .map((run, index) => ({ t: index + 1, v: run.values[ruleId] }))
    .filter((p): p is { t: number; v: number } => typeof p.v === 'number');

  return points.length >= 2 ? { unit, xKind: 'run', points, band } : undefined;
}
