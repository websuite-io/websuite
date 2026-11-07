import { db } from '#core/api/db.ts';
import { accessOf } from '#core/api/shares.ts';
import type { RegisteredWidget, WidgetMove } from '#core/shell/widgets.ts';
import { newId, parseState, type Board, type DashboardState, type Placement } from './layout';

/**
 * Vorlagen für Seiten (Dashboard 0.4) - Tabelle `dashboard_templates` in `/api/db`.
 *
 * Eine Vorlage ist eine Seite zum Weitergeben. Geteilt wird sie mit dem Baustein des Core
 * (`ShareDialog`, `/api/shares/dashboard_templates/<id>`); wer sie sieht, legt sich eine Kopie als
 * neue Seite an. `default_since` macht sie zur **Vorgabe** der freigegebenen Gruppen: Konten ohne
 * eigene Anordnung starten mit ihr. Setzen darf das nur, wer das Recht `dashboard.vorgabe` hat - der
 * Server prüft es (`write_rights`), die Oberfläche blendet den Schalter nur aus.
 */

export const TEMPLATE_TABLE = 'dashboard_templates';
export const DEFAULT_RIGHT = 'dashboard.vorgabe';

export interface BoardTemplate {
  id: string;
  name: string;
  description: string;
  widgets: Placement[];
  default_since: string | null;
  updated_at?: string;
  /** Vom Server bei teilbaren Tabellen: `owner` (oder fehlt) = eigene Vorlage. */
  share_level?: 'owner' | 'read' | 'write' | null;
  owner_name?: string;
}

function unwrap<T>(result: { data: T; error: { message: string } | null }): T {
  if (result.error) throw new Error(result.error.message);
  return result.data;
}

export async function listTemplates(): Promise<BoardTemplate[]> {
  return unwrap(await db.from(TEMPLATE_TABLE).select('*').order('name')) as BoardTemplate[];
}

export async function createTemplate(row: Pick<BoardTemplate, 'name' | 'description' | 'widgets'>): Promise<BoardTemplate> {
  return (unwrap(await db.from(TEMPLATE_TABLE).insert(row).select()) as BoardTemplate[])[0];
}

export async function updateTemplate(id: string, patch: Partial<BoardTemplate>): Promise<BoardTemplate> {
  return (unwrap(await db.from(TEMPLATE_TABLE).update(patch).eq('id', id).select()) as BoardTemplate[])[0];
}

export async function deleteTemplate(id: string): Promise<void> {
  unwrap(await db.from(TEMPLATE_TABLE).delete().eq('id', id));
}

// --- rein, ohne Server: prüfbar ------------------------------------------------------------------

/** Eine Seite als Vorlage: Widgets mit neuen Kennungen, ohne Verweis auf die Seite. */
export function templateFromBoard(board: Board, name = board.name, description = ''): Pick<BoardTemplate, 'name' | 'description' | 'widgets'> {
  return {
    name: name.trim().slice(0, 80),
    description: description.trim().slice(0, 200),
    // JSON statt `structuredClone`: die Seite kommt als Proxy aus `$state`, den `structuredClone` ablehnt.
    widgets: board.widgets.map((w) => ({ ...w, id: newId(), ...(w.config ? { config: JSON.parse(JSON.stringify(w.config)) } : {}) }))
  };
}

/** Eine Kopie der Vorlage als neue Seite - eigene Kennungen, damit zwei Kopien nicht kollidieren. */
export function boardFromTemplate(template: Pick<BoardTemplate, 'name' | 'widgets'>, available: RegisteredWidget[] = [], moves: WidgetMove[] = []): Board {
  const parsed = parseState({ version: 1, active: 'x', boards: [{ id: 'x', name: template.name, widgets: template.widgets ?? [] }] }, available, moves);
  const board = parsed.boards[0];
  return { id: newId('b'), name: template.name, widgets: board.widgets.map((w) => ({ ...w, id: newId() })) };
}

/** Die Vorgabe, die gilt: unter allen Vorlagen mit `default_since` die neueste. */
export function pickDefault(templates: BoardTemplate[]): BoardTemplate | null {
  let best: BoardTemplate | null = null;
  for (const template of templates) {
    if (!template.default_since) continue;
    if (!best || Date.parse(template.default_since) > Date.parse(best.default_since!)) best = template;
  }
  return best;
}

/** Die ganze Anordnung aus der Vorgabe - für neue Konten und „auf Vorgabe zurücksetzen“. */
export function stateFromDefault(template: BoardTemplate, available: RegisteredWidget[] = [], moves: WidgetMove[] = []): DashboardState {
  const board = boardFromTemplate(template, available, moves);
  return { version: 1, active: board.id, boards: [board] };
}

/** Eigene Vorlage? Nur der Besitzer teilt, löscht und setzt die Vorgabe. */
export const ownTemplate = (template: Pick<BoardTemplate, 'share_level'>) => accessOf(template) === 'owner';

/** Treffer der Suche im Dialog: Name, Beschreibung, Besitzer - ohne Groß und Klein. */
export function filterTemplates(templates: BoardTemplate[], query: string): BoardTemplate[] {
  const q = query.trim().toLocaleLowerCase();
  if (!q) return templates;
  return templates.filter((t) => [t.name, t.description, t.owner_name ?? ''].some((s) => s.toLocaleLowerCase().includes(q)));
}
