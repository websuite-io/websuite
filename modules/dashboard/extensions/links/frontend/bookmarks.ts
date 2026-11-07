import { safeWebUrl } from '#core/design/safeHref.ts';

/**
 * Lesezeichen - Gruppen mit Überschrift und Links, gespeichert in den Einstellungen des Widgets
 * (`groups`). Was dort steht, kann auch aus einer YAML- oder Glance-Datei kommen: darum wird es
 * hier geprüft und nicht einfach geglaubt.
 */
export interface BookmarkLink {
  title: string;
  url: string;
}

export interface BookmarkGroup {
  title: string;
  links: BookmarkLink[];
}

export interface BookmarksConfig extends Record<string, unknown> {
  groups: BookmarkGroup[];
}

const text = (value: unknown, max: number) => (typeof value === 'string' ? value.trim().slice(0, max) : '');

/** Gruppen aus den Einstellungen - Fremdes fällt weg, Adressen bleiben, wie sie eingetragen sind. */
export function normalizeGroups(value: unknown): BookmarkGroup[] {
  if (!Array.isArray(value)) return [];
  return value.slice(0, 50).map((group) => {
    const g = (group ?? {}) as Record<string, unknown>;
    const links = Array.isArray(g.links) ? g.links : [];
    return {
      title: text(g.title, 80),
      links: links.slice(0, 100).map((link) => {
        const l = (link ?? {}) as Record<string, unknown>;
        return { title: text(l.title, 80), url: text(l.url, 2000) };
      })
    };
  });
}

/** Der Name eines Links: sein Titel, sonst der Host der Adresse. */
export function linkLabel(link: BookmarkLink): string {
  if (link.title) return link.title;
  const href = safeWebUrl(link.url);
  return href ? new URL(href).hostname.replace(/^www\./, '') : link.url;
}

/** Ein Eintrag an eine andere Stelle - außerhalb der Liste bleibt alles, wie es ist. */
export function move<T>(list: T[], from: number, to: number): T[] {
  if (from < 0 || from >= list.length || to < 0 || to >= list.length || from === to) return list;
  const out = [...list];
  const [item] = out.splice(from, 1);
  out.splice(to, 0, item);
  return out;
}

/** Nur Gruppen mit Inhalt und Links mit gültiger Adresse - so wird gespeichert. */
export function cleanGroups(groups: BookmarkGroup[]): BookmarkGroup[] {
  return groups
    .map((g) => ({ title: g.title.trim(), links: g.links.filter((l) => safeWebUrl(l.url)).map((l) => ({ title: l.title.trim(), url: l.url.trim() })) }))
    .filter((g) => g.title || g.links.length);
}
