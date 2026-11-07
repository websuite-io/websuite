import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';

/** Gegenstück: `backend/api.py` (`/api/dashboard/nextcloud/cards`). */
export interface DeckCard {
  id: number;
  title: string;
  due: string | null;
  stack: string;
  url: string;
  assigned: { uid: string; name: string }[];
  labels: { title: string; color: string }[];
}

export interface DeckCards {
  board: { title: string; url: string };
  total: number;
  cards: DeckCard[];
  user: string;
}

export interface DeckConfig extends Record<string, unknown> {
  board: string;
  stacks: string;
  mine: boolean;
  user: string;
  limit: number;
}

export async function loadCards(config: Partial<DeckConfig>): Promise<DeckCards> {
  const query = new URLSearchParams({
    board: config.board ?? '',
    stacks: config.stacks ?? '',
    mine: String(config.mine === true),
    user: config.user ?? '',
    limit: String(config.limit || 10)
  });
  const response = await apiFetch(`/api/dashboard/nextcloud/cards?${query}`);
  const parsed = await readJson<DeckCards>(response);
  if (!response.ok || !parsed) throw new Error(failureMessage(response, parsed));
  return parsed;
}

/** Ganze Tage von heute bis zur Fälligkeit, nach Kalender (nicht nach 24 Stunden), in Ortszeit. */
export function daysUntil(due: string, now: Date): number {
  const day = (d: Date) => Date.UTC(d.getFullYear(), d.getMonth(), d.getDate());
  return Math.round((day(new Date(due)) - day(now)) / 86_400_000);
}

export type DueTone = 'overdue' | 'today' | 'soon' | 'later';

export function dueTone(days: number): DueTone {
  return days < 0 ? 'overdue' : days === 0 ? 'today' : days <= 3 ? 'soon' : 'later';
}

/** „heute“, „morgen“, „in 3 Tagen“, „vor 2 Tagen“ - in der Sprache der Oberfläche. */
export function dueLabel(days: number, locale: string): string {
  return new Intl.RelativeTimeFormat(locale, { numeric: 'auto' }).format(days, 'day');
}
