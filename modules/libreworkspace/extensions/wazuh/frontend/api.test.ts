import { describe, expect, it } from 'vitest';
import { agentDot, levelTone, wazuhDate } from './api';

describe('Wazuh', () => {
  it('teilt Stufen in drei Farben', () => {
    expect([0, 6, 7, 11, 12, 15].map(levelTone)).toEqual(['low', 'low', 'medium', 'medium', 'high', 'high']);
  });

  it('liest die Zeit aus Wazuh', () => {
    expect(wazuhDate('2026-10-30T10:05:00.000+0000')?.toISOString()).toBe('2026-10-30T10:05:00.000Z');
    expect(wazuhDate('2026-10-30T10:05:00Z')?.toISOString()).toBe('2026-10-30T10:05:00.000Z');
    expect(wazuhDate('kaputt')).toBeNull();
    expect(wazuhDate('')).toBeNull();
  });

  it('zeigt den Agenten als Punkt', () => {
    expect(agentDot('active')).toBe('bg-success');
    expect(agentDot('disconnected')).toBe('bg-destructive');
    expect(agentDot(undefined)).toBe('bg-muted-foreground/40');
  });
});
