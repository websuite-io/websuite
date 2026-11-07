/** Tickets an Projekten - lesen und schreiben über `/api/db` (`projekte_ticket_links`, gemeinsam). */

import { db } from '#core/api/db.ts';

/** Eine Zuordnung, mit den Angaben von Ticket und Projekt (abgeleitete Spalten). */
export interface TicketLink {
  id: string;
  project_id: string;
  ticket_id: string;
  ticket_number: string;
  ticket_title: string;
  ticket_status: string;
  project_name: string;
  project_display_id: string;
}

/** Was die Auswahl am Ticket von einem Projekt braucht. */
export interface ProjectChoice {
  id: string;
  name: string;
  display_id: string;
  status: string;
  /** Das Projekt „Support“ der Organisation - dorthin kommt ein Ticket ohne Wahl. */
  support: boolean;
}

function unwrap<T>(result: { data: T; error: { message: string } | null }): T {
  if (result.error) throw new Error(result.error.message);
  return result.data;
}

export async function loadOrganizationProjects(organizationId: string): Promise<ProjectChoice[]> {
  return unwrap(
    await db
      .from('projekte_projects')
      .select('id,name,display_id,status,support')
      .eq('organization_id', organizationId)
      .order('updated_at', { ascending: false })
  ) as ProjectChoice[];
}

export async function loadTicketLink(ticketId: string): Promise<TicketLink | null> {
  const result = await db.from('projekte_ticket_links').select('*').eq('ticket_id', ticketId).maybeSingle();
  if (result.error) throw new Error(result.error.message);
  return (result.data as TicketLink | null) ?? null;
}

export async function loadProjectTickets(projectId: string): Promise<TicketLink[]> {
  return unwrap(await db.from('projekte_ticket_links').select('*').eq('project_id', projectId)) as TicketLink[];
}

/** Ein Ticket gehört zu höchstens einem Projekt - eine neue Zuordnung ersetzt die alte. */
export async function linkTicket(projectId: string, ticketId: string): Promise<void> {
  unwrap(await db.from('projekte_ticket_links').insert({ project_id: projectId, ticket_id: ticketId }));
}

export async function unlinkTicket(ticketId: string): Promise<void> {
  unwrap(await db.from('projekte_ticket_links').delete().eq('ticket_id', ticketId));
}
