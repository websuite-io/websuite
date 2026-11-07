/**
 * Eine Adresse aus Daten, die in `href` oder `src` darf - oder `undefined`.
 *
 * Svelte escaped Text, aber nicht das Schema einer Adresse: `javascript:fetch(…)` in einem
 * CRM-Feld wäre sonst ein Link, der beim Klick Skript mit der Sitzung ausführt (Sicherheits-Review
 * 21.10.2026). Erlaubt sind `http(s)`, `mailto`, `tel` und eigene Pfade (`/…`, nicht `//…`).
 * Ohne Schema wird `https://` angenommen, wenn es wie eine Domain aussieht (`firma.de/kontakt`).
 */
const SCHEMES = new Set(['http:', 'https:', 'mailto:', 'tel:']);

/** Ein Ursprung, den es nicht gibt - nur, um zu sehen, ob ein Pfad auf ihm bleibt. */
const HERE = 'https://app.invalid';

/**
 * Ein Pfad dieser App (`/crm/lead/1`) - oder `undefined`. Die eine Prüfung für alle Stellen, an
 * denen ein Pfad aus Daten oder Speicher kommt (Links, Widgets, Fenster, Rücksprung).
 *
 * Nicht nur „beginnt mit `/`, nicht mit `//`“: Browser machen aus `/\evil.com`, `/\t/evil.com`
 * und `/\n/evil.com` eine fremde Adresse (Sicherheits-Review 25.10.2026). Darum ohne Backslash
 * und Steuerzeichen, und aufgelöst muss er auf dem eigenen Ursprung bleiben.
 */
export function appPath(value: unknown): string | undefined {
  if (typeof value !== 'string' || !value.startsWith('/') || value.startsWith('//')) return undefined;
  // eslint-disable-next-line no-control-regex
  if (/[\\\u0000-\u001f\u007f]/.test(value)) return undefined;
  try {
    return new URL(value, HERE).origin === HERE ? value : undefined;
  } catch {
    return undefined;
  }
}

export function safeHref(value: string | null | undefined): string | undefined {
  const raw = (value ?? '').trim();
  if (!raw) return undefined;
  if (raw.startsWith('/')) return appPath(raw);
  const withScheme = /^[a-z][a-z0-9+.-]*:/i.test(raw) ? raw : /^[\w.-]+\.[a-z]{2,}(\/|$|\?|#|:)/i.test(raw) ? `https://${raw}` : '';
  if (!withScheme) return undefined;
  try {
    const url = new URL(withScheme);
    return SCHEMES.has(url.protocol) ? url.href : undefined;
  } catch {
    return undefined;
  }
}

/**
 * Zeigt eine Webadresse auf den eigenen Ursprung (`origin`, im Browser `location.origin`)? Dann der
 * Pfad der App (`/crm?x=1#y`), sonst `undefined`. Eine eigene Seite gehört ins Fenster für Seiten,
 * nie in einen Rahmen mit `allow-scripts allow-same-origin` - der könnte seine Sandbox abstreifen.
 */
export function ownPath(value: string | null | undefined, origin: string): string | undefined {
  const href = safeWebUrl(value);
  if (!href) return undefined;
  try {
    const url = new URL(href);
    return url.origin === new URL(origin).origin ? appPath(`${url.pathname}${url.search}${url.hash}`) : undefined;
  } catch {
    return undefined;
  }
}

/** Nur `http(s)` - für Fenster (`<iframe src>`) und Apps, wo `mailto:` keinen Sinn hat. */
export function safeWebUrl(value: string | null | undefined): string | undefined {
  const href = safeHref(value);
  return href && /^https?:/i.test(href) ? href : undefined;
}
