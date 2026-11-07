import { describe, it, expect } from 'vitest';
import { readFileSync } from 'node:fs';
import { docxToOutline } from './docxImport';
import { parseImport } from '#modules/scripts/public/index.ts';
import { buildDocx } from './test/docxBuilder';

/**
 * Der Weg, auf dem diese Skripte tatsächlich in die App kommen.
 *
 * Geschrieben werden sie in Word, und die Struktur steckt dort in Dingen, die
 * beim Kopieren als Text verlorengehen: Listenebene, Farbe, Kursivstellung.
 * Genau deshalb liest der Import die Datei selbst - und genau deshalb hängt
 * hier ein echtes Dokument als Vorlage, nicht ein nachgebautes.
 */

function fixture(name: string): ArrayBuffer {
  const buf = readFileSync(`modules/scripts/extensions/word/frontend/test/fixtures/${name}`);
  return buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.byteLength) as ArrayBuffer;
}

describe('docxToOutline – Entscheider-Script', () => {
  const load = () => docxToOutline(fixture('entscheider.docx'));

  it('liest Titel und Version aus der Überschrift', async () => {
    const result = await load();

    expect(result.title).toBe('Beispiel-Skript - V1.2 (beta)');
    expect(result.version).toBe('1.2-beta');
  });

  it('sammelt den grauen Kursivtext als Beschreibung', async () => {
    const result = await load();

    expect(result.description).toContain('Ruhig reden');
    expect(result.description).toContain('ATTITUDE');
  });

  it('macht aus "0. Vorbereitung" keinen Abschnitt', async () => {
    const result = await load();
    const parsed = parseImport(result.outline);

    expect(parsed.sections.map((section) => section.title)).not.toContain('0. Vorbereitung');
    // Das Ziel einer Überschrift ohne Sprechtext gehört zum Skript, nicht zu
    // einem Abschnitt, den man aufsagen könnte.
    expect(result.description).toContain('Ziel ist es, die E-Mail-Adresse');
  });

  it('erkennt die fünf Antworten in der Reihenfolge aus Word', async () => {
    const parsed = parseImport((await load()).outline);
    const script = parsed.sections.find((section) => section.title === '1. Script');

    expect(script).toBeDefined();
    const answers = parsed.branches.filter((branch) => branch.from === script!.key);

    expect(answers.map((branch) => branch.label)).toEqual([
      'Entscheider gibt E-Mail-Adresse',
      'Entscheider will sammel Mail herausgeben',
      'Entscheider gibt richtige Mail',
      'Entscheider will weiter die Mail nicht herausgeben',
      'Entscheider hat kein Interesse'
    ]);
  });

  it('lässt Regieanweisung und Platzhalter unverändert im Zieltext', async () => {
    const parsed = parseImport((await load()).outline);
    const target = parsed.sections.find(
      (section) => section.title === 'Entscheider gibt E-Mail-Adresse'
    );

    expect(target?.text).toContain('{Herr/Frau Nachname}');
    expect(target?.text).toContain('# Auflegen');
  });

  it('hängt den Text einer Antwort nicht an die Überschrift', async () => {
    const parsed = parseImport((await load()).outline);
    const script = parsed.sections.find((section) => section.title === '1. Script');

    // Ohne Einrückung nach dem Listenpunkt landet der Satz wieder oben - der
    // eine Fehler, der den ganzen Baum flach macht.
    expect(script?.text).not.toContain('Super, ich schicke Ihnen');
    expect(script?.text).toContain('Wie lautet denn Ihre E-Mail-Adresse?');
  });
});

