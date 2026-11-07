import { afterEach, beforeAll, describe, expect, it } from 'vitest';
import { modules } from '#core/shell/registry.svelte.ts';
import type { RunFeedbackProps } from '#modules/scripts/public/index.ts';
import { requestBody, wasSpoken } from './api';
import { register } from './extension';

beforeAll(() => register());
afterEach(() => modules.setAvailable(null));

const run: RunFeedbackProps = {
  scriptId: 's1',
  sectionIds: ['a', 'b'],
  words: [
    { word: 'Guten', status: 'correct' },
    { word: 'Tag', status: 'approximate' },
    { word: 'hier', status: 'skipped' }
  ],
  extra: ['äh'],
  seconds: 4
};

/** Aus heißt aus (`scripts.coach`): abgeschaltet füllt niemand den Platz in der Sprechübung. */
describe('scripts.coach', () => {
  it('an: der Platz nach dem Durchgang hat den Knopf', () => {
    modules.setAvailable(['scripts', 'ki', 'scripts.coach']);
    expect(modules.contributions('scripts.run.feedback').map((c) => c.id)).toEqual(['scripts.coach']);
  });

  it('aus: der Platz bleibt leer', () => {
    modules.setAvailable(['scripts', 'ki']);
    expect(modules.contributions('scripts.run.feedback')).toEqual([]);
  });

  it('schickt nur den Wortvergleich - Kennungen, Wörter mit Stand, Zusätzliches, Dauer', () => {
    const body = requestBody(run);
    expect(Object.keys(body).sort()).toEqual(['extra', 'script_id', 'seconds', 'section_ids', 'words']);
    expect(body.words).toEqual(run.words);
    expect(JSON.stringify(body)).not.toMatch(/blob|audio|video/i);
  });

  it('ohne gesprochenes Wort gibt es nichts zu besprechen', () => {
    expect(wasSpoken(run)).toBe(true);
    expect(wasSpoken({ ...run, words: run.words.map((w) => ({ ...w, status: 'pending' as const })) })).toBe(false);
  });
});
