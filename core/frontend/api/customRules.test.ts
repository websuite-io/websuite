import { describe, expect, it } from 'vitest';
import cases from './customRules.cases.json';
import { RuleError, compileFormula, evaluate, matches, type Condition, type RuleType } from './customRules';

/**
 * Dieselben Fälle wie am Server (`core/backend/database/test_custom_rules.py`) - Browser und
 * Server müssen dasselbe ergeben, sonst zeigt das Formular etwas anderes, als gespeichert wird.
 */

const types = cases.types as Record<string, RuleType>;

type FormulaCase = { formula?: string; repeat?: [string, number, string]; record?: Record<string, unknown>; result?: unknown; error?: string };

const sourceOf = (c: FormulaCase) => (c.repeat ? c.repeat[0].repeat(c.repeat[1]) + c.repeat[2] : c.formula!);

describe('gemeinsame Bedingungen', () => {
  for (const c of cases.conditions) {
    it(JSON.stringify(c.condition)?.slice(0, 60) ?? 'null', () => {
      expect(matches(c.condition as Condition | null, c.record as Record<string, unknown>, types)).toBe(c.result);
    });
  }
});

describe('gemeinsame Ausdrücke', () => {
  for (const c of cases.formulas as FormulaCase[]) {
    const source = sourceOf(c);
    it(source.slice(0, 40), () => {
      if (c.error) {
        let caught: unknown;
        try {
          compileFormula(source, types);
        } catch (e) {
          caught = e;
        }
        expect(caught).toBeInstanceOf(RuleError);
        expect((caught as RuleError).code).toBe(c.error);
      } else {
        expect(evaluate(compileFormula(source, types), c.record ?? {})).toBe(c.result);
      }
    });
  }
});

describe('Grenzen', () => {
  it.each(['('.repeat(5000) + '1' + ')'.repeat(5000), '-'.repeat(5000) + '1', '1+'.repeat(5000) + '1', 'x'.repeat(100000)])(
    'große Eingaben enden mit Fehler statt Stapelüberlauf',
    (source) => {
      expect(() => compileFormula(source, types)).toThrow(RuleError);
    }
  );

  it('ändert die Zeile nicht', () => {
    const record = { x_menge: 2, x_name: 'A' };
    evaluate(compileFormula('concat(x_name, x_menge * 2)', types), record);
    expect(record).toEqual({ x_menge: 2, x_name: 'A' });
  });
});
