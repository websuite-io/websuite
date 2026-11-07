import type { Script } from '../types';

/**
 * Suche in der Liste (1.0): Titel, Beschreibung und Tags hier im Browser, der Text der Abschnitte am
 * Server (`q=` über `script_sections`). Ohne Groß/Klein und ohne Leerraum an den Rändern.
 */
export function normalizeQuery(text: string): string {
  return text.trim().toLowerCase();
}

export function matchesSearch(script: Pick<Script, 'title' | 'description' | 'tags'>, needle: string): boolean {
  if (!needle) return true;
  const haystack = [script.title, script.description ?? '', ...(script.tags ?? [])].join('\n').toLowerCase();
  return haystack.includes(needle);
}
