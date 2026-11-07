import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';
import type { Journey, JourneyEvent } from './types';

/** Der Weg einer Organisation (seit CRM 0.7) - eine Stunde zwischengespeichert, `refresh` holt neu. */
export async function loadOrganizationJourney(organizationId: string, refresh = false): Promise<Journey> {
  return fetchJourney(`/api/kampagnen/journey/organisation/${organizationId}`, refresh);
}

async function fetchJourney(path: string, refresh: boolean): Promise<Journey> {
  const response = await apiFetch(`${path}${refresh ? '?refresh=true' : ''}`);
  const data = await readJson<Journey>(response);
  if (!response.ok || data === null) throw new Error(failureMessage(response, data));
  return data;
}

/** Ein Besuch in der Zeitleiste - oder eine Anfrage über ein Formular dazwischen. */
export type TimelineItem =
  | { type: 'visit'; at: string; site: string; source: string; steps: JourneyEvent[] }
  | { type: 'request'; at: string; form: string; campaign: string };

/** Woher ein Besuch kam: Kampagne aus der Adresse, sonst die verweisende Seite. */
export function sourceOf(event: JourneyEvent): string {
  const params = new URLSearchParams(event.query.replace(/^\?/, ''));
  const utm = [params.get('utm_source'), params.get('utm_campaign')].filter(Boolean).join(' · ');
  return utm || event.referrer;
}

/** Schritte nach Besuch gruppieren, Anfragen an ihrer Stelle einreihen, älteste zuerst. */
export function timeline(journey: Pick<Journey, 'events' | 'requests'>): TimelineItem[] {
  const visits = new Map<string, Extract<TimelineItem, { type: 'visit' }>>();
  for (const event of journey.events) {
    const key = `${event.site}|${event.visit || event.at}`;
    let visit = visits.get(key);
    if (!visit) {
      visit = { type: 'visit', at: event.at, site: event.site, source: '', steps: [] };
      visits.set(key, visit);
    }
    visit.steps.push(event);
    if (!visit.source) visit.source = sourceOf(event);
  }
  const items: TimelineItem[] = [
    ...visits.values(),
    ...journey.requests.map((r) => ({ type: 'request' as const, ...r }))
  ];
  return items.sort((a, b) => new Date(a.at).getTime() - new Date(b.at).getTime());
}
