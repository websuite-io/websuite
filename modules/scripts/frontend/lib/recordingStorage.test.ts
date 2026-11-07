import { beforeEach, describe, expect, it, vi } from 'vitest';
import { saveRecording } from './recordingStorage';

/**
 * Was beim Speichern einer Aufnahme wirklich auf die Leitung geht.
 *
 * Dieser Test hat gefehlt, und sein Fehlen war teuer: der Client schickte beim
 * Hochladen kein `section_id`, der Server legt die Zeile aber schon in diesem
 * ersten Schritt an - und `Recording.section` war nicht nullable. **Jedes**
 * Speichern einer Aufnahme endete damit in einem IntegrityError, Audio wie
 * Video, und der Benutzer sah nur „Fehler beim Hochladen der Aufnahme".
 *
 * Gefunden hat es niemand, weil `modules/scripts/backend/test_media.py` das Feld von
 * Hand mitschickt - der Backend-Test prüfte also einen Weg, den die Anwendung
 * nie ging.
 *
 * Deshalb wird hier **nicht** die Datenschicht nachgebaut, sondern `fetch`
 * abgefangen: der echte `restClient` läuft mit, und geprüft wird das Formular,
 * das er zusammensetzt. Ein Doppel der Datenschicht hätte dieselbe Lücke
 * gehabt wie die Datenschicht selbst.
 */

interface Aufruf {
  url: string;
  methode: string;
  form?: FormData;
  rumpf?: unknown;
}

function antwort(daten: unknown): Response {
  return new Response(JSON.stringify(daten), {
    status: 200,
    headers: { 'Content-Type': 'application/json' }
  });
}

let aufrufe: Aufruf[] = [];

beforeEach(() => {
  aufrufe = [];
  vi.stubGlobal(
    'fetch',
    vi.fn(async (url: string | URL, init?: RequestInit) => {
      const adresse = String(url);
      const eintrag: Aufruf = { url: adresse, methode: init?.method ?? 'GET' };
      if (init?.body instanceof FormData) eintrag.form = init.body;
      else if (typeof init?.body === 'string') eintrag.rumpf = JSON.parse(init.body);
      aufrufe.push(eintrag);

      if (adresse.includes('/media/upload')) return antwort({ path: 'gespeichert.webm' });
      if (adresse.includes('/db/practice_attempts')) return antwort([{ id: 'versuch-1' }]);
      return antwort([{ id: 'zeile-1' }]);
    })
  );
});

function eingabe(überschreiben: Partial<Parameters<typeof saveRecording>[0]> = {}) {
  return {
    kind: 'audio' as const,
    blob: new Blob(['x'], { type: 'audio/webm;codecs=opus' }),
    durationMs: 12_400,
    userId: 'nutzer-1',
    scriptId: 'skript-1',
    sectionId: 'abschnitt-1',
    ...überschreiben
  };
}

function hochladen(): Aufruf {
  const treffer = aufrufe.find((a) => a.url.includes('/media/upload'));
  if (!treffer?.form) throw new Error('Kein Upload-Aufruf mit Formular gefunden.');
  return treffer;
}

describe('saveRecording', () => {
  it('schickt den Abschnitt schon beim Hochladen mit', async () => {
    // Der Core: ohne dieses Feld legt der Server eine Aufnahme ohne Abschnitt
    // an, und die zeigt die Aufnahmeliste nie, weil sie danach filtert.
    const ergebnis = await saveRecording(eingabe());

    expect(ergebnis.ok).toBe(true);
    expect(hochladen().form!.get('section_id')).toBe('abschnitt-1');
  });

  it('schickt Art und Dauer mit, nicht erst im zweiten Schritt', async () => {
    await saveRecording(eingabe({ kind: 'video', blob: new Blob(['x'], { type: 'video/mp4' }) }));

    const form = hochladen().form!;
    expect(form.get('kind')).toBe('video');
    expect(form.get('duration')).toBe('12');
  });

  it('schickt den nackten Medientyp, ohne die Codec-Angabe', async () => {
    // Der Server legt den Wert als `mime_type` ab; ein Parameter daran hätte
    // dort nichts zu suchen.
    await saveRecording(eingabe());
    expect(hochladen().form!.get('content_type')).toBe('audio/webm');
  });

  it('wählt die Endung nach dem Typ, den der Recorder gemeldet hat', async () => {
    await saveRecording(eingabe({ kind: 'video', blob: new Blob(['x'], { type: 'video/mp4' }) }));
    expect(String(hochladen().form!.get('path'))).toMatch(/\.mp4$/);

    aufrufe = [];
    await saveRecording(eingabe());
    expect(String(hochladen().form!.get('path'))).toMatch(/\.webm$/);
  });

  it('trägt die Metadaten in die Tabelle der jeweiligen Art', async () => {
    await saveRecording(eingabe({ kind: 'video', blob: new Blob(['x'], { type: 'video/mp4' }) }));

    const metadaten = aufrufe.find((a) => a.url.includes('/db/video_recordings'));
    expect(metadaten?.rumpf).toMatchObject([
      { section_id: 'abschnitt-1', duration: 12, mime_type: 'video/mp4' }
    ]);
  });

  it('räumt die Datei weg, wenn der Übungsversuch nicht gespeichert werden kann', async () => {
    // Sonst bliebe eine Datei liegen, auf die keine Zeile zeigt - unsichtbar in
    // der Oberfläche und von dort nicht mehr zu löschen.
    vi.stubGlobal(
      'fetch',
      vi.fn(async (url: string | URL, init?: RequestInit) => {
        const adresse = String(url);
        aufrufe.push({ url: adresse, methode: init?.method ?? 'GET' });
        if (adresse.includes('/media/upload')) return antwort({ path: 'p.webm' });
        if (adresse.includes('/db/practice_attempts')) {
          return new Response(JSON.stringify({ detail: 'kaputt' }), { status: 400 });
        }
        return antwort([]);
      })
    );

    const ergebnis = await saveRecording(eingabe());

    expect(ergebnis.ok).toBe(false);
    expect(ergebnis.error).toBe('scripts.err.attempt');
    expect(aufrufe.some((a) => a.url.includes('/media/remove'))).toBe(true);
  });
});
