import { describe, expect, it } from 'vitest';
import { toCsv } from './api';

describe('Export', () => {
  it('schützt vor Formeln und Anführungszeichen', () => {
    const csv = toCsv(['a', 'b'], [['=HYPERLINK("x")', 'rm -rf "/"'], ['-1', null], ['@x', true]]);
    expect(csv).toBe('"a";"b"\r\n"\'=HYPERLINK(""x"")";"rm -rf ""/"""\r\n"\'-1";""\r\n"\'@x";"true"\r\n');
  });
});
