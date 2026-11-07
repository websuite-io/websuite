import { describe, expect, it } from 'vitest';
import { certDays, needsAttention, summarize } from './status';
import type { Site } from '../types';

const now = new Date('2026-10-19T12:00:00Z');

function site(extra: Partial<Site> = {}): Site {
  return {
    id: '1', user_id: null, created_at: '', updated_at: '', name: 'A', url: 'https://a.de', connection_id: '', notes: '',
    status: 'ok', http_status: 200, response_ms: 300, status_detail: '', checked_at: null, problem_since: null,
    cert_expires_at: '2027-01-01T00:00:00Z', cert_issuer: '', wp_version: '', php_version: '', updates: {},
    updates_count: 0, health: {}, wordpress_checked_at: null, wordpress_error: '', umami_connection_id: '',
    umami_website_id: '', visitors_today: null, visitors_7d: null, visitors_prev_7d: null, pageviews_7d: null,
    umami_checked_at: null, umami_error: '', ...extra
  };
}

describe('Webseiten-Status', () => {
  it('zählt Tage bis zum Ablauf des Zertifikats', () => {
    expect(certDays(site({ cert_expires_at: '2026-10-29T12:00:00Z' }), now)).toBe(10);
    expect(certDays(site({ cert_expires_at: '2026-10-18T12:00:00Z' }), now)).toBe(-1);
    expect(certDays(site({ cert_expires_at: null }), now)).toBeNull();
  });

  it('fasst Probleme und Updates zusammen', () => {
    const sites = [
      site(),
      site({ status: 'down' }),
      site({ updates_count: 3 }),
      site({ cert_expires_at: '2026-10-25T00:00:00Z' })
    ];
    expect(summarize(sites, now)).toEqual({ total: 4, down: 1, updates: 1, certSoon: 1 });
    expect(sites.map((s) => needsAttention(s, now))).toEqual([false, true, false, true]);
  });
});

describe('Veränderung und Dauer', () => {
  it('rechnet Prozent zur Vorwoche und Verweildauer', async () => {
    const { change, duration } = await import('./status');
    expect(change(120, 100)).toBe(20);
    expect(change(5, 0)).toBeNull();
    expect(duration(200)).toBe('3:20 min');
    expect(duration(42)).toBe('42 s');
  });
});
