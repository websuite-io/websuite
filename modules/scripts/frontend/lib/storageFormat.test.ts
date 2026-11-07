import { describe, expect, it } from 'vitest';
import { formatBytes } from './storageFormat';

describe('formatBytes', () => {
  it('rechnet in Einheiten und schreibt das Komma der Sprache', () => {
    expect(formatBytes(0, 'de')).toBe('0 B');
    expect(formatBytes(1536, 'de')).toBe('1,5 KB');
    expect(formatBytes(1536, 'en')).toBe('1.5 KB');
    expect(formatBytes(5 * 1024 * 1024, 'en')).toBe('5 MB');
  });
});
