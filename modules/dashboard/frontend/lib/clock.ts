/**
 * Weitere Zeitzonen der Uhr (`timezones` wie in Glance: `{ timezone, label }`). Nur Zonen, die
 * der Browser kennt - eine unbekannte fällt weg statt die Uhr zu brechen.
 */
export interface ClockZone {
  timezone: string;
  label?: string;
}

export function validZones(value: unknown, max = 8): ClockZone[] {
  if (!Array.isArray(value)) return [];
  const out: ClockZone[] = [];
  for (const raw of value) {
    const item = (typeof raw === 'string' ? { timezone: raw } : (raw ?? {})) as Record<string, unknown>;
    const timezone = typeof item.timezone === 'string' ? item.timezone.trim() : '';
    try {
      new Intl.DateTimeFormat('en', { timeZone: timezone });
    } catch {
      continue;
    }
    if (!timezone) continue;
    const label = typeof item.label === 'string' ? item.label.trim().slice(0, 40) : '';
    out.push(label ? { timezone, label } : { timezone });
    if (out.length >= max) break;
  }
  return out;
}

/** Der Name einer Zone ohne Bezeichnung: die Stadt aus `Europe/Berlin`. */
export function zoneLabel(zone: ClockZone): string {
  return zone.label || zone.timezone.split('/').pop()!.replaceAll('_', ' ');
}

/** Abstand zur eigenen Zeit in Stunden - `+6`, `−1`, `±0`. */
export function offsetLabel(zone: string, now: Date): string {
  const at = (timeZone?: string) => {
    const parts = new Intl.DateTimeFormat('en-US', { timeZone, hourCycle: 'h23', year: 'numeric', month: 'numeric', day: 'numeric', hour: 'numeric', minute: 'numeric' }).formatToParts(now);
    const get = (type: string) => Number(parts.find((p) => p.type === type)?.value);
    return Date.UTC(get('year'), get('month') - 1, get('day'), get('hour'), get('minute'));
  };
  const hours = Math.round(((at(zone) - at()) / 3_600_000) * 2) / 2;
  return hours === 0 ? '±0' : `${hours > 0 ? '+' : '−'}${Math.abs(hours)}`;
}
