/** Der Weg einer Organisation - aus Umami, über `/api/kampagnen/journey/organisation/{id}`. */

/** Ein Schritt auf den Seiten - aus Umami (`modules/webseiten/public/visitor_journey`). */
export interface JourneyEvent {
  at: string;
  site: string;
  path: string;
  query: string;
  referrer: string;
  kind: 'pageview' | 'event';
  name: string;
  visit: string;
}

export interface Journey {
  events: JourneyEvent[];
  errors: string[];
  /** Die Einsendungen des Leads - in der Zeitleiste als „Anfrage“. */
  requests: { at: string; form: string; campaign: string }[];
  summary: {
    first_at: string | null;
    last_at: string | null;
    visits: number;
    pageviews: number;
    events: number;
    sources: string[];
    campaigns: string[];
  };
  has_visitor: boolean;
  umami: boolean;
  fetched_at: string | null;
}
