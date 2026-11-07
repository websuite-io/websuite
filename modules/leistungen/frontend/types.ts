/** Ein Produkt im Katalog, wie `leistungen_products` es liefert (`backend/tables.py`). */
export interface Product {
  id: string;
  user_id: number | null;
  created_at: string;
  updated_at: string;
  number: number | null;
  /** `P3` - fortlaufend über alle Produkte. */
  display_id: string;
  name: string;
  category: string;
  description: string;
  /** Netto, als Text (`"49.90"`) - ein Betrag ist keine Gleitkommazahl. */
  default_price: string | null;
  default_billing: string;
  /** Aus Daten - nur über `safeHref` als Link. */
  template_url: string;
  active: boolean;
}

/** Eine Leistung, wie `leistungen_services` sie liefert. */
export interface Service {
  id: string;
  user_id: number | null;
  created_at: string;
  updated_at: string;
  organization_id: string;
  contact_id: string | null;
  product_id: string | null;
  title: string;
  /** Netto, als Text. */
  price_net: string | null;
  billing: string;
  installments: number | null;
  sold_on: string | null;
  start_date: string | null;
  end_date: string | null;
  notice_months: number | null;
  status: string;
  payment_status: string;
  sold_by_id: number | null;
  notes: string;
  external_ref: string;
  /** Sieht der Kunde sie im Kunden-Portal? */
  portal_visible: boolean;
  /** Die Nummern der Rechnungen zur Leistung - gewählt über den Platz `leistungen.service.invoices`. */
  invoice_numbers: string[];
  /** Das Projekt der Leistung - nur die Kennung, gewählt über den Platz `leistungen.service.project`. */
  project_id: string | null;
  organization_name: string;
  /** Das Unternehmen (Core 1.3.5) - beim Anlegen unter „Alle“ wählbar, danach fest. */
  company_id?: string;
  company_name?: string;
  organization_display_id: string;
  product_name: string;
  product_display_id: string;
  contact_first_name: string;
  contact_last_name: string;
}

export interface Contact {
  id: string;
  first_name: string;
  last_name: string;
}

export interface TeamMember {
  id: number;
  username: string;
  first_name: string;
  last_name: string;
}

/** Eine Organisation zum Auswählen. */
export interface OrganizationChoice {
  id: string;
  name: string;
  display_id: string;
}
