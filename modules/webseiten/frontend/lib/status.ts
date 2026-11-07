import type { Site, SiteStatus } from '../types';

/** Ab wie vielen Tagen vor Ablauf das Zertifikat auffällt. */
export const CERT_WARN_DAYS = 14;

export const STATUSES: { value: SiteStatus; labelKey: string }[] = [
  { value: 'ok', labelKey: 'webseiten.status.ok' },
  { value: 'slow', labelKey: 'webseiten.status.slow' },
  { value: 'error', labelKey: 'webseiten.status.error' },
  { value: 'down', labelKey: 'webseiten.status.down' },
  { value: 'unknown', labelKey: 'webseiten.status.unknown' }
];

/** Farbe des Punkts - nur über Tokens. */
export function statusColor(status: SiteStatus): string {
  switch (status) {
    case 'ok':
      return 'bg-success';
    case 'slow':
      return 'bg-warning';
    case 'error':
    case 'down':
      return 'bg-destructive';
    default:
      return 'bg-muted-foreground/40';
  }
}

export const statusLabelKey = (status: SiteStatus) =>
  STATUSES.find((s) => s.value === status)?.labelKey ?? 'webseiten.status.unknown';

/** Ganze Tage bis zum Ablauf des Zertifikats - negativ: abgelaufen; `null`: unbekannt. */
export function certDays(site: Pick<Site, 'cert_expires_at'>, now = new Date()): number | null {
  if (!site.cert_expires_at) return null;
  return Math.floor((new Date(site.cert_expires_at).getTime() - now.getTime()) / 86_400_000);
}

/** Braucht die Seite Aufmerksamkeit? Ausgefallen, fehlerhaft oder Zertifikat läuft bald ab. */
export function needsAttention(site: Site, now = new Date()): boolean {
  const days = certDays(site, now);
  return site.status === 'down' || site.status === 'error' || (days !== null && days < CERT_WARN_DAYS);
}

/** Zusammenfassung für Widget und Meldung. */
export function summarize(sites: Site[], now = new Date()) {
  return {
    total: sites.length,
    down: sites.filter((s) => s.status === 'down' || s.status === 'error').length,
    updates: sites.filter((s) => s.updates_count > 0).length,
    certSoon: sites.filter((s) => {
      const days = certDays(s, now);
      return days !== null && days < CERT_WARN_DAYS;
    }).length
  };
}

/** Veränderung in Prozent - seit Core 1.3.2 aus dem Baustein Kennzahl, hier für die alten Aufrufer. */
export { change } from '#core/design/ui/stat/stat.ts';

/** Sekunden als „3 Min. 20 s“ - die Verweildauer je Besuch. */
export function duration(seconds: number): string {
  const s = Math.max(0, Math.round(seconds));
  const m = Math.floor(s / 60);
  return m ? `${m}:${String(s % 60).padStart(2, '0')} min` : `${s} s`;
}
