/**
 * **Beispieldaten** - für Widgets, zu denen es noch keine echte Quelle gibt.
 *
 * Jedes Widget, das hieraus liest, ist mit `sample: true` angemeldet, und sein
 * Rahmen schreibt „Beispieldaten“ dazu. Die Zahlen sind erfunden, aber
 * **gleichbleibend** (fester Startwert): dieselbe Seite zeigt beim nächsten
 * Laden dasselbe, statt bei jedem Besuch andere Phantasiewerte.
 *
 * Wird eine echte Quelle angebunden, ersetzt das Widget den Aufruf hier - der
 * Rahmen, die Grössen und die Anordnung bleiben.
 */

/** Ein kleiner, wiederholbarer Zufall (mulberry32). */
function random(seed: number) {
  return () => {
    seed |= 0;
    seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export interface Point {
  day: number;
  label: string;
  value: number;
  previous: number;
}

/** Eine Zeitreihe über `days` Tage, mit Trend und Rauschen. */
export function series(seed: number, days = 14, base = 100, trend = 0.02): Point[] {
  const rnd = random(seed);
  const today = new Date();
  return Array.from({ length: days }, (_, i) => {
    const date = new Date(today);
    date.setDate(today.getDate() - (days - 1 - i));
    const value = base * (1 + trend * i) * (0.85 + rnd() * 0.3);
    const previous = base * (0.85 + rnd() * 0.3);
    return {
      day: i + 1,
      label: date.toLocaleDateString('de-DE', { day: '2-digit', month: '2-digit' }),
      value: Math.round(value),
      previous: Math.round(previous)
    };
  });
}

export const KPI_METRICS = {
  revenue: { label: 'dashboard.beispiele.metric.revenue', unit: '€', seed: 11, base: 4200, trend: 0.015 },
  users: { label: 'dashboard.beispiele.metric.users', unit: '', seed: 23, base: 180, trend: 0.01 },
  visitors: { label: 'dashboard.beispiele.metric.visitors', unit: '', seed: 37, base: 2300, trend: -0.004 },
  load: { label: 'dashboard.beispiele.metric.load', unit: '%', seed: 41, base: 38, trend: 0.005 }
} as const;

export type KpiMetric = keyof typeof KPI_METRICS;

export function kpi(metric: KpiMetric) {
  const m = KPI_METRICS[metric] ?? KPI_METRICS.revenue;
  const data = series(m.seed, 14, m.base, m.trend);
  const last = data[data.length - 1].value;
  const before = data[data.length - 8].value;
  return { ...m, data, value: last, change: (last - before) / before };
}

export const CATEGORIES = [
  { key: 'Skripte', value: 42 },
  { key: 'Anrufe', value: 28 },
  { key: 'Leads', value: 18 },
  { key: 'Sonstiges', value: 12 }
];

export const ACTIVITY = [
  { who: 'Anna', what: 'hat das Skript „Entscheider“ geübt', when: 'vor 4 Min.' },
  { who: 'System', what: 'Sicherung abgeschlossen', when: 'vor 1 Std.' },
  { who: 'Ben', what: 'hat Lead „Müller GmbH“ angerufen', when: 'vor 2 Std.' },
  { who: 'Anna', what: 'hat eine neue Fassung angelegt', when: 'gestern' },
  { who: 'System', what: 'Modul „CRM“ aktualisiert', when: 'gestern' },
  { who: 'Ben', what: 'hat 3 Kontakte importiert', when: 'vor 2 Tagen' }
];
