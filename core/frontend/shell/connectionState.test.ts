import { describe, expect, it } from 'vitest';
import { needsProbe, nextStatus, type ConnectionEvent, type ConnectionStatus } from './connectionState';

function run(start: ConnectionStatus, ...events: ConnectionEvent[]): ConnectionStatus {
  return events.reduce(nextStatus, start);
}

describe('Verbindungszustand', () => {
  it('Abbruch, Rückkehr, Beruhigung', () => {
    expect(run('ok', 'down')).toBe('lost');
    expect(run('ok', 'down', 'up')).toBe('restored');
    expect(run('ok', 'down', 'up', 'settled')).toBe('ok');
  });

  it('eine Antwort ohne vorherigen Abbruch ändert nichts', () => {
    expect(run('ok', 'up')).toBe('ok');
    expect(run('ok', 'settled')).toBe('ok');
  });

  it('ein angekündigter Neustart bleibt blau, auch wenn Anfragen scheitern', () => {
    expect(run('ok', 'restart', 'down', 'down')).toBe('restarting');
    expect(run('ok', 'restart', 'down', 'up')).toBe('restored');
  });

  it('bricht die Verbindung während „wieder verbunden“ erneut ab, wird es wieder rot', () => {
    expect(run('ok', 'down', 'up', 'down')).toBe('lost');
    expect(run('ok', 'down', 'up', 'down', 'settled')).toBe('lost');
  });

  it('abgefragt wird nur ohne Verbindung', () => {
    expect(needsProbe('lost')).toBe(true);
    expect(needsProbe('restarting')).toBe(true);
    expect(needsProbe('ok')).toBe(false);
    expect(needsProbe('restored')).toBe(false);
  });
});
