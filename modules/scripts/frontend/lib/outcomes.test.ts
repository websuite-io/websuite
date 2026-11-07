import { describe, it, expect } from 'vitest';
import { buildTree, continuationsFrom } from './scriptTree';
import { OUTCOMES, outcomeLabelKey, pathOutcomes } from './outcomes';
import { de, en } from '../messages';
import type { ScriptBranch, ScriptSection } from '#modules/scripts/frontend/types.ts';

function section(id: string, order: number, outcome = ''): ScriptSection {
  return { id, script_id: 'x', section_text: id, section_order: order, created_at: '', outcome } as ScriptSection;
}

function branch(id: string, from: string, to: string, label: string, position: number, outcome = ''): ScriptBranch {
  return {
    id, user_id: 'u', script_id: 'x', from_section_id: from, to_section_id: to, label, position, outcome
  } as ScriptBranch;
}

// hook -"Ja"-> bedarf -"Klingt gut" (interested)-> termin (appointment) -"Passt" (appointment)-> ende
//      \-"Kein Interesse" (not_interested)-> nein
//      \-"Läuft gut so"   (kein Wert)       -> nein
const tree = buildTree(
  { root_section_id: 'hook' },
  [section('hook', 1), section('bedarf', 2), section('termin', 3, 'appointment'), section('nein', 4, 'not_interested'), section('ende', 5)],
  [
    branch('b1', 'hook', 'bedarf', 'Ja', 0),
    branch('b2', 'hook', 'nein', 'Kein Interesse', 1, 'not_interested'),
    branch('b3', 'hook', 'nein', 'Läuft gut so', 2),
    branch('b4', 'bedarf', 'termin', 'Klingt gut', 0, 'interested'),
    branch('b5', 'termin', 'ende', 'Passt', 0, 'won')
  ]
);

describe('pathOutcomes', () => {
  it('sammelt Antworten und Abschnitte in der Reihenfolge des Gesprächs', () => {
    expect(pathOutcomes(tree, ['hook', 'bedarf', 'termin', 'ende'])).toEqual([
      { outcome: 'interested', source: 'branch', id: 'b4', step: 2 },
      { outcome: 'appointment', source: 'section', id: 'termin', step: 2 },
      { outcome: 'won', source: 'branch', id: 'b5', step: 3 }
    ]);
  });

  it('nimmt ohne gewählte Antwort die erste passende in der Reihenfolge der Knöpfe', () => {
    expect(pathOutcomes(tree, ['hook', 'nein']).map((o) => [o.source, o.id])).toEqual([
      ['branch', 'b2'],
      ['section', 'nein']
    ]);
  });

  it('nimmt die gewählte Antwort, wenn zwei zum selben Abschnitt führen', () => {
    expect(pathOutcomes(tree, ['hook', 'nein'], ['b3']).map((o) => o.id)).toEqual(['nein']);
  });

  it('übergeht eine gewählte Kennung, die nicht zum Schritt passt', () => {
    expect(pathOutcomes(tree, ['hook', 'nein'], ['b4'])[0].id).toBe('b2');
  });

  it('liefert für einen leeren Weg, unbekannte Abschnitte und ein lineares Skript nichts Falsches', () => {
    expect(pathOutcomes(tree, [])).toEqual([]);
    expect(pathOutcomes(tree, ['hook', 'gibtsnicht'])).toEqual([]);

    const linear = buildTree(null, [section('a', 1), section('b', 2, 'callback')], []);
    expect(pathOutcomes(linear, ['a', 'b'])).toEqual([{ outcome: 'callback', source: 'section', id: 'b', step: 1 }]);
  });

  it('gibt einen Schlüssel weiter, den der Editor nicht anbietet', () => {
    const own = buildTree(null, [section('a', 1, 'eigener_wert')], []);
    expect(pathOutcomes(own, ['a'])[0].outcome).toBe('eigener_wert');
  });
});

describe('continuationsFrom', () => {
  it('trägt die Bedeutung der Antwort mit, damit der Knopf sie kennt', () => {
    expect(continuationsFrom(tree, 'hook').map((c) => [c.label, c.outcome])).toEqual([
      ['Ja', ''],
      ['Kein Interesse', 'not_interested'],
      ['Läuft gut so', '']
    ]);
    const linear = buildTree(null, [section('a', 1), section('b', 2)], []);
    expect(continuationsFrom(linear, 'a')[0].outcome).toBe('');
  });
});

describe('OUTCOMES', () => {
  it('hat eindeutige Schlüssel und für jeden einen Text auf Deutsch und Englisch', () => {
    const values = OUTCOMES.map((o) => o.value);
    expect(new Set(values).size).toBe(values.length);
    for (const outcome of OUTCOMES) {
      expect(de[outcome.labelKey as keyof typeof de]).toBeTruthy();
      expect(en[outcome.labelKey as keyof typeof en]).toBeTruthy();
    }
  });

  it('findet den Textschlüssel, und für leer und unbekannt keinen', () => {
    expect(outcomeLabelKey('appointment')).toBe('scripts.outcome.appointment');
    expect(outcomeLabelKey('')).toBeNull();
    expect(outcomeLabelKey(null)).toBeNull();
    expect(outcomeLabelKey('eigener_wert')).toBeNull();
  });
});
