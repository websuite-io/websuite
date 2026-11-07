import { describe, expect, it } from 'vitest';
import { collectSetupSteps, SetupStepRegistryError, type SetupStepDefinition } from './setupSteps';

const load = async () => ({ default: (() => {}) as never });
const step = (id: string, order?: number): SetupStepDefinition => ({ id, title: id, order, load });

describe('collectSetupSteps', () => {
  it('sortiert nach order, bei Gleichstand nach Anmeldung', () => {
    const steps = collectSetupSteps([
      { id: 'a', setupSteps: [step('a.eins'), step('a.zwei', 10)] },
      { id: 'b', setupSteps: [step('b.eins')] }
    ]);
    expect(steps.map((s) => s.id)).toEqual(['a.zwei', 'a.eins', 'b.eins']);
    expect(steps[0].module).toBe('a');
  });

  it('nimmt nur Schritte unter der eigenen Kennung, keinen doppelt', () => {
    expect(() => collectSetupSteps([{ id: 'a', setupSteps: [step('b.x')] }])).toThrow(SetupStepRegistryError);
    expect(() =>
      collectSetupSteps([{ id: 'a', setupSteps: [step('a.x'), step('a.x')] }])
    ).toThrow(/schon angemeldet/);
  });
});
