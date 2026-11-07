/**
 * Ob die Seitenleisten eingeklappt sind - eine Einstellung für alle: die
 * Einstellungen und jede App mit `AppSidebarLayout`. Eingeklappt bleiben nur die
 * Symbole, der Inhalt bekommt den Platz.
 *
 * Gemerkt im Browser (`localStorage`), denn es hängt am Bildschirm, nicht am
 * Konto. Ohne Speicher (privates Fenster) gilt es eben für diese Sitzung.
 */

const KEY = 'modulstack:sidebar-collapsed';

function read(): boolean {
  try {
    return localStorage.getItem(KEY) === '1';
  } catch {
    return false;
  }
}

export const sidebar = $state({
  collapsed: typeof localStorage === 'undefined' ? false : read(),
  /**
   * Ab welcher Breite gerade eine Leiste am Rand steht (`EdgeSidebar`) - oder `null`. Die Hülle
   * rückt den Lizenzhinweis dann daneben, sonst läge er unter der festen Leiste.
   */
  edge: null as 'md' | 'lg' | null
});

export function toggleSidebar(): void {
  sidebar.collapsed = !sidebar.collapsed;
  try {
    localStorage.setItem(KEY, sidebar.collapsed ? '1' : '0');
  } catch {
    /* nur für diese Sitzung */
  }
}
