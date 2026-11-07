import { describe, it, expect } from 'vitest';
import {
  LADDER_MIN,
  CLEAN_RUNS_TO_ADVANCE,
  nextReview,
  isDue,
  overdueDays,
  dueQueue,
  weakestScore,
  nextChannel,
  interleave
} from './review';

const NOW = new Date('2026-03-10T09:00:00.000Z');
const minutesAfter = (iso: string) => (Date.parse(iso) - NOW.getTime()) / 60_000;

describe('nextReview', () => {
  it('keeps a passage due now until the criterion is met', () => {
    const first = nextReview({ score: 0 }, false, NOW);
    expect(first.cleanStreak).toBe(1);
    expect(first.advanced).toBe(false);
    expect(minutesAfter(first.dueAt)).toBe(0);
  });

  it('climbs one rung on the second clean run in a row', () => {
    const first = nextReview({ score: 4 }, false, NOW);
    const second = nextReview({ score: 4, ...toState(first) }, false, NOW);

    expect(CLEAN_RUNS_TO_ADVANCE).toBe(2);
    expect(second.advanced).toBe(true);
    expect(second.cleanStreak).toBe(0);
    expect(second.intervalMin).toBe(20);
    expect(minutesAfter(second.dueAt)).toBe(20);
  });

  it('starts inside the day rather than tomorrow', () => {
    // sofort -> 20 Minuten -> 3 Stunden -> erst dann ein Tag
    expect(LADDER_MIN.slice(0, 4)).toEqual([0, 20, 180, 1440]);
  });

  it('walks up the ladder over repeated criteria', () => {
    let state = { score: 15, intervalMin: undefined as number | undefined, cleanStreak: 0 };
    const reached: number[] = [];

    for (let i = 0; i < 6; i++) {
      const once = nextReview(state, false, NOW);
      const twice = nextReview({ score: 15, ...toState(once) }, false, NOW);
      reached.push(twice.intervalMin);
      state = { score: 15, ...toState(twice) };
    }

    expect(reached).toEqual([20, 180, 1440, 4320, 10080, 30240]);
  });

  it('does not let a barely known passage disappear for weeks', () => {
    let state = { score: 2, intervalMin: undefined as number | undefined, cleanStreak: 0 };

    for (let i = 0; i < 6; i++) {
      const once = nextReview(state, false, NOW);
      const twice = nextReview({ score: 2, ...toState(once) }, false, NOW);
      state = { score: 2, ...toState(twice) };
    }

    expect(state.intervalMin).toBe(1440); // ein Tag, nicht drei Wochen
  });

  it('drops back and counts a lapse on a mistake', () => {
    const slip = nextReview({ score: 15, intervalMin: 30240, cleanStreak: 1, lapses: 2 }, true, NOW);

    expect(slip.cleanStreak).toBe(0);
    expect(slip.lapses).toBe(3);
    expect(slip.intervalMin).toBe(20);
    expect(minutesAfter(slip.dueAt)).toBe(0);
  });

  it('breaks a streak, so two clean runs must be consecutive', () => {
    const clean = nextReview({ score: 8 }, false, NOW);
    const slip = nextReview({ score: 8, ...toState(clean) }, true, NOW);
    const afterSlip = nextReview({ score: 8, ...toState(slip) }, false, NOW);

    expect(afterSlip.advanced).toBe(false);
    expect(afterSlip.cleanStreak).toBe(1);
  });
});

function toState(outcome: { intervalMin: number; cleanStreak: number; lapses: number }) {
  return {
    intervalMin: outcome.intervalMin,
    cleanStreak: outcome.cleanStreak,
    lapses: outcome.lapses
  };
}

describe('isDue', () => {
  it('treats a passage that was never scheduled as due', () => {
    expect(isDue({}, NOW)).toBe(true);
    expect(isDue({ due_at: undefined }, NOW)).toBe(true);
  });

  it('is due exactly at the appointment', () => {
    expect(isDue({ due_at: NOW.toISOString() }, NOW)).toBe(true);
  });

  it('is not due a minute early', () => {
    expect(isDue({ due_at: '2026-03-10T09:01:00.000Z' }, NOW)).toBe(false);
  });

  it('survives a broken timestamp by asking for the passage', () => {
    expect(isDue({ due_at: 'irgendwas' }, NOW)).toBe(true);
  });
});

describe('overdueDays', () => {
  it('counts whole days only', () => {
    expect(overdueDays({ due_at: '2026-03-08T09:00:00.000Z' }, NOW)).toBe(2);
    expect(overdueDays({ due_at: '2026-03-10T08:00:00.000Z' }, NOW)).toBe(0);
    expect(overdueDays({ due_at: '2026-03-12T09:00:00.000Z' }, NOW)).toBe(0);
  });
});

describe('dueQueue', () => {
  it('puts the longest overdue first and leaves out what is not due', () => {
    const rows = [
      { id: 'bald', due_at: '2026-03-10T08:59:00.000Z' },
      { id: 'spaeter', due_at: '2026-03-11T09:00:00.000Z' },
      { id: 'lange', due_at: '2026-03-01T09:00:00.000Z' },
      { id: 'nie', due_at: undefined }
    ];

    expect(dueQueue(rows, NOW).map((r) => r.id)).toEqual(['nie', 'lange', 'bald']);
  });
});

describe('weakestScore / nextChannel', () => {
  it('treats a missing spoken score as zero', () => {
    expect(weakestScore({ reliability_score: 15 })).toBe(0);
    expect(weakestScore({ reliability_score: 15, speech_score: 9 })).toBe(9);
  });

  it('sends the learner to typing first and to speaking once typing is safe', () => {
    expect(nextChannel({ reliability_score: 9, speech_score: 0 })).toBe('typed');
    expect(nextChannel({ reliability_score: 15, speech_score: 0 })).toBe('spoken');
  });
});

describe('interleave', () => {
  it('rotates between groups and keeps each order', () => {
    expect(interleave([['a1', 'a2', 'a3'], ['b1', 'b2']])).toEqual([
      'a1',
      'b1',
      'a2',
      'b2',
      'a3'
    ]);
  });

  it('copes with empty groups and no groups at all', () => {
    expect(interleave([[], ['b1']])).toEqual(['b1']);
    expect(interleave([])).toEqual([]);
  });
});
