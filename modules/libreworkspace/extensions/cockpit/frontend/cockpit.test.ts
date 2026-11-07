import { describe, expect, it } from 'vitest';
import { areaUrl, status } from './cockpit.svelte';

describe('Cockpit', () => {
  it('springt nur auf https', () => {
    expect(areaUrl('https://cockpit.example.org', 'terminal')).toBe('https://cockpit.example.org/system/terminal');
    expect(areaUrl('https://cockpit.example.org/', 'storage')).toBe('https://cockpit.example.org/storage');
    expect(areaUrl('http://cockpit.example.org', 'terminal')).toBeUndefined();
    expect(areaUrl('javascript:alert(1)', 'terminal')).toBeUndefined();
    expect(areaUrl('', 'terminal')).toBeUndefined();
  });
  it('liest den Zustand', () => {
    const pcp = { pmcd: true, pmlogger: true, pmproxy: null };
    expect(status(null)).toBe('unknown');
    expect(status({ url: '', state: null, state_error: 'alt' })).toBe('unknown');
    expect(status({ url: '', state: { installed: false, active: false, listening: false, pcp }, state_error: '' })).toBe('missing');
    expect(status({ url: '', state: { installed: true, active: true, listening: false, pcp }, state_error: '' })).toBe('down');
    expect(status({ url: '', state: { installed: true, active: true, listening: true, pcp }, state_error: '' })).toBe('ok');
  });
});
