/** Kategorien (Ticket 0.6) - der Schlüssel aus dem Namen, wie der Server ihn annimmt (`a-z0-9_-`). */

const UMLAUTS: Record<string, string> = { ä: 'ae', ö: 'oe', ü: 'ue', ß: 'ss' };

export function categoryKey(label: string, taken: Set<string> = new Set()): string {
  const base =
    label
      .toLowerCase()
      .replace(/[äöüß]/g, (c) => UMLAUTS[c])
      .normalize('NFKD')
      .replace(/[^a-z0-9]+/g, '-')
      .replace(/^-+|-+$/g, '')
      .slice(0, 50) || 'kategorie';
  let key = base;
  for (let n = 2; taken.has(key); n++) key = `${base}-${n}`;
  return key;
}
