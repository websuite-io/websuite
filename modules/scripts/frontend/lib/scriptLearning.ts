import { db } from '#core/api/db.ts';

/**
 * Der Stand eines Kontos am ganzen Skript (1.0): wie lang die Kette ist, ob gemeistert, ob die
 * Meisterprüfung bestanden ist. Stand bis 1.0 am Skript selbst; seit Skripte geteilt werden, lernt
 * jedes Konto selbst - also eine Zeile je Konto und Skript (`script_learning`).
 */
export interface ScriptLearning {
  chain_progress: number;
  mastery_achieved: boolean;
  master_practice_completed: boolean;
}

export const NO_LEARNING: ScriptLearning = {
  chain_progress: 0,
  mastery_achieved: false,
  master_practice_completed: false
};

function normalize(row: Record<string, unknown> | null | undefined): ScriptLearning {
  if (!row) return { ...NO_LEARNING };
  return {
    chain_progress: Number(row.chain_progress) || 0,
    mastery_achieved: row.mastery_achieved === true,
    master_practice_completed: row.master_practice_completed === true
  };
}

export async function loadLearning(scriptId: string): Promise<ScriptLearning> {
  const { data } = await db.from('script_learning').select('*').eq('script_id', scriptId).maybeSingle();
  return normalize(data);
}

/** Alle eigenen Zeilen auf einmal - für die Liste. */
export async function loadAllLearning(): Promise<Map<string, ScriptLearning>> {
  const { data } = await db.from('script_learning').select('*');
  return new Map((data ?? []).map((row: Record<string, unknown>) => [String(row.script_id), normalize(row)]));
}

export async function saveLearning(scriptId: string, patch: Partial<ScriptLearning>): Promise<void> {
  const { data: existing } = await db.from('script_learning').select('id').eq('script_id', scriptId).maybeSingle();
  if (existing) {
    await db.from('script_learning').update(patch).eq('id', existing.id);
  } else {
    await db.from('script_learning').insert({ script_id: scriptId, ...patch });
  }
}
