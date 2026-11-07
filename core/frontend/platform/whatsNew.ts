/**
 * „Was ist neu“ ohne Markup: welche Neuerungen ein Konto noch nicht gesehen hat.
 *
 * Die Neuerungen stehen auf den Versionsseiten der Roadmap („## Neu in dieser Version“);
 * der Doku-Bau sammelt sie nach `/docs/neu.json` (`core/tools/mkdocs_hooks.py`):
 * `{ teil: { version: { items, page } } }`, `teil` = `core` oder der Name eines Moduls.
 * Gesehen ist je Teil die Version, die beim letzten „Gesehen“ lief.
 */

export type ChangeKind = 'new' | 'changed' | 'fixed' | 'security';

export interface ChangeItem {
  kind: ChangeKind;
  text: string;
  /** `backend`: nur für Entwickler und Betrieb - steht auf der Versionsseite unter „### Backend“. */
  area?: 'backend';
}

export type Changes = Record<string, Record<string, { items: ChangeItem[]; page: string }>>;

export interface PendingChange {
  part: string;
  version: string;
  items: ChangeItem[];
  page: string;
}

/** `0.4` und `0.4.0` sind gleich; fehlende Stellen zählen als 0. */
export function compareVersions(a: string, b: string): number {
  const pa = a.split('.').map((n) => Number.parseInt(n, 10) || 0);
  const pb = b.split('.').map((n) => Number.parseInt(n, 10) || 0);
  for (let i = 0; i < Math.max(pa.length, pb.length); i++) {
    const d = (pa[i] ?? 0) - (pb[i] ?? 0);
    if (d) return d;
  }
  return 0;
}

/**
 * Was zwischen „gesehen“ (ausschliesslich) und „läuft“ (einschliesslich) neu ist - je Teil,
 * neueste Version zuerst. Ein Teil, den das Konto noch nie gesehen hat, bringt nichts:
 * wer ein Modul neu bekommt, braucht keine Liste seiner Geschichte.
 */
export function pendingChanges(changes: Changes, running: Record<string, string>, seen: Record<string, string>): PendingChange[] {
  const pending: PendingChange[] = [];
  for (const [part, versions] of Object.entries(changes)) {
    const now = running[part];
    const last = seen[part];
    if (!now || !last) continue;
    for (const [version, entry] of Object.entries(versions)) {
      if (compareVersions(version, last) > 0 && compareVersions(version, now) <= 0) {
        pending.push({ part, version, items: entry.items, page: entry.page });
      }
    }
  }
  return pending.sort((a, b) => (a.part === b.part ? compareVersions(b.version, a.version) : a.part === 'core' ? -1 : b.part === 'core' ? 1 : a.part.localeCompare(b.part)));
}

/** Die jeweils neueste Version je Teil, die läuft - für „Was ist neu“ unter Einstellungen → Über. */
export function latestChanges(changes: Changes, running: Record<string, string>): PendingChange[] {
  const latest: PendingChange[] = [];
  for (const [part, versions] of Object.entries(changes)) {
    const now = running[part];
    if (!now) continue;
    const candidates = Object.keys(versions).filter((v) => compareVersions(v, now) <= 0).sort(compareVersions);
    const version = candidates.at(-1);
    if (version) latest.push({ part, version, items: versions[version].items, page: versions[version].page });
  }
  return latest.sort((a, b) => (a.part === 'core' ? -1 : b.part === 'core' ? 1 : a.part.localeCompare(b.part)));
}

/**
 * Eine Zeile mit kurzer Überschrift: `**Fragen im Portal:** Ein Chat unten rechts …` - der fette
 * Anfang ist die Überschrift, der Rest die Erklärung. Ohne fetten Anfang bleibt die Überschrift leer.
 * Weitere `**` im Text fallen weg (der Text ist kein Markdown mehr).
 */
export function splitTitle(text: string): { title: string; text: string } {
  const match = /^\*\*(.+?)\*\*\s*[:–—-]?\s*(.*)$/s.exec(text.trim());
  if (!match) return { title: '', text: text.replaceAll('**', '').trim() };
  return { title: match[1].replace(/[:.]\s*$/, '').trim(), text: match[2].replaceAll('**', '').trim() };
}

/** Die Zeilen für alle und die nur fürs Backend, je in der Reihenfolge der Seite. */
export function splitArea(items: ChangeItem[]): { main: ChangeItem[]; backend: ChangeItem[] } {
  return { main: items.filter((i) => i.area !== 'backend'), backend: items.filter((i) => i.area === 'backend') };
}
