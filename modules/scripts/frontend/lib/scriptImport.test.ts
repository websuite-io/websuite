import { describe, it, expect } from 'vitest';
import { parseImport } from './scriptImport';

/**
 * Das Zerlegen eingefügten Textes.
 *
 * Seit es keine eigene Seite zum Anlegen mehr gibt, ist das hier der Weg, auf
 * dem jedes Skript entsteht: man fügt den Text ein, und daraus werden die
 * Abschnitte. Bis dahin hatte diese Datei keinen einzigen Test - ausgerechnet
 * die Stelle, an der ein Fehler das ganze Skript falsch zerschneidet.
 */

describe('parseImport – gewöhnlicher Text', () => {
  it('trennt an Leerzeilen', () => {
    const parsed = parseImport(
      'Hallo, hier ist Dustin.\n\nKennst du das?\n\nDarf ich dir kurz zeigen, was ich meine?'
    );

    expect(parsed.sections).toHaveLength(3);
    expect(parsed.sections[0].text).toBe('Hallo, hier ist Dustin.');
    expect(parsed.sections[2].text).toContain('zeigen');
  });

  it('behält Zeilenumbrüche innerhalb eines Abschnitts', () => {
    const parsed = parseImport('Erste Zeile\nZweite Zeile\n\nNeuer Abschnitt');

    expect(parsed.sections).toHaveLength(2);
    expect(parsed.sections[0].text).toBe('Erste Zeile\nZweite Zeile');
  });

  it('macht aus leerem Text keine Abschnitte', () => {
    expect(parseImport('').sections).toHaveLength(0);
    expect(parseImport('   \n\n  ').sections).toHaveLength(0);
  });

  it('vergibt eindeutige Schlüssel, damit Zweige zuordenbar bleiben', () => {
    const parsed = parseImport('Eins\n\nZwei\n\nDrei');
    const keys = parsed.sections.map((section) => section.key);

    expect(new Set(keys).size).toBe(keys.length);
  });
});

describe('parseImport – gegliederter Text', () => {
  /*
   * So sind diese Skripte tatsächlich geschrieben: nummerierte Überschrift,
   * darunter der Text, und eingerückte Aufzählungen für die Antworten - wobei
   * das, was unter einer Antwort eingerückt steht, ihr Ziel ist.
   */
  const OUTLINE = `Kaltakquise Beispiel

1. Einstieg
Hallo, hier ist Dustin von BIT-TAG.

  - Hat Zeit:
      Wie gewinnst du heute neue Kunden?
  - Keine Zeit:
      Wann passt es dir besser?

2. Abschluss
Dann halten wir das so fest.`;

  it('erkennt nummerierte Überschriften als Abschnitte', () => {
    const titles = parseImport(OUTLINE).sections.map((section) => section.title);

    // Die Nummer bleibt Teil des Namens - sie steht so im Ausgangstext.
    expect(titles).toContain('1. Einstieg');
    expect(titles).toContain('2. Abschluss');
  });

  it('macht aus den Aufzählungen die Antworten des Gegenübers', () => {
    const parsed = parseImport(OUTLINE);

    expect(parsed.branches.map((branch) => branch.label)).toEqual(['Hat Zeit', 'Keine Zeit']);
  });

  it('legt für jede Antwort den Abschnitt an, in den sie führt', () => {
    const parsed = parseImport(OUTLINE);
    const byKey = new Map(parsed.sections.map((section) => [section.key, section]));

    for (const branch of parsed.branches) {
      // Ein Zweig, dessen Ziel fehlt, wäre ein Knopf ins Leere.
      expect(byKey.has(branch.to)).toBe(true);
    }
    expect(byKey.get(parsed.branches[0].to)?.text).toContain('neue Kunden');
  });

  it('schlägt den Text über der ersten Überschrift als Titel vor', () => {
    expect(parseImport(OUTLINE).title).toContain('Kaltakquise');
  });

  it('lässt Regieanweisungen und Platzhalter unangetastet', () => {
    const parsed = parseImport('Hallo {Vorname}. # kurz warten #\n\nUnd weiter.');

    expect(parsed.sections[0].text).toContain('{Vorname}');
    expect(parsed.sections[0].text).toContain('# kurz warten #');
  });
});

describe('parseImport – JSON', () => {
  it('nimmt ein erzeugtes Skript als JSON entgegen', () => {
    const parsed = parseImport(
      JSON.stringify({
        title: 'Aus JSON',
        sections: [
          { key: 'a', title: 'Einstieg', text: 'Hallo.' },
          { key: 'b', title: 'Bedarf', text: 'Und?' }
        ],
        branches: [{ from: 'a', to: 'b', label: 'ja' }]
      })
    );

    expect(parsed.title).toBe('Aus JSON');
    expect(parsed.sections).toHaveLength(2);
    expect(parsed.branches).toHaveLength(1);
  });

  it('fällt bei kaputtem JSON auf die Textzerlegung zurück', () => {
    const parsed = parseImport('{ das ist kein JSON\n\nund das hier auch nicht }');

    expect(parsed.sections.length).toBeGreaterThan(0);
  });
});

describe('JSON mit Bedeutung beim Anruf (0.11)', () => {
  it('nimmt outcome an Abschnitten und Antworten mit, und lässt es weg, wo keins steht', () => {
    const parsed = parseImport(
      JSON.stringify({
        title: 'Kaltakquise',
        sections: [
          { key: 'a', text: 'Hallo.' },
          { key: 'b', title: 'Termin', text: 'Bis dann.', outcome: 'appointment' }
        ],
        branches: [
          { from: 'a', to: 'b', label: 'Passt', outcome: 'interested' },
          { from: 'a', to: 'b', label: 'Vielleicht' }
        ]
      })
    );
    expect(parsed.sections.map((s) => s.outcome)).toEqual([undefined, 'appointment']);
    expect(parsed.branches.map((b) => b.outcome)).toEqual(['interested', undefined]);
  });
});
