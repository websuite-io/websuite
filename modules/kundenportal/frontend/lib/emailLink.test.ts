import { describe, expect, it } from 'vitest';
import { secretFromHash } from './emailLink';

describe('secretFromHash', () => {
  it('nimmt nur #email=…', () => {
    expect(secretFromHash('#email=abc')).toBe('abc');
    expect(secretFromHash('#andere=abc')).toBe('');
    expect(secretFromHash('')).toBe('');
  });
  it('begrenzt die Länge', () => {
    expect(secretFromHash('#email=' + 'x'.repeat(500))).toHaveLength(200);
  });
});
