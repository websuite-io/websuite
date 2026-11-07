import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';
import { safeWebUrl } from '#core/design/safeHref.ts';

/**
 * Was die drei Widgets von `dashboard.web` gemeinsam brauchen - Gegenstück: `backend/api.py`.
 * Die Adressen stehen in den Einstellungen des Widgets (auch aus YAML oder Glance übernommen) und
 * werden darum hier geprüft und begrenzt, bevor sie an den Server gehen.
 */
export interface Site extends Record<string, unknown> {
  title: string;
  url: string;
  icon?: string;
}

export interface SiteState {
  url: string;
  ok: boolean;
  status: number | null;
  ms: number | null;
  error: string;
}

export interface FeedItem {
  title: string;
  link: string;
  date: string | null;
  source: string;
}

export interface FeedState {
  url: string;
  ok: boolean;
  error: string;
  title: string;
}

export interface Weather {
  place: { name: string; country: string; region: string };
  current: { temperature: number | null; code: number | null; day: boolean; time: string | null };
  today: { min: number | null; max: number | null; code: number | null };
  hours: { time: string; temperature: number | null; code: number | null; rain: number | null }[];
}

const text = (value: unknown, max: number) => (typeof value === 'string' ? value.trim().slice(0, max) : '');

/** Einträge aus den Einstellungen: nur mit `http(s)`-Adresse, höchstens `limit`, ohne Doppelte. */
export function normalizeSites(value: unknown, limit: number): Site[] {
  if (!Array.isArray(value)) return [];
  const seen = new Set<string>();
  const out: Site[] = [];
  for (const raw of value) {
    const item = (typeof raw === 'string' ? { url: raw } : (raw ?? {})) as Record<string, unknown>;
    const url = safeWebUrl(text(item.url, 2000));
    if (!url || seen.has(url)) continue;
    seen.add(url);
    out.push({ title: text(item.title, 80), url, ...(text(item.icon, 40) ? { icon: text(item.icon, 40) } : {}) });
    if (out.length >= limit) break;
  }
  return out;
}

export function siteLabel(site: Pick<Site, 'title' | 'url'>): string {
  if (site.title) return site.title;
  try {
    return new URL(site.url).hostname.replace(/^www\./, '');
  } catch {
    return site.url;
  }
}

/** Ein Eintrag an eine andere Stelle - außerhalb der Liste bleibt alles, wie es ist. */
export function move<T>(list: T[], from: number, to: number): T[] {
  if (from < 0 || from >= list.length || to < 0 || to >= list.length || from === to) return list;
  const out = [...list];
  const [item] = out.splice(from, 1);
  out.splice(to, 0, item);
  return out;
}

/** Die WMO-Wettercodes von Open-Meteo in sieben Arten - Symbol und Text wählt das Widget. */
export type WeatherKind = 'clear' | 'cloudy' | 'overcast' | 'fog' | 'drizzle' | 'rain' | 'snow' | 'storm';

export function weatherKind(code: number | null | undefined): WeatherKind {
  if (code == null || code <= 0) return 'clear';
  if (code <= 2) return 'cloudy';
  if (code === 3) return 'overcast';
  if (code === 45 || code === 48) return 'fog';
  if (code >= 51 && code <= 57) return 'drizzle';
  if ((code >= 61 && code <= 67) || (code >= 80 && code <= 82)) return 'rain';
  if ((code >= 71 && code <= 77) || code === 85 || code === 86) return 'snow';
  if (code >= 95) return 'storm';
  return 'overcast';
}

/** Höhe eines Balkens in Prozent zwischen kleinstem und größtem Wert - nie ganz leer. */
export function barHeight(value: number | null, min: number, max: number): number {
  if (value == null) return 0;
  if (max <= min) return 60;
  return Math.round(20 + ((value - min) / (max - min)) * 80);
}

/** Wie lange her - „vor 3 Stunden“, „gestern“ - in der Sprache der Oberfläche. */
export function ago(iso: string | null, now: Date, locale: string): string {
  if (!iso) return '';
  const seconds = (new Date(iso).getTime() - now.getTime()) / 1000;
  const format = new Intl.RelativeTimeFormat(locale, { numeric: 'auto' });
  const abs = Math.abs(seconds);
  if (abs < 3600) return format.format(Math.round(seconds / 60), 'minute');
  if (abs < 86_400) return format.format(Math.round(seconds / 3600), 'hour');
  if (abs < 30 * 86_400) return format.format(Math.round(seconds / 86_400), 'day');
  return new Intl.DateTimeFormat(locale, { day: 'numeric', month: 'short' }).format(new Date(iso));
}

async function get<T>(path: string, query: URLSearchParams): Promise<T> {
  const response = await apiFetch(`${path}?${query}`);
  const parsed = await readJson<T>(response);
  if (!response.ok || !parsed) throw new Error(failureMessage(response, parsed));
  return parsed;
}

export function checkSites(sites: Site[], allowPrivate: boolean) {
  const query = new URLSearchParams(sites.map((s) => ['url', s.url]));
  if (allowPrivate) query.set('private', 'true');
  return get<{ sites: SiteState[]; private: boolean }>('/api/dashboard/web/monitor', query);
}

export function loadFeeds(feeds: Site[], limit: number) {
  const query = new URLSearchParams(feeds.map((f) => ['feed', f.url]));
  query.set('limit', String(limit));
  return get<{ items: FeedItem[]; feeds: FeedState[] }>('/api/dashboard/web/rss', query);
}

export function loadWeather(place: string, imperial = false) {
  const query = new URLSearchParams({ place });
  if (imperial) query.set('units', 'imperial');
  return get<Weather>('/api/dashboard/web/weather', query);
}
