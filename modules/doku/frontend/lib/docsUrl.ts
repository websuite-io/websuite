/**
 * Adressen der Doku im iFrame. `?seite=module/crm/` aus einem Verweis der Apps wird zu
 * `/docs/module/crm/` - aber nur innerhalb der Doku: ein `..`, das aus `/docs/` herausführt,
 * oder eine Adresse mit Schema öffnet die Startseite der Doku statt einer anderen Seite der App.
 */
export const DOCS_ROOT = '/docs/';

export function docsStart(seite: string | null | undefined): string {
  const raw = String(seite ?? '').trim();
  const cut = raw.search(/[?#]/);
  const path = (cut < 0 ? raw : raw.slice(0, cut)).replace(/\\/g, '/').replace(/^\/+/, '');
  const rest = cut < 0 ? '' : raw.slice(cut);
  if (/^[a-z][a-z0-9+.-]*:/i.test(path)) return DOCS_ROOT;
  const segments = path.split('/');
  if (segments.some((s) => s === '..' || decodeSafe(s) === '..')) return DOCS_ROOT;
  return DOCS_ROOT + segments.filter((s) => s !== '.').join('/') + rest;
}

/** „In neuem Tab öffnen“: die Seite, auf der man im iFrame ist - nur wenn sie zur Doku gehört. */
export function tabHref(current: string | null | undefined, start: string): string {
  return current && current.startsWith(DOCS_ROOT) ? current : start;
}

function decodeSafe(segment: string): string {
  try {
    return decodeURIComponent(segment);
  } catch {
    return segment;
  }
}
