import { describe, it, expect } from 'vitest';
import type { Script, ScriptBranch, ScriptSection } from '#modules/scripts/frontend/types.ts';
import { parseImport, type ImportedScript } from './scriptImport';
import { exportFileName, scriptToOutline } from './scriptExport';

/**
 * Export und Import müssen dasselbe meinen.
 *
 * Ein Skript geht nach Word hinaus, wird dort geändert und kommt zurück - das
 * ist der Arbeitsablauf, nicht die Ausnahme. Wenn dabei die Struktur wandert,
 * hängen Antworten nach jeder Runde an anderen Stellen, und niemand sieht es,
 * bis das Üben falsche Knöpfe zeigt.
 */

function section(
  id: string,
  order: number,
  title: string,
  text: string,
  goal?: string
): ScriptSection {
  return {
    id,
    script_id: 'x',
    section_order: order,
    section_text: text,
    created_at: '',
    title,
    goal: goal ?? null
  };
}

function branch(id: string, from: string, to: string, label: string, position: number): ScriptBranch {
  return {
    id,
    user_id: 'u',
    script_id: 'x',
    from_section_id: from,
    to_section_id: to,
    label,
    position
  };
}

const script: Script = {
  id: 'x',
  user_id: 'u',
  title: 'Entscheider-Script',
  description: 'Langsam reden - Lächeln\nATTITUDE: Präsenz',
  created_at: '',
  updated_at: '',
  root_section_id: 's1',
  current_version: '1.2-beta'
};

const sections = [
  section(
    's1',
    1,
    '1. Script',
    'Hallo {Herr/Frau Nachname}.\n# Kurze Pause\nWie lautet denn Ihre E-Mail-Adresse?',
    'E-Mail-Adresse bekommen'
  ),
  section('s2', 2, 'Gibt die Mail', 'Super, bis gleich! # Auflegen'),
  section('s3', 3, 'Keine Zeit', 'Wann darf ich wieder anrufen?'),
  section('s4', 4, 'Nennt einen Termin', 'Perfekt, ich notiere das.')
];

const branches = [
  branch('b1', 's1', 's2', 'Gibt die Mail', 0),
  branch('b2', 's1', 's3', 'Keine Zeit', 1),
  branch('b3', 's3', 's4', 'Nennt einen Termin', 0)
];

/** Was am Baum hängt, ohne die Schlüssel - die sind bei jedem Lauf andere. */
function shape(parsed: ImportedScript) {
  const byKey = new Map(parsed.sections.map((s) => [s.key, s]));
  return {
    sections: parsed.sections.map((s) => ({ title: s.title, text: s.text })),
    branches: parsed.branches.map((b) => ({
      from: byKey.get(b.from)?.title,
      to: byKey.get(b.to)?.title,
      label: b.label
    }))
  };
}

const EXPECTED = {
  sections: [
    {
      title: '1. Script',
      text: 'Hallo {Herr/Frau Nachname}.\n# Kurze Pause\nWie lautet denn Ihre E-Mail-Adresse?'
    },
    { title: 'Gibt die Mail', text: 'Super, bis gleich! # Auflegen' },
    { title: 'Keine Zeit', text: 'Wann darf ich wieder anrufen?' },
    { title: 'Nennt einen Termin', text: 'Perfekt, ich notiere das.' }
  ],
  branches: [
    { from: '1. Script', to: 'Gibt die Mail', label: 'Gibt die Mail' },
    { from: '1. Script', to: 'Keine Zeit', label: 'Keine Zeit' },
    { from: 'Keine Zeit', to: 'Nennt einen Termin', label: 'Nennt einen Termin' }
  ]
};

describe('scriptToOutline', () => {
  it('rückt die Antworten so ein, wie der Import sie liest', () => {
    expect(scriptToOutline(script, sections, branches)).toBe(
      `1. Script
Hallo {Herr/Frau Nachname}.
# Kurze Pause
Wie lautet denn Ihre E-Mail-Adresse?

  - Gibt die Mail:
      Super, bis gleich! # Auflegen

  - Keine Zeit:
      Wann darf ich wieder anrufen?

      - Nennt einen Termin:
          Perfekt, ich notiere das.
`
    );
  });

  it('ergibt beim Wiedereinlesen denselben Baum', () => {
    expect(shape(parseImport(scriptToOutline(script, sections, branches)))).toEqual(EXPECTED);
  });

  it('schreibt einen mehrfach erreichten Abschnitt nur einmal aus', () => {
    // "Keine Zeit" hängt an zwei Antworten - ausgeschrieben würde daraus beim
    // Wiedereinlesen ein zweiter Abschnitt mit demselben Text.
    const merged = [...branches, branch('b4', 's2', 's3', 'Doch keine Zeit', 1)];
    const outline = scriptToOutline(script, sections, merged);

    expect(outline.match(/Wann darf ich wieder anrufen\?/g)).toHaveLength(1);
    expect(outline).toContain('# weiter bei „Keine Zeit“ #');
  });

  it('hängt unerreichbare Abschnitte als eigene Überschriften hinten an', () => {
    const extra = [...sections, section('s5', 5, 'Nachfassen', 'Ich melde mich in vier Wochen.')];
    const parsed = parseImport(scriptToOutline(script, extra, branches));

    const last = parsed.sections[parsed.sections.length - 1];
    // Zweite Überschrift des Textes - die Nummer zählt die Überschriften, nicht
    // die `section_order`, sonst hätte der Text Lücken in der Nummerierung.
    expect(last.title).toBe('2. Nachfassen');
    expect(last.text).toBe('Ich melde mich in vier Wochen.');
  });

  it('gibt ein eingefügtes Skript ohne Struktur als Blöcke zurück', () => {
    const plain = [section('p1', 1, '', 'Hallo, hier ist Dustin.'), section('p2', 2, '', 'Kennst du das?')];
    const parsed = parseImport(scriptToOutline(null, plain, []));

    expect(parsed.sections.map((s) => ({ title: s.title, text: s.text }))).toEqual([
      { title: '', text: 'Hallo, hier ist Dustin.' },
      { title: '', text: 'Kennst du das?' }
    ]);
  });
});

describe('exportFileName', () => {
  it('nimmt die Version in den Namen', () => {
    expect(exportFileName('Entscheider-Script', '1.2-beta', 'docx')).toBe(
      'Entscheider-Script_v1.2-beta.docx'
    );
  });

  it('lässt nichts durch, was kein Dateiname sein darf', () => {
    expect(exportFileName('Demo: Script / neu', '1.0', 'md')).toBe('Demo--Script---neu_v1.0.md');
  });

  it('kommt ohne Version aus', () => {
    expect(exportFileName('Skript', null, 'docx')).toBe('Skript.docx');
  });
});
