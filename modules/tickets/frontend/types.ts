/** Die Zeilen der Tickets, wie `/api/db` sie liefert (`backend/tables.py`). */

export interface Ticket {
  id: string;
  user_id: number | null;
  created_at: string;
  updated_at: string;
  number: number | null;
  display_id: string;
  closed_at: string | null;
  title: string;
  description: string;
  status: string;
  priority: string;
  organization_id: string | null;
  contact_id: string | null;
  assigned_to_id: number | null;
  organization_name: string | null;
  contact_first_name: string | null;
  contact_last_name: string | null;
  /** Das Unternehmen (Core 1.3.5) - beim Anlegen unter „Alle“ wählbar, danach fest. */
  company_id?: string;
  company_name?: string;
  /** Fristen (Ticket 0.5): erste Reaktion des Teams, verstrichene Fristen. */
  first_response_at?: string | null;
  response_breached_at?: string | null;
  resolve_breached_at?: string | null;
  /** Fällig mit Geschäftszeiten (Ticket 0.6) - am Server gerechnet. */
  response_due_at?: string | null;
  resolve_due_at?: string | null;
  /** Kategorie und Warteschlange (Ticket 0.6) - nur für das Team. */
  category?: string;
  queue?: string;
  /**
   * Nur beim Anlegen: das Projekt (Nummern Stufe 3, Erweiterung `projekte.tickets`) - gelesen leer;
   * die Zuordnung steht in `projekte_ticket_links`. Ohne Wahl kommt das Ticket ins Projekt „Support“.
   */
  project_id?: string | null;
}

export interface TicketEvent {
  id: string;
  user_id: number | null;
  created_at: string;
  ticket_id: string;
  kind: 'created' | 'comment' | 'status_change' | 'change' | 'cancelled' | 'merged' | 'split';
  body: string;
  status_from: string;
  status_to: string;
  /** `{feld: [vorher, nachher]}` bei `change`; beim Aufteilen (0.7) `split_to`/`split_from`: `[id, nummer]`. */
  changes: Record<string, [string, string]>;
  /** Liest der Kunde im Portal (Antwort an ihn oder von ihm). */
  public: boolean;
  /** Von einem Kunden über das Portal geschrieben. */
  from_customer: boolean;
  /** Woher der Eintrag kommt: leer = WebSuite, sonst etwa `nextcloud_deck`. */
  source?: string;
  /** Wer schrieb, wenn es kein Konto hier ist (Name aus Deck). */
  author_name?: string;
  /** Kam beim Zusammenführen aus diesem Ticket (alte Nummer). */
  merged_from?: string;
}

export interface TeamMember {
  id: number;
  username: string;
  first_name: string;
  last_name: string;
}
