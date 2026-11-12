import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { LessonSaver, type SaveResult } from './saver.ts';

type Doc = { text: string };

function saver(send: (content: Doc, revision: number) => Promise<SaveResult<Doc>>) {
  const states: string[] = [];
  const s = new LessonSaver<Doc>(send, 1, { text: '' }, (state) => states.push(state), 100);
  return { s, states };
}

describe('Learn: automatisch speichern', () => {
  beforeEach(() => vi.useFakeTimers());
  afterEach(() => vi.useRealTimers());

  it('speichert nach der Pause, mit der bestätigten Revision, Gleiches nicht zweimal', async () => {
    const calls: [string, number][] = [];
    const { s, states } = saver(async (doc, revision) => (calls.push([doc.text, revision]), { ok: true, revision: revision + 1 }));
    s.schedule({ text: 'a' });
    s.schedule({ text: 'ab' });
    await vi.advanceTimersByTimeAsync(100);
    expect(calls).toEqual([['ab', 1]]);
    s.schedule({ text: 'ab' });
    await vi.advanceTimersByTimeAsync(100);
    expect(calls.length).toBe(1);
    s.schedule({ text: 'abc' });
    await s.flush();
    expect(calls).toEqual([['ab', 1], ['abc', 2]]);
    expect(states.at(-1)).toBe('saved');
  });

  it('höchstens ein Speichern gleichzeitig - was währenddessen kommt, geht danach', async () => {
    let release: () => void = () => {};
    const calls: string[] = [];
    const { s } = saver(async (doc, revision) => {
      calls.push(doc.text);
      if (doc.text === 'eins') await new Promise<void>((done) => (release = done));
      return { ok: true, revision: revision + 1 };
    });
    s.schedule({ text: 'eins' });
    const first = s.flush();
    s.schedule({ text: 'zwei' });
    const second = s.flush();
    expect(calls).toEqual(['eins']);
    release();
    await first;
    await second;
    expect(calls).toEqual(['eins', 'zwei']);
    expect(s.revision).toBe(3);
  });

  it('409: hält an, „Meine Fassung behalten“ schickt mit der Revision des Servers', async () => {
    const calls: [string, number][] = [];
    const { s } = saver(async (doc, revision) => {
      calls.push([doc.text, revision]);
      if (revision === 1) return { ok: false, conflict: { content: { text: 'fremd' }, revision: 5, updated_by_name: 'anna' } };
      return { ok: true, revision: revision + 1 };
    });
    s.schedule({ text: 'meins' });
    await s.flush();
    expect(s.state).toBe('conflict');
    s.schedule({ text: 'meins, weiter' });
    await vi.advanceTimersByTimeAsync(500);
    expect(calls.length).toBe(1); // angehalten
    await s.keepMine();
    expect(calls.at(-1)).toEqual(['meins, weiter', 5]);
    expect(s.state).toBe('saved');
  });

  it('409: „Neu laden“ übernimmt die Fassung des Servers', async () => {
    const { s } = saver(async () => ({ ok: false, conflict: { content: { text: 'fremd' }, revision: 7, updated_by_name: 'anna' } }));
    s.schedule({ text: 'meins' });
    await s.flush();
    expect(s.takeTheirs()).toEqual({ text: 'fremd' });
    expect(s.revision).toBe(7);
    expect(s.state).toBe('saved');
    expect(s.dirty).toBe(false);
  });

  it('Fehler: behält die lokale Fassung und versucht es beim nächsten Mal wieder', async () => {
    let fail = true;
    const calls: string[] = [];
    const { s } = saver(async (doc, revision) => {
      calls.push(doc.text);
      return fail ? { ok: false, error: 'zu groß' } : { ok: true, revision: revision + 1 };
    });
    s.schedule({ text: 'x' });
    await s.flush();
    expect(s.state).toBe('failed');
    expect(s.dirty).toBe(true);
    fail = false;
    await s.flush();
    expect(calls).toEqual(['x', 'x']);
    expect(s.state).toBe('saved');
  });
});
