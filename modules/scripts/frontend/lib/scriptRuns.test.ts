import { describe, expect, it } from 'vitest';
import { isFullSpokenRun, runMessage, runProgress, RUN_GOAL } from './scriptRuns';

describe('runProgress', () => {
  it('beginnt bei null', () => {
    expect(runProgress(0)).toEqual({ count: 0, goal: RUN_GOAL, percent: 0, reached: false });
  });
  it('rechnet den Anteil am Ziel', () => {
    expect(runProgress(37).percent).toBe(37);
  });
  it('ist beim Ziel erreicht', () => {
    expect(runProgress(100).reached).toBe(true);
  });
  it('zählt über das Ziel hinaus, der Balken bleibt voll', () => {
    const p = runProgress(112);
    expect(p.count).toBe(112);
    expect(p.percent).toBe(100);
  });
  it('macht aus Unsinn null statt NaN', () => {
    expect(runProgress(Number.NaN).count).toBe(0);
    expect(runProgress(-3).count).toBe(0);
  });
});

describe('runMessage', () => {
  it('nennt den Stand', () => {
    expect(runMessage(38)).toEqual({ key: 'scripts.runs.progress', vars: { count: 38, goal: 100 } });
  });
  it('feiert das Ziel einmal', () => {
    expect(runMessage(100).key).toBe('scripts.runs.goalReached');
  });
  it('zählt danach weiter', () => {
    expect(runMessage(101)).toEqual({ key: 'scripts.runs.beyondGoal', vars: { count: 101, goal: 100 } });
  });
});

describe('isFullSpokenRun', () => {
  const ganz = { startCursor: 0, cursor: 120, totalWords: 120, openBranches: 0 };
  it('zählt einen Lauf vom ersten bis zum letzten Wort', () => {
    expect(isFullSpokenRun(ganz)).toBe(true);
  });
  it('nicht, wenn er mitten im Text begann', () => {
    expect(isFullSpokenRun({ ...ganz, startCursor: 40 })).toBe(false);
  });
  it('nicht, wenn er vor dem Ende angehalten wurde', () => {
    expect(isFullSpokenRun({ ...ganz, cursor: 80 })).toBe(false);
  });
  it('nicht, wenn am Ende noch eine Verzweigung offen ist', () => {
    expect(isFullSpokenRun({ ...ganz, openBranches: 2 })).toBe(false);
  });
  it('nicht bei einem leeren Skript', () => {
    expect(isFullSpokenRun({ startCursor: 0, cursor: 0, totalWords: 0, openBranches: 0 })).toBe(false);
  });
});
