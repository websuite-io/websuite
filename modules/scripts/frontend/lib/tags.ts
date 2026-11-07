/** Free-text tags a user puts on their own scripts. */

export const MAX_TAGS = 8;
export const MAX_TAG_LENGTH = 24;

/** Trims and collapses whitespace; the spelling the user chose is kept. */
export function normalizeTag(raw: string): string {
  return raw.replace(/\s+/g, ' ').trim().slice(0, MAX_TAG_LENGTH);
}

/**
 * Adds a tag unless it is already there. Duplicates are judged
 * case-insensitively so "Vertrieb" and "vertrieb" do not both appear, but the
 * first spelling wins rather than forcing everything to lower case.
 */
export function addTag(tags: string[], raw: string): string[] {
  const tag = normalizeTag(raw);
  if (!tag || tags.length >= MAX_TAGS) return tags;
  if (tags.some((t) => t.toLowerCase() === tag.toLowerCase())) return tags;
  return [...tags, tag];
}

export function removeTag(tags: string[], tag: string): string[] {
  return tags.filter((t) => t !== tag);
}

/** Every tag in use, sorted, with how many scripts carry it. */
export function collectTags(scripts: { tags?: string[] }[]): { tag: string; count: number }[] {
  const counts = new Map<string, { tag: string; count: number }>();

  for (const script of scripts) {
    for (const tag of script.tags ?? []) {
      const key = tag.toLowerCase();
      const entry = counts.get(key);
      if (entry) entry.count++;
      else counts.set(key, { tag, count: 1 });
    }
  }

  return [...counts.values()].sort((a, b) => a.tag.localeCompare(b.tag, 'de'));
}

/** True when the script carries every active tag (filters narrow, not widen). */
export function matchesTags(scriptTags: string[] | undefined, active: string[]): boolean {
  if (active.length === 0) return true;
  const own = (scriptTags ?? []).map((t) => t.toLowerCase());
  return active.every((tag) => own.includes(tag.toLowerCase()));
}
