import type { DashboardState, Placement } from './layout';

/**
 * Alte Link-Kacheln übernehmen (docs/roadmap/v1-3-1/links.md, entschieden am 24.10.2026): eine
 * Kachel `dashboard.link` mit eigener Webadresse wird zu einem Link in der Datenbank (eigener des
 * Kontos) und an derselben Stelle zu einer App-Kachel, die auf ihn zeigt. Interne Pfade
 * (`/settings`) sind keine Webseiten und bleiben, wie sie sind.
 *
 * `create` legt den Link an und gibt seine Kennung (`link.<id>`) zurück; `known` sind die Links,
 * die es schon gibt (Adresse → Kennung) - eine halb gelaufene Übernahme legt nichts doppelt an.
 * Gibt `null` zurück, wenn es nichts zu tun gab.
 */
export async function adoptLinks(
  state: DashboardState,
  create: (link: { label: string; url: string; description: string }) => Promise<string>,
  known: Map<string, string> = new Map()
): Promise<DashboardState | null> {
  const ids = new Map(known);
  let changed = false;

  async function adopt(widget: Placement): Promise<Placement> {
    const url = typeof widget.config?.url === 'string' ? widget.config.url.trim() : '';
    if (widget.type !== 'dashboard.link' || !/^https?:\/\//i.test(url)) return widget;
    let id = ids.get(url);
    if (!id) {
      const title = typeof widget.config?.title === 'string' ? widget.config.title : '';
      const description = typeof widget.config?.description === 'string' ? widget.config.description : '';
      id = await create({ label: title, url, description });
      ids.set(url, id);
    }
    changed = true;
    return { id: widget.id, type: 'dashboard.app', w: widget.w, h: widget.h, config: { app: id } };
  }

  const boards = [];
  for (const board of state.boards) {
    const widgets = [];
    for (const widget of board.widgets) widgets.push(await adopt(widget));
    boards.push({ ...board, widgets });
  }
  return changed ? { ...state, boards } : null;
}
