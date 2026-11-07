/** Eine Einsendung mit ihrer Herkunft, wie `kampagnen_attributions` sie liefert (`backend/tables.py`). */
export interface Attribution {
  id: string;
  created_at: string;
  organization_id: string;
  /** Die Person, die schrieb (seit CRM 0.9 statt des Leads) - leer, wenn der Kontakt gelöscht wurde. */
  contact_id: string | null;
  form_id: string | null;
  form_name: string;
  utm_source: string;
  utm_medium: string;
  utm_campaign: string;
  utm_content: string;
  utm_term: string;
  utm_id: string;
  gclid: string;
  fbclid: string;
  li_fat_id: string;
  msclkid: string;
  click_ids: Record<string, string>;
  visitor_id: string;
  landing_page: string;
  /** Eine neue Person - oder eine bekannte, die noch einmal schrieb. */
  new_lead: boolean;
  fields: Record<string, string>;
  organization_name: string;
  organization_status: string;
  contact_first_name: string;
  contact_last_name: string;
}

/** Eine Zeile der Übersicht - je Kampagne oder Quelle (`backend/overview.py`). */
export interface CampaignRow {
  /** Leer: ohne Kampagne bzw. Quelle. */
  key: string;
  visitors: number;
  leads: number;
  appointments: number;
  customers: number;
  visitor_to_lead: number | null;
  lead_to_customer: number | null;
}

export interface CampaignOverview {
  rows: CampaignRow[];
  totals: CampaignRow;
  /** Bringt eine Erweiterung Besucher (`kampagnen.umami`)? Sonst gibt es keine Besucherzahlen. */
  umami: boolean;
  by: 'campaign' | 'source';
}

/** Ein Formular aus OpnForm - nur Administratoren sehen es (`/api/kampagnen/forms`). */
export interface FormHook {
  id: string;
  name: string;
  lead_source: string;
  /** Rolle → Feldname in OpnForm. */
  mapping: Record<string, string>;
  has_secret: boolean;
  received_count: number;
  last_received_at: string | null;
  last_error: string;
  created_at: string;
  webhook_url: string;
  /** Das Unternehmen, in dem die Leads des Formulars landen (Core 1.3.5). */
  company_id?: string;
  company_name?: string;
}

export interface FormsOverview {
  forms: FormHook[];
  roles: string[];
}