describe('docxToOutline – verschachtelte Antworten', () => {
  it('hängt eine Antwort auf Ebene 1 unter die vorige Ebene 0', async () => {
    const buf = await buildDocx([
      { text: 'Test-Script - V1.0', style: 'heading 3' },
      { text: '1. Einstieg' },
      { text: 'Ziel ist ein Termin', grey: true },
      { text: 'Hallo, hier ist Dustin.' },
      { text: 'Keine Zeit:', style: 'List Paragraph', level: 0 },
      { text: 'Wann passt es besser?' },
      { text: 'Nennt einen Termin:', style: 'List Paragraph', level: 1 },
      { text: 'Perfekt, ich notiere das.' },
      { text: 'Hat Zeit:', style: 'List Paragraph', level: 0 },
      { text: 'Wie gewinnst du heute Kunden?' }
    ]);

    const result = await docxToOutline(buf);
    const parsed = parseImport(result.outline);

    const keyOf = (title: string) => parsed.sections.find((s) => s.title === title)?.key;
    const einstieg = keyOf('1. Einstieg');
    const keineZeit = keyOf('Keine Zeit');

    expect(result.goals['1. Einstieg']).toBe('Ziel ist ein Termin');
    // Die Einrückung ist die einzige Quelle für die Verschachtelung: die
    // Unterantwort hängt an "Keine Zeit", die zweite Ebene 0 wieder oben.
    expect(parsed.branches).toEqual([
      { from: einstieg, to: keineZeit, label: 'Keine Zeit' },
      { from: keineZeit, to: keyOf('Nennt einen Termin'), label: 'Nennt einen Termin' },
      { from: einstieg, to: keyOf('Hat Zeit'), label: 'Hat Zeit' }
    ]);
    expect(parsed.sections.find((s) => s.title === 'Nennt einen Termin')?.text).toBe(
      'Perfekt, ich notiere das.'
    );
  });

  it('setzt eine Überschrift davor, wenn die Liste ohne eine anfängt', async () => {
    const buf = await buildDocx([
      { text: 'Hallo, hier ist Dustin.' },
      { text: 'Hat Zeit:', style: 'List Paragraph', level: 0 },
      { text: 'Schön!' }
    ]);

    const parsed = parseImport((await docxToOutline(buf)).outline);

    expect(parsed.sections[0].title).toBe('1. Skript');
    expect(parsed.sections[0].text).toBe('Hallo, hier ist Dustin.');
    expect(parsed.branches).toHaveLength(1);
  });

  it('überspringt leere Listenpunkte', async () => {
    const buf = await buildDocx([
      { text: '1. Einstieg' },
      { text: 'Hallo.' },
      { text: '', style: 'List Paragraph', level: 0 },
      { text: 'Hat Zeit:', style: 'List Paragraph', level: 0 },
      { text: 'Schön!' }
    ]);

    const parsed = parseImport((await docxToOutline(buf)).outline);

    expect(parsed.branches).toHaveLength(1);
    expect(parsed.sections).toHaveLength(2);
  });

  it('macht aus einem Word-Kommentar eine Regieanweisung', async () => {
    // Ein Kommentar in Word ist eine Bemerkung an den Leser - genau das, was
    // eine Regieanweisung hier ist. Also wird sie eine.
    const buf = await buildDocx([
      { text: '1. Einstieg' },
      { text: 'Hallo, hier ist Dustin.', comment: 'hier kurz warten' }
    ]);

    const parsed = parseImport((await docxToOutline(buf)).outline);

    expect(parsed.sections[0].text).toBe('Hallo, hier ist Dustin. # hier kurz warten #');
  });

  it('behält Zeilenumbrüche innerhalb eines Absatzes', async () => {
    const buf = await buildDocx([
      { text: '1. Einstieg' },
      { text: 'Erste Zeile\nZweite Zeile' }
    ]);

    const parsed = parseImport((await docxToOutline(buf)).outline);

    expect(parsed.sections[0].text).toBe('Erste Zeile\nZweite Zeile');
  });
});

describe('docxToOutline – was nicht gelesen werden kann', () => {
  it('weist das alte .doc-Format mit einem brauchbaren Hinweis ab', async () => {
    // Der OLE2-Container, in dem jedes .doc vor 2007 steckt.
    const ole = new Uint8Array([0xd0, 0xcf, 0x11, 0xe0, 0xa1, 0xb1, 0x1a, 0xe1]);

    await expect(docxToOutline(ole.buffer as ArrayBuffer)).rejects.toThrow('scripts.word.err.oldFormat');
  });

  it('stürzt an einer beschädigten Datei nicht ab', async () => {
    const junk = new TextEncoder().encode('das ist kein zip');

    await expect(docxToOutline(junk.buffer as ArrayBuffer)).rejects.toThrow('scripts.word.err.unreadable');
  });

  it('lehnt zu große Dateien ab, statt sie zu laden', async () => {
    await expect(docxToOutline(new ArrayBuffer(6 * 1024 * 1024))).rejects.toMatchObject({
      message: 'scripts.word.err.tooLarge',
      vars: { mb: 5 }
    });
  });
});
