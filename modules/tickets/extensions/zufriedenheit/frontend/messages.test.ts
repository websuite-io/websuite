import { describe, expect, it } from 'vitest';
import { de, en } from './messages';

describe('Texte der Zufriedenheit', () => {
  it('gibt es auf Deutsch und Englisch, mit denselben Platzhaltern', () => {
    expect(Object.keys(en).sort()).toEqual(Object.keys(de).sort());
    for (const key of Object.keys(de) as (keyof typeof de)[]) {
      const names = (text: string) => [...text.matchAll(/\{(\w+)\}/g)].map((m) => m[1]).sort();
      expect(names(en[key])).toEqual(names(de[key]));
    }
  });
});
