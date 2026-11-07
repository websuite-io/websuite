import { describe, expect, it } from 'vitest';
import { documentUrl, formatSize } from './documents';

describe('Dokumente im Portal', () => {
  it('nennt Größen in Worten', () => {
    expect(formatSize(812)).toBe('812 B');
    expect(formatSize(14 * 1024)).toBe('14 KB');
    expect(formatSize(3.2 * 1024 * 1024, 'de')).toBe('3,2 MB');
  });

  it('lädt herunter oder zeigt an', () => {
    expect(documentUrl('a')).toBe('/api/portal/documents/a/file');
    expect(documentUrl('a', true)).toBe('/api/portal/documents/a/file?download=true');
  });
});
