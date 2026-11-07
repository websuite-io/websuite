import { describe, expect, it } from 'vitest';
import { countHealth, healthLook, taskLabel } from './health';

describe('Zustand', () => {
  it('unbekannte Zustände sehen aus wie „unbekannt“', () => {
    expect(healthLook(undefined).label).toBe('libreworkspace.health.unknown');
    expect(healthLook('kaputt' as never).label).toBe('libreworkspace.health.unknown');
  });

  it('nur Abweichungen sind eine Markierung wert', () => {
    expect(healthLook('running').alarming).toBe(false);
    expect(healthLook('failed').alarming).toBe(true);
  });

  it('zählt je Zustand', () => {
    const counts = countHealth({
      a: { health: 'running' },
      b: { health: 'running' },
      c: { health: 'failed' },
      d: { health: 'seltsam' as never }
    });
    expect(counts).toEqual({ running: 2, degraded: 0, stopped: 0, failed: 1, unknown: 1 });
  });
});

describe('Aufgaben', () => {
  it('benennt die Zustände', () => {
    expect(taskLabel('queued', null)).toBe('libreworkspace.ws.progress.waiting');
    expect(taskLabel('running', null)).toBe('libreworkspace.ws.tasks.running');
    expect(taskLabel('completed', true)).toBe('libreworkspace.ws.progress.done');
    expect(taskLabel('completed', false)).toBe('libreworkspace.ws.tasks.failed');
    expect(taskLabel('completed', false, true)).toBe('libreworkspace.ws.tasks.cancelled');

  });
});
