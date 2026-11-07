import { db } from '#core/api/db.ts';
import { recordLabel } from '#core/api/customFields.ts';

/**
 * Die Namen der Datensätze, auf die ein Verweis-Zusatzfeld zeigt - gesammelt nachgeladen und
 * gemerkt, damit eine Liste mit fünfzig Zeilen nicht fünfzig Anfragen stellt.
 */

const known = new Map<string, Map<string, string>>();
const pending = new Map<string, Promise<void>>();

function cacheOf(table: string): Map<string, string> {
  let cache = known.get(table);
  if (!cache) known.set(table, (cache = new Map()));
  return cache;
}

export function knownLabel(table: string, id: string): string | undefined {
  return known.get(table)?.get(id);
}

/** Die Namen zu diesen Kennungen laden - was schon bekannt ist, wird nicht noch einmal gefragt. */
export async function resolveLabels(table: string, columns: string[], ids: string[]): Promise<void> {
  const cache = cacheOf(table);
  const missing = [...new Set(ids.filter((id) => id && !cache.has(id)))];
  if (!missing.length) return;
  const key = `${table}:${missing.join(',')}`;
  if (!pending.has(key)) {
    pending.set(
      key,
      (async () => {
        const { data } = await db.from(table).select('*').in('id', missing).limit(missing.length);
        for (const row of (data ?? []) as Record<string, unknown>[]) cache.set(String(row.id), recordLabel(row, columns));
        // Was nicht kam, ist weg oder nicht sichtbar - nicht immer wieder fragen.
        for (const id of missing) if (!cache.has(id)) cache.set(id, '');
      })().finally(() => pending.delete(key))
    );
  }
  await pending.get(key);
}

/** Datensätze zum Auswählen - gesucht wie in der Liste (`q=`). */
export async function searchRecords(table: string, columns: string[], text: string): Promise<{ id: string; label: string }[]> {
  let query = db.from(table).select('*').limit(20);
  if (text.trim()) query = query.search(text.trim());
  else if (columns[0]) query = query.order(columns[0]);
  const { data, error } = await query;
  if (error) throw new Error(error.message);
  const cache = cacheOf(table);
  return ((data ?? []) as Record<string, unknown>[]).map((row) => {
    const label = recordLabel(row, columns);
    cache.set(String(row.id), label);
    return { id: String(row.id), label };
  });
}
