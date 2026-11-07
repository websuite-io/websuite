/**
 * Fristen eines Tickets (Ticket 0.5) - der Stand im Browser aus den Einstellungen
 * (`GET /api/tickets/sla`) und den Zeiten am Ticket; muss zu `backend/sla.py` passen. Wann eine
 * Frist fällig ist, rechnet der Server mit den Geschäftszeiten (Ticket 0.6, `response_due_at`,
 * `resolve_due_at`); fehlt das (ältere Tickets), gilt Anlegen plus Frist.
 */

export type SlaKind = 'response' | 'resolve';
export type SlaState = 'ok' | 'soon' | 'breached' | 'met' | 'late';

/** Geschäftszeiten (Ticket 0.6): Wochentage 0 = Montag, Uhrzeiten, Feiertage als `2026-12-25`. */
export interface BusinessHours {
  enabled: boolean;
  days: number[];
  start: string;
  end: string;
  timezone: string;
  holidays: string[];
}

export interface SlaSettings {
  enabled: boolean;
  /** Minuten je Priorität und Art; fehlt ein Wert, gilt keine Frist. */
  targets: Record<string, Partial<Record<SlaKind, number>>>;
  hours?: Partial<BusinessHours>;
}

/** `GET /api/tickets/sla`: die Fristen für alle und die eigenen je Unternehmen (Stufe 6). */
export interface SlaOverview extends SlaSettings {
  companies?: Record<string, SlaSettings>;
}

/** Die Fristen, die für ein Ticket gelten: die seines Unternehmens, sonst die für alle. */
export function slaFor(overview: SlaOverview | null, company: string | null | undefined): SlaSettings | null {
  if (!overview) return null;
  return (company && overview.companies?.[company]) || overview;
}

/** Gilt irgendwo eine Frist? Dann zeigt die Liste die Spalte. */
export function slaAnywhere(overview: SlaOverview | null): boolean {
  if (!overview) return false;
  return overview.enabled || Object.values(overview.companies ?? {}).some((settings) => settings.enabled);
}

export interface SlaLine {
  kind: SlaKind;
  state: SlaState;
  /** Fällig am. */
  due: Date;
  /** Bis zur Frist (ok, soon) oder darüber hinaus (breached, late) - in Millisekunden. */
  distance: number;
}

interface TicketTimes {
  priority: string;
  company_id?: string | null;
  created_at: string;
  closed_at: string | null;
  first_response_at?: string | null;
  response_due_at?: string | null;
  resolve_due_at?: string | null;
}

/** Ab wann „bald“: das letzte Viertel der Frist. */
const SOON = 0.25;

const RANK: Record<SlaState, number> = { breached: 4, soon: 3, late: 2, ok: 1, met: 0 };

export function slaLines(ticket: TicketTimes, all: SlaOverview | null, now: Date = new Date()): SlaLine[] {
  const settings = slaFor(all, ticket.company_id);
  if (!settings?.enabled) return [];
  const target = settings.targets[ticket.priority] ?? {};
  const created = new Date(ticket.created_at).getTime();
  const lines: SlaLine[] = [];
  for (const kind of ['response', 'resolve'] as SlaKind[]) {
    const minutes = target[kind];
    if (!minutes) continue;
    const stored = kind === 'response' ? ticket.response_due_at : ticket.resolve_due_at;
    const due = stored ? new Date(stored).getTime() : created + minutes * 60_000;
    // „Bald“ ist das letzte Viertel der Zeit bis zur Frist - mit Geschäftszeiten länger als die Minuten.
    const window = Math.max(due - created, 60_000);
    const metAt = kind === 'response' ? ticket.first_response_at : ticket.closed_at;
    if (metAt) {
      const at = new Date(metAt).getTime();
      lines.push({ kind, state: at <= due ? 'met' : 'late', due: new Date(due), distance: Math.max(0, at - due) });
      continue;
    }
    const left = due - now.getTime();
    const state: SlaState = left < 0 ? 'breached' : left <= window * SOON ? 'soon' : 'ok';
    lines.push({ kind, state, due: new Date(due), distance: Math.abs(left) });
  }
  return lines;
}

/** Der Stand, den der Punkt zeigt: der schlimmste der Fristen - `null` ohne Frist. */
export function worstState(lines: SlaLine[]): SlaState | null {
  return lines.reduce<SlaState | null>((worst, line) => (worst === null || RANK[line.state] > RANK[worst] ? line.state : worst), null);
}

/** Eine Dauer grob: „45 min“, „3 h“, „2 T“ - als Schlüssel und Zahl für `t()`. */
export function roughDuration(ms: number): { key: 'min' | 'h' | 'd'; n: number } {
  const minutes = Math.max(1, Math.round(ms / 60_000));
  if (minutes < 60) return { key: 'min', n: minutes };
  const hours = Math.round(minutes / 60);
  if (hours < 48) return { key: 'h', n: hours };
  return { key: 'd', n: Math.round(hours / 24) };
}

export const DOT_CLASS: Record<SlaState, string> = {
  ok: 'bg-success',
  soon: 'bg-warning',
  breached: 'bg-destructive',
  met: 'bg-muted-foreground/40',
  late: 'bg-muted-foreground/40'
};
