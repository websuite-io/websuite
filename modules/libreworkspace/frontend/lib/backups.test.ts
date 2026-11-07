import { describe, expect, it } from 'vitest';
import { archiveLabel, formatSize } from './backups';

describe('Sicherungen', () => {
  it('liest Datum und Teil aus dem Namen eines Archivs', () => {
    expect(archiveLabel('2026-10-19-data')).toEqual({ date: '19.10.2026', part: 'data' });
    expect(archiveLabel('2026-10-19-system')).toEqual({ date: '19.10.2026', part: 'system' });
    expect(archiveLabel('anders')).toEqual({ date: 'anders', part: '' });
  });

  it('zeigt Größen lesbar', () => {
    expect(formatSize(null)).toBe('');
    expect(formatSize(500)).toBe('500 B');
    expect(formatSize(3 * 1024 ** 3)).toBe('3.0 GB');
  });
});
