import { describe, expect, it } from 'vitest';
import { compareVersions, latestChanges, pendingChanges, splitArea, splitTitle, type Changes } from './whatsNew';

const changes: Changes = {
  crm: {
    '0.3': { items: [{ kind: 'new', text: 'NocoDB' }], page: 'module/crm/roadmap/v0-3/' },
    '0.4': { items: [{ kind: 'new', text: 'Anrufe' }], page: 'module/crm/roadmap/v0-4/' },
    '0.5': { items: [{ kind: 'new', text: 'Zukunft' }], page: 'module/crm/roadmap/v0-5/' }
  },
  scripts: { '0.11': { items: [{ kind: 'new', text: 'Bedeutung' }], page: 'module/skript/roadmap/v0-11/' } },
  core: { '1.3': { items: [{ kind: 'changed', text: 'Core' }], page: 'roadmap/v1-3/' } }
};

describe('Was ist neu', () => {
  it('vergleicht Versionen mit und ohne dritte Stelle', () => {
    expect(compareVersions('0.4', '0.4.0')).toBe(0);
    expect(compareVersions('0.11', '0.9')).toBeGreaterThan(0);
    expect(compareVersions('1.0.2', '1.3')).toBeLessThan(0);
  });

  it('zeigt, was seit dem Gesehenen dazukam - nicht mehr, nicht Künftiges', () => {
    const pending = pendingChanges(changes, { crm: '0.4.0', scripts: '0.11.0', core: '1.3.0' }, { crm: '0.2.0', scripts: '0.11.0', core: '1.0.2' });
    expect(pending.map((p) => `${p.part} ${p.version}`)).toEqual(['core 1.3', 'crm 0.4', 'crm 0.3']);
  });

  it('nie gesehen heisst: keine Geschichte', () => {
    expect(pendingChanges(changes, { crm: '0.4.0' }, {})).toEqual([]);
  });

  it('das Neueste je Teil', () => {
    expect(latestChanges(changes, { crm: '0.4.0', scripts: '0.11.0' }).map((p) => `${p.part} ${p.version}`)).toEqual(['crm 0.4', 'scripts 0.11']);
  });

  it('liest die kurze Überschrift aus dem fetten Anfang', () => {
    expect(splitTitle('**Fragen im Portal:** Ein Chat unten rechts.')).toEqual({ title: 'Fragen im Portal', text: 'Ein Chat unten rechts.' });
    expect(splitTitle('**Gesundheit** – alle Apps mit **ihren** Diensten')).toEqual({ title: 'Gesundheit', text: 'alle Apps mit ihren Diensten' });
    expect(splitTitle('Ohne Überschrift, mit **fett** mittendrin')).toEqual({ title: '', text: 'Ohne Überschrift, mit fett mittendrin' });
  });

  it('trennt die Zeilen fürs Backend ab', () => {
    const { main, backend } = splitArea([{ kind: 'new', text: 'A' }, { kind: 'new', text: 'B', area: 'backend' }, { kind: 'fixed', text: 'C' }]);
    expect(main.map((i) => i.text)).toEqual(['A', 'C']);
    expect(backend.map((i) => i.text)).toEqual(['B']);
  });
});
