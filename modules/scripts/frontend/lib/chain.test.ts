import { describe, it, expect } from 'vitest';
import { chainReach, chainState, chainText, SECURE_SCORE } from './chain';
import { buildTree } from './scriptTree';
import type { LearningProgress, ScriptSection } from '#modules/scripts/frontend/types.ts';

const section = (id: string, order: number, text = `Text ${id}.`): ScriptSection => ({
  id,
  script_id: 's',
  section_text: text,
  section_order: order,
  created_at: ''
});

const SECTIONS = [section('a', 1), section('b', 2), section('c', 3)];

const progressFor = (scores: Record<string, number>) =>
  new Map<string, LearningProgress>(
    Object.entries(scores).map(([id, score]) => [
      id,
      {
        id: `p-${id}`,
        user_id: 'u',
        section_id: id,
        reliability_score: score,
        last_practiced: ''
      }
    ])
  );

const tree = () => buildTree(null, SECTIONS, []);

describe('chainReach', () => {
  it('counts only the leading run of secure passages', () => {
    expect(chainReach(SECTIONS, progressFor({ a: 15, b: 15, c: 15 }))).toBe(3);
    expect(chainReach(SECTIONS, progressFor({ a: 15, b: 15 }))).toBe(2);
  });

  it('stops at a gap - a chain with a hole is not a chain', () => {
    expect(chainReach(SECTIONS, progressFor({ a: 15, b: 3, c: 15 }))).toBe(1);
  });

  it('is zero while nothing is secure', () => {
    expect(chainReach(SECTIONS, progressFor({ a: SECURE_SCORE - 1 }))).toBe(0);
  });
});

describe('chainState', () => {
  it('asks for the first passage alone once it is secure', () => {
    const state = chainState(tree(), progressFor({ a: 15 }), 0, 3);
    expect(state.path.map((s) => s.id)).toEqual(['a']);
    expect(state.locked).toBe(false);
    expect(state.complete).toBe(false);
  });

  it('grows by one passage per run', () => {
    const progress = progressFor({ a: 15, b: 15, c: 15 });
    expect(chainState(tree(), progress, 1, 3).path.map((s) => s.id)).toEqual(['a', 'b']);
    expect(chainState(tree(), progress, 2, 3).path.map((s) => s.id)).toEqual(['a', 'b', 'c']);
  });

  it('never asks for more than is secure', () => {
    // Recited two before, but only one passage is secure now.
    const state = chainState(tree(), progressFor({ a: 15 }), 2, 3);
    expect(state.path.map((s) => s.id)).toEqual(['a']);
  });

  it('is locked while nothing is secure', () => {
    const state = chainState(tree(), progressFor({}), 0, 3);
    expect(state.locked).toBe(true);
    expect(state.path).toEqual([]);
  });

  it('knows when the run covers the whole script', () => {
    const state = chainState(tree(), progressFor({ a: 15, b: 15, c: 15 }), 2, 3);
    expect(state.complete).toBe(true);
  });

  it('follows the tree through a fork, taking the first answer', () => {
    const branches = [
      { id: 'b1', user_id: 'u', script_id: 's', from_section_id: 'a', to_section_id: 'c', label: 'ja', position: 1 },
      { id: 'b2', user_id: 'u', script_id: 's', from_section_id: 'a', to_section_id: 'b', label: 'nein', position: 2 }
    ];
    const branching = buildTree(null, SECTIONS, branches);
    const state = chainState(branching, progressFor({ a: 15, c: 15 }), 1, 3);

    expect(state.path.map((s) => s.id)).toEqual(['a', 'c']);
  });
});

describe('chainText', () => {
  it('joins the passages and drops the stage directions', () => {
    const withNote = [section('a', 1, 'Hallo. # warten #'), section('b', 2, 'Und weiter.')];
    expect(chainText(withNote)).toBe('Hallo. Und weiter.');
  });
});
