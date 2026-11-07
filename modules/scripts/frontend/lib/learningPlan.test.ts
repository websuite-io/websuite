import { describe, expect, it } from 'vitest';
import { dueQueue, isDue, LADDER_MIN, nextReview, type ReviewState } from './review';

/**
 * Der Lernplan über mehrere Tage (1.0, Tests der Wege): ein Abschnitt wird an jedem Tag geübt, an
 * dem er fällig ist - der Plan muss ihn nach oben tragen, nach einem Fehler zurückholen und dabei
 * nie für Wochen verschwinden lassen, solange er nicht sicher sitzt.
 */
const DAY = 86_400_000;
const start = new Date('2026-11-02T09:00:00Z');

interface Passage extends ReviewState {
  due_at?: string;
}

/** Ein Übungstag: alles Fällige zweimal fehlerfrei (oder mit Fehler), wie in einer Sitzung. */
function practiseDay(passages: Passage[], day: number, errorsOn: Set<number> = new Set()) {
  const now = new Date(start.getTime() + day * DAY);
  const queue = dueQueue<Passage>(passages, now);
  for (const passage of queue) {
    for (let run = 0; run < 2; run++) {
      const outcome = nextReview(passage, errorsOn.has(day) && run === 0, now);
      passage.intervalMin = outcome.intervalMin;
      passage.cleanStreak = outcome.cleanStreak;
      passage.lapses = outcome.lapses;
      passage.due_at = outcome.dueAt;
      if (!isDue({ due_at: outcome.dueAt }, now)) break;
    }
  }
  return queue.length;
}

describe('Lernplan über mehrere Tage', () => {
  it('ein sicherer Abschnitt wird seltener fällig - die Abstände wachsen', () => {
    const passage: Passage = { score: 15 };
    const practised: number[] = [];
    for (let day = 0; day < 40; day++) {
      if (practiseDay([passage], day)) practised.push(day);
    }
    // Erst täglich, dann mit wachsendem Abstand - nie jeden Tag über sechs Wochen.
    expect(practised[0]).toBe(0);
    expect(practised.length).toBeLessThan(15);
    const gaps = practised.slice(1).map((day, i) => day - practised[i]);
    expect(gaps[gaps.length - 1]).toBeGreaterThanOrEqual(gaps[0]);
  });

  it('ein Fehler holt den Abschnitt zurück und zählt einen Rückfall', () => {
    const passage: Passage = { score: 15 };
    for (let day = 0; day < 10; day++) practiseDay([passage], day);
    const before = passage.intervalMin ?? 0;
    // Am nächsten Tag, an dem er fällig ist, geht es einmal schief.
    let day = 10;
    while (!isDue(passage, new Date(start.getTime() + day * DAY))) day++;
    practiseDay([passage], day, new Set([day]));
    expect(passage.lapses).toBe(1);
    expect(passage.intervalMin).toBeLessThan(before);
  });

  it('ein schwacher Abschnitt verschwindet nie für Wochen', () => {
    const passage: Passage = { score: 3 };
    for (let day = 0; day < 30; day++) practiseDay([passage], day);
    expect(passage.intervalMin).toBeLessThan(LADDER_MIN[LADDER_MIN.length - 1]);
  });

  it('viele Skripte: die Warteschlange bleibt schnell', () => {
    // 500 Skripte zu je 20 Abschnitten - ein großer Kunde.
    const passages: Passage[] = Array.from({ length: 10_000 }, (_, i) => ({
      score: i % 16,
      due_at: i % 3 ? new Date(start.getTime() - (i % 7) * DAY).toISOString() : undefined
    }));
    const t0 = performance.now();
    const queue = dueQueue<Passage>(passages, start);
    expect(queue.length).toBe(10_000);
    expect(performance.now() - t0).toBeLessThan(200);
  });
});
