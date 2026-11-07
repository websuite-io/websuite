/** Eine Webseite, wie `webseiten_sites` sie liefert (`backend/tables.py`). */
export type SiteStatus = 'unknown' | 'ok' | 'slow' | 'error' | 'down';

export interface UpdateEntry {
  name: string;
  version: string;
  new_version: string;
}

export interface Site {
  id: string;
  user_id: number | null;
  created_at: string;
  updated_at: string;
  name: string;
  url: string;
  /** Verbindung `wordpress` aus dem Core - leer: nur Erreichbarkeit und Zertifikat. */
  connection_id: string;
  notes: string;
  status: SiteStatus;
  http_status: number | null;
  response_ms: number | null;
  status_detail: string;
  checked_at: string | null;
  problem_since: string | null;
  cert_expires_at: string | null;
  cert_issuer: string;
  wp_version: string;
  php_version: string;
  updates: { core?: UpdateEntry[]; plugins?: UpdateEntry[]; themes?: UpdateEntry[] };
  updates_count: number;
  health: { good?: number; recommended?: number; critical?: number };
  wordpress_checked_at: string | null;
  wordpress_error: string;
  /** Verbindung `umami` aus dem Core und die Website darin - leer: keine Besucherzahlen. */
  umami_connection_id: string;
  umami_website_id: string;
  visitors_today: number | null;
  visitors_7d: number | null;
  visitors_prev_7d: number | null;
  pageviews_7d: number | null;
  umami_checked_at: string | null;
  umami_error: string;
}

export interface UmamiWebsite {
  id: string;
  name: string;
  domain: string;
}

export interface VisitStats {
  pageviews: number;
  visitors: number;
  visits: number;
  bounces: number;
  /** Sekunden, über alle Besuche. */
  totaltime: number;
}

export interface Analytics {
  stats: VisitStats & { previous: VisitStats };
  series: { day: string; visitors: number; pageviews: number }[];
  groups: string[];
  umami_url: string;
}

export interface MetricRow {
  x: string;
  y: number;
}

export interface SiteCheck {
  id: string;
  created_at: string;
  website_id: string;
  status: SiteStatus;
  http_status: number | null;
  response_ms: number | null;
}
