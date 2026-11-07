import { t } from '#core/i18n/i18n.svelte.ts';
import { writable } from 'svelte/store';
import { toast } from 'svelte-sonner';
import { db } from '#core/api/db.ts';
import { runMessage, type RunChannel } from './scriptRuns';

/**
 * Der Zählerstand je Skript, geteilt zwischen dem Kopf der Skriptseite und den
 * Übungen: endet ein Durchgang, springt die Zahl im Kopf sofort mit.
 */
export const runCounts = writable<Record<string, number>>({});

function setCount(scriptId: string, count: number): void {
  runCounts.update((all) => ({ ...all, [scriptId]: count }));
}

/** Wie oft dieses Skript schon ganz durchgegangen wurde. */
export async function loadRunCount(userId: string, scriptId: string): Promise<number> {
  const { data, error } = await db
    .from('script_runs')
    .select('id')
    .eq('user_id', userId)
    .eq('script_id', scriptId);
  if (error) {
    console.error('[scriptRuns] Laden fehlgeschlagen:', error);
    return 0;
  }
  const count = (data ?? []).length;
  setCount(scriptId, count);
  return count;
}

/**
 * Einen vollständigen Durchgang festhalten und den neuen Stand melden.
 *
 * Gezählt wird danach aus der Datenbank, nicht hochgezählt: so stimmt die Zahl
 * auch, wenn in einem zweiten Fenster derselbe Skript geübt wurde. Ein
 * gescheitertes Schreiben kostet einen Strich im Zähler, nie die Übung.
 */
export async function recordScriptRun(input: {
  userId: string;
  scriptId: string;
  channel: RunChannel;
  scriptVersion: string;
  /** Der gegangene Weg, nur aus der Gesprächsübung - siehe `variants.ts`. */
  variant?: string;
  /** Ohne Meldung - für eine Seite, die den Stand selbst zeigt. */
  quiet?: boolean;
}): Promise<number | null> {
  const { error } = await db.from('script_runs').insert({
    user_id: input.userId,
    script_id: input.scriptId,
    channel: input.channel,
    script_version: input.scriptVersion,
    variant: input.variant ?? ''
  });
  if (error) {
    console.error('[scriptRuns] Durchgang nicht gespeichert:', error);
    return null;
  }
  const count = await loadRunCount(input.userId, input.scriptId);
  if (!input.quiet) {
    const message = runMessage(count);
    toast.success(t(message.key, message.vars));
  }
  return count;
}

/** Die Durchgänge der Gesprächsübung mit ihrer Variante - für „x von y Varianten geübt". */
export async function loadVariantRuns(
  userId: string,
  scriptId: string
): Promise<{ variant: string; completed_at: string }[]> {
  const { data, error } = await db
    .from('script_runs')
    .select('variant, completed_at')
    .eq('user_id', userId)
    .eq('script_id', scriptId)
    .eq('channel', 'talk');
  if (error) {
    console.error('[scriptRuns] Varianten nicht geladen:', error);
    return [];
  }
  return (data ?? []) as { variant: string; completed_at: string }[];
}
