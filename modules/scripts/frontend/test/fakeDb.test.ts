import 'fake-indexeddb/auto';
import { describe, it, expect, beforeEach } from 'vitest';
import { clearAll, fakeDb, FAKE_USER_ID } from './fakeDb';
import { isDue } from '#modules/scripts/frontend/lib/review.ts';

/**
 * The storage layer had no tests at all, and it is the one piece where a
 * mistake does not show up as a broken build but as an empty dashboard.
 * These walk the exact query sequences the pages use.
 */

const supabase = fakeDb as any;

beforeEach(async () => {
  await clearAll();
});

async function seed() {
  const { data: script } = await supabase
    .from('scripts')
    .insert({ user_id: FAKE_USER_ID, title: 'Kaltakquise', description: null, tags: ['vertrieb'] })
    .select()
    .single();

  const { data: section } = await supabase
    .from('script_sections')
    .insert({
      script_id: script.id,
      section_order: 1,
      title: 'Einstieg',
      section_text: 'Hallo, hier ist Dustin.'
    })
    .select()
    .single();

  return { script, section };
}

describe('the dashboard query sequence', () => {
  it('finds a stored script again', async () => {
    const { script } = await seed();

    const { data, error } = await supabase
      .from('scripts')
      .select('*')
      .eq('user_id', FAKE_USER_ID)
      .order('updated_at', { ascending: false });

    expect(error).toBeFalsy();
    expect(data).toHaveLength(1);
    expect(data[0].id).toBe(script.id);
    expect(data[0].title).toBe('Kaltakquise');
  });

  it('still finds it with the new columns in the progress query', async () => {
    const { section } = await seed();

    const { data, error } = await supabase
      .from('learning_progress')
      .select('reliability_score, speech_score, due_at, section_id')
      .eq('user_id', FAKE_USER_ID)
      .in('section_id', [section.id]);

    // No progress yet is not an error - and a passage without a row is due.
    expect(error).toBeFalsy();
    expect(data ?? []).toEqual([]);
    expect(isDue({})).toBe(true);
  });

  it('keeps the script when a passage gains the new fields', async () => {
    const { script, section } = await seed();

    await supabase
      .from('script_sections')
      .update({
        title: 'Einstieg',
        section_text: 'Hallo, hier ist Dustin.',
        goal: 'Aufmerksamkeit gewinnen',
        grading: 'gist',
        key_words: ['hallo', 'dustin'],
        key_points: ['erst der Name', 'dann der Grund'],
        note: 'Einstieg ist zu lang'
      })
      .eq('id', section.id);

    const { data: scripts } = await supabase
      .from('scripts')
      .select('*')
      .eq('user_id', FAKE_USER_ID);
    const { data: sections } = await supabase
      .from('script_sections')
      .select('*')
      .eq('script_id', script.id);

    expect(scripts).toHaveLength(1);
    expect(sections).toHaveLength(1);
    expect(sections[0].goal).toBe('Aufmerksamkeit gewinnen');
    expect(sections[0].grading).toBe('gist');
    expect(sections[0].key_points).toEqual(['erst der Name', 'dann der Grund']);
    expect(sections[0].note).toBe('Einstieg ist zu lang');
  });

  it('writes and reads back the new progress fields', async () => {
    const { section } = await seed();

    await supabase.from('learning_progress').insert({
      user_id: FAKE_USER_ID,
      section_id: section.id,
      reliability_score: 3,
      speech_score: 0,
      clean_streak: 1,
      cue_level: 2,
      interval_min: 20,
      lapses: 0,
      due_at: new Date('2026-01-01T00:00:00.000Z').toISOString(),
      last_practiced: new Date().toISOString()
    });

    const { data } = await supabase
      .from('learning_progress')
      .select('*')
      .eq('user_id', FAKE_USER_ID)
      .eq('section_id', section.id)
      .maybeSingle();

    expect(data.cue_level).toBe(2);
    expect(data.due_at).toBe('2026-01-01T00:00:00.000Z');
    expect(isDue(data, new Date('2026-06-01T00:00:00.000Z'))).toBe(true);
  });
});
