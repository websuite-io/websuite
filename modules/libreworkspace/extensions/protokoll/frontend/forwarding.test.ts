import { describe, expect, it } from 'vitest';
import { ago, bufferPercent, formatSize } from './forwarding';

describe('Weitergabe', () => {
  it('rechnet den Puffer in Prozent', () => {
    expect(bufferPercent({ configured: true, disk_bytes: 512, max_disk_bytes: 1024 })).toBe(50);
    expect(bufferPercent({ configured: true, disk_bytes: 5000, max_disk_bytes: 1024 })).toBe(100);
    expect(bufferPercent({ configured: true, disk_bytes: null, max_disk_bytes: 1024 })).toBeNull();
    expect(bufferPercent({ configured: true, disk_bytes: 1, max_disk_bytes: null })).toBeNull();
    expect(bufferPercent(null)).toBeNull();
  });

  it('zeigt Größen lesbar', () => {
    expect(formatSize(0, 'de')).toBe('0 B');
    expect(formatSize(1536, 'de')).toBe('1,5 KB');
    expect(formatSize(2 * 1024 ** 3, 'en')).toBe('2 GB');
    expect(formatSize(null, 'de')).toBe('–');
  });

  it('sagt, wie lange es her ist', () => {
    const now = Date.parse('2026-10-30T12:00:00Z');
    expect(ago('2026-10-30T11:40:00Z', now, 'en')).toBe('20 min. ago');
    expect(ago(null, now, 'de')).toBe('–');
  });
});
