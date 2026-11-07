import { describe, it, expect } from 'vitest';
import type { Script, ScriptBranch, ScriptSection } from '#modules/scripts/public/index.ts';
import { docxToOutline } from './docxImport';
import { parseImport, type ImportedScript } from '#modules/scripts/public/index.ts';
import { scriptToDocx } from './docxExport';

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

describe('scriptToDocx', () => {
  it('ergibt über Word gelesen denselben Baum', async () => {
    const blob = await scriptToDocx(script, sections, branches);
    const result = await docxToOutline(await blob.arrayBuffer());

    expect(shape(parseImport(result.outline))).toEqual(EXPECTED);
  });

  it('nimmt Titel, Version, Beschreibung und Ziel mit', async () => {
    const blob = await scriptToDocx(script, sections, branches);
    const result = await docxToOutline(await blob.arrayBuffer());

    expect(result.title).toBe('Entscheider-Script - V1.2 (beta)');
    expect(result.version).toBe('1.2-beta');
    expect(result.description).toContain('Langsam reden');
    expect(result.description).toContain('ATTITUDE');
    expect(result.goals['1. Script']).toBe('E-Mail-Adresse bekommen');
  });

  it('schreibt eine Datei, die Word als Dokument erkennt', async () => {
    const blob = await scriptToDocx(script, sections, branches);

    expect(blob.type).toBe(
      'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
    );
    // Die ersten zwei Bytes jedes ZIP - und damit jeder .docx.
    const head = new Uint8Array(await blob.slice(0, 2).arrayBuffer());
    expect([head[0], head[1]]).toEqual([0x50, 0x4b]);
  });
});

