/** Was eine Adresse in der Kopfzeile ist - getrennt vom Zustand, damit es ohne Svelte testbar ist. */

export function tabKey(pathname: string, activeModule: string | null): 'dashboard' | string | null {
  if (pathname === '/' || pathname === '/dashboard' || pathname.startsWith('/dashboard/')) return 'dashboard';
  if (pathname === '/settings' || pathname.startsWith('/settings/')) return 'settings';
  // Die eigenen Tabellen (Core 1.3.4) - eine App des Core, kein Modul.
  if (pathname === '/daten' || pathname.startsWith('/daten/')) return 'daten';
  return activeModule;
}

/** Die gemerkte Vollbild-App aus dem Speicher des Tabs - nur mit einem Pfad der App. */
export function restoreAppTab(raw: unknown): { key: string; href: string } | null {
  if (!raw || typeof raw !== 'object') return null;
  const r = raw as Record<string, unknown>;
  if (typeof r.key !== 'string' || !r.key || r.key === 'dashboard') return null;
  if (typeof r.href !== 'string' || !r.href.startsWith('/') || r.href.startsWith('//') || r.href.startsWith('/\\')) return null;
  return { key: r.key, href: r.href };
}
