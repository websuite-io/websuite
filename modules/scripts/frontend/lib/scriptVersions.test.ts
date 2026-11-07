import 'fake-indexeddb/auto';
import { describe, it, expect, beforeEach, vi } from 'vitest';
import { clearAll, fakeDb, FAKE_USER_ID, readOne } from '#modules/scripts/frontend/test/fakeDb.ts';

/**
 * Die Datenschicht wird durch das Doppel ersetzt.
 *
 * `scriptVersions.ts` holt sich `db` aus `#core/api/db.ts` - und das ist der echte
 * REST-Client, der hier ins Leere telefonieren würde. Vorher übernahm das eine
 * Weiche über eine Umgebungsvariable; seit der Browser-Modus weg ist, sagt
 * der Test ausdrücklich, was er einhängt. Das ist ohnehin ehrlicher: ein Test,
 * der sein Doppel über eine Umgebungsvariable bekommt, verrät nicht, dass er
 * eines hat.
 *
 * Die Fabrik lädt verzögert, weil `vi.mock` über die Importe nach oben gezogen
 * wird.
 */
vi.mock('#core/api/db.ts', async () => ({
  db: (await import('#core/api/testing/client.ts')).fakeDb
}));
import type { ScriptSnapshot } from '#modules/scripts/frontend/types.ts';
import {
  applySnapshot,
  createVersion,
  diffCounts,
  diffSnapshots,
  loadVersions,
  snapshotFromRows
} from './scriptVersions';

/**
 * Was ein neuer Import mit dem Gelernten macht.
 *
 * Das ist die Stelle, an der ein Fehler nicht auffällt und trotzdem weh tut:
 * wird die Zuordnung alt ↔ neu falsch, bekommt jeder Abschnitt eine neue id,
 * und wochenlanges Üben ist stillschweigend weg. Deshalb hängt hier ein
 * vollständiger Durchlauf gegen eine echte Speicherschicht.
 */

// eslint-disable-next-line @typescript-eslint/no-explicit-any
const db = fakeDb as any;

beforeEach(async () => {
  await clearAll();
});

const TEXT = {
  script: 'Hallo, hier ist Dustin. Wie lautet denn Ihre E-Mail-Adresse?',
  mail: 'Super, bis gleich!',
  mailNeu: 'Super, ich schicke Ihnen die E-Mail sofort zu. Bis gleich!',
  zeit: 'Wann darf ich wieder anrufen?'
};

async function seed() {
  const { data: script } = await db
    .from('scripts')
    .insert({ user_id: FAKE_USER_ID, title: 'Entscheider-Script', tags: [] })
    .select()
    .single();

  const rows = [
    { order: 1, title: '1. Script', text: TEXT.script },
    { order: 2, title: 'Gibt die Mail', text: TEXT.mail },
    { order: 3, title: 'Keine Zeit', text: TEXT.zeit }
  ];

  const sections = [];
  for (const row of rows) {
    const { data } = await db
      .from('script_sections')
      .insert({
        script_id: script.id,
        section_order: row.order,
        title: row.title,
        section_text: row.text
      })
      .select()
      .single();
    sections.push(data);
  }

  const branches = [];
  for (const [index, to] of [sections[1], sections[2]].entries()) {
    const { data } = await db
      .from('script_branches')
      .insert({
        user_id: FAKE_USER_ID,
        script_id: script.id,
        from_section_id: sections[0].id,
        to_section_id: to.id,
        label: to.title,
        position: index
      })
      .select()
      .single();
    branches.push(data);
  }

  // Ein paar Wochen Übung, die nicht verschwinden dürfen.
  for (const section of sections) {
    await db.from('learning_progress').insert({
      user_id: FAKE_USER_ID,
      section_id: section.id,
      reliability_score: 12,
      speech_score: 9,
      last_practiced: new Date().toISOString()
    });
  }

  await db
    .from('scripts')
    .update({ root_section_id: sections[0].id })
    .eq('id', script.id);

  return { script, sections, branches };
}

/** Was Word in der neuen Runde liefert: ein Satz geändert, sonst gleich. */
function incoming(): ScriptSnapshot {
  return {
    sections: [
      { key: 'k1', title: '1. Script', text: TEXT.script },
      { key: 'k2', title: 'Gibt die Mail', text: TEXT.mailNeu },
      { key: 'k3', title: 'Keine Zeit', text: TEXT.zeit, goal: 'Termin retten' }
    ],
    branches: [
      { from: 'k1', to: 'k2', label: 'Gibt die Mail' },
      { from: 'k1', to: 'k3', label: 'Keine Zeit' }
    ]
  };
}

async function progressFor(sectionId: string) {
  const { data } = await db
    .from('learning_progress')
    .select('*')
    .eq('section_id', sectionId)
    .maybeSingle();
  return data;
}

describe('diffSnapshots', () => {
  it('nennt genau den geänderten Abschnitt', async () => {
    const { script, sections, branches } = await seed();
    const current = snapshotFromRows(sections, branches, script.description);

    const diff = diffSnapshots(current, incoming());
    const status = new Map(diff.sections.map((s) => [s.name.split(' › ').pop(), s.status]));

    expect(status.get('1. Script')).toBe('unchanged');
    expect(status.get('Gibt die Mail')).toBe('changed');
    expect(status.get('Keine Zeit')).toBe('unchanged');
    expect(diffCounts(diff)).toMatchObject({ new: 0, changed: 1, unchanged: 2, removed: 0 });
  });

  it('übersieht reine Leerraum-Änderungen', async () => {
    const { script, sections, branches } = await seed();
    const current = snapshotFromRows(sections, branches, script.description);

    // Word bricht Absätze selbst um; das ist keine Änderung am Text.
    const reflowed = incoming();
    reflowed.sections[0].text = TEXT.script.replace(' Wie', '\n  Wie');

    const diff = diffSnapshots(current, reflowed);
    expect(diff.sections.find((s) => s.name === '1. Script')?.status).toBe('unchanged');
  });

  it('meldet neue und entfallene Antworten', async () => {
    const { script, sections, branches } = await seed();
    const current = snapshotFromRows(sections, branches, script.description);

    // "Keine Zeit" ist in Word herausgefallen, "Kein Interesse" dazugekommen.
    const next = incoming();
    next.sections = [
      ...next.sections.filter((section) => section.key !== 'k3'),
      { key: 'k4', title: 'Kein Interesse', text: 'Verstehe. Auf Wiederhören!' }
    ];
    next.branches = [
      { from: 'k1', to: 'k2', label: 'Gibt die Mail' },
      { from: 'k1', to: 'k4', label: 'Kein Interesse' }
    ];

    const diff = diffSnapshots(current, next);

    expect(diffCounts(diff)).toMatchObject({ answersNew: 1, answersRemoved: 1 });
    expect(diff.answers).toEqual(
      expect.arrayContaining([
        { status: 'new', label: 'Kein Interesse', from: '1. Script' },
        { status: 'removed', label: 'Keine Zeit', from: '1. Script' }
      ])
    );
    // Der Abschnitt hinter der entfallenen Antwort fällt mit ihr weg - benannt
    // nach dem Weg dorthin, weil es ihn in der neuen Runde nicht mehr gibt.
    expect(diff.sections.find((s) => s.name === '1. Script › Keine Zeit')?.status).toBe('removed');
  });
});

describe('applySnapshot', () => {
  it('lässt einem unveränderten Abschnitt id und Fortschritt', async () => {
    const { script, sections, branches } = await seed();

    const result = await applySnapshot({
      scriptId: script.id,
      userId: FAKE_USER_ID,
      snapshot: incoming(),
      sections,
      branches
    });

    expect(result.ok).toBe(true);
    expect(result.rootId).toBe(sections[0].id);

    const progress = await progressFor(sections[0].id);
    expect(progress?.reliability_score).toBe(12);
    expect(progress?.speech_score).toBe(9);

    // Titel, Ziel und Reihenfolge dürfen sich trotzdem bewegen.
    const { data: kept } = await db
      .from('script_sections')
      .select('*')
      .eq('id', sections[2].id)
      .maybeSingle();
    expect(kept.goal).toBe('Termin retten');
    expect(kept.section_order).toBe(3);
  });

  it('gibt einem geänderten Abschnitt eine neue id ohne Fortschritt', async () => {
    const { script, sections, branches } = await seed();

    await applySnapshot({
      scriptId: script.id,
      userId: FAKE_USER_ID,
      snapshot: incoming(),
      sections,
      branches
    });

    const { data: rows } = await db
      .from('script_sections')
      .select('*')
      .eq('script_id', script.id);

    const changed = rows.find((row: { title: string }) => row.title === 'Gibt die Mail');
    expect(changed.id).not.toBe(sections[1].id);
    expect(changed.section_text).toBe(TEXT.mailNeu);
    expect(await progressFor(changed.id)).toBeNull();

    // Der alte Abschnitt ist weg - nachvollziehbar bleibt er im Schnappschuss
    // der vorigen Version.
    expect(rows.map((row: { id: string }) => row.id)).not.toContain(sections[1].id);
    expect(rows).toHaveLength(3);
  });

  it('schreibt die Antworten auf die übernommenen Abschnitte um', async () => {
    const { script, sections, branches } = await seed();

    await applySnapshot({
      scriptId: script.id,
      userId: FAKE_USER_ID,
      snapshot: incoming(),
      sections,
      branches
    });

    const { data: rows } = await db
      .from('script_branches')
      .select('*')
      .eq('script_id', script.id)
      .order('position');

    expect(rows).toHaveLength(2);
    expect(rows.every((row: { from_section_id: string }) => row.from_section_id === sections[0].id)).toBe(true);
    // Der unveränderte Zweig zeigt weiter auf dieselbe Zeile.
    expect(rows[1].to_section_id).toBe(sections[2].id);
  });

  it('behält die Bedeutung beim Anruf, wenn die neue Runde aus Word keine kennt', async () => {
    const { script, sections, branches } = await seed();
    await db.from('script_branches').update({ outcome: 'callback' }).eq('id', branches[1].id);
    await db.from('script_sections').update({ outcome: 'callback' }).eq('id', sections[2].id);
    branches[1].outcome = 'callback';
    sections[2].outcome = 'callback';

    // Was gespeichert wird, trägt sie mit.
    const before = snapshotFromRows(sections, branches);
    expect(before.branches.map((b) => b.outcome)).toEqual([undefined, 'callback']);
    expect(before.sections[2].outcome).toBe('callback');

    await applySnapshot({ scriptId: script.id, userId: FAKE_USER_ID, snapshot: incoming(), sections, branches });

    const { data: rows } = await db.from('script_branches').select('*').eq('script_id', script.id).order('position');
    expect(rows.map((row: { outcome: string }) => row.outcome)).toEqual(['', 'callback']);
    const { data: kept } = await db.from('script_sections').select('*').eq('id', sections[2].id).maybeSingle();
    expect(kept.outcome).toBe('callback');
  });

  it('setzt die Bedeutung einer Fassung, die eine mitbringt', async () => {
    const { script, sections, branches } = await seed();
    const snapshot = incoming();
    snapshot.branches[0].outcome = 'appointment';
    snapshot.sections[2].outcome = 'not_interested';

    await applySnapshot({ scriptId: script.id, userId: FAKE_USER_ID, snapshot, sections, branches });

    const { data: rows } = await db.from('script_branches').select('*').eq('script_id', script.id).order('position');
    expect(rows[0].outcome).toBe('appointment');
    const { data: kept } = await db.from('script_sections').select('*').eq('id', sections[2].id).maybeSingle();
    expect(kept.outcome).toBe('not_interested');
  });

  it('löscht Abschnitte, die es in der neuen Runde nicht mehr gibt', async () => {
    const { script, sections, branches } = await seed();

    const shrunk: ScriptSnapshot = {
      sections: [{ key: 'k1', title: '1. Script', text: TEXT.script }],
      branches: []
    };
    await applySnapshot({
      scriptId: script.id,
      userId: FAKE_USER_ID,
      snapshot: shrunk,
      sections,
      branches
    });

    const { data: rows } = await db
      .from('script_sections')
      .select('*')
      .eq('script_id', script.id);

    expect(rows).toHaveLength(1);
    expect(rows[0].id).toBe(sections[0].id);
  });
});

describe('createVersion', () => {
  it('legt beide Runden mit ihrer Word-Datei ab', async () => {
    const { script, sections, branches } = await seed();
    const snapshot = snapshotFromRows(sections, branches);

    const first = await createVersion({
      scriptId: script.id,
      userId: FAKE_USER_ID,
      version: '1.2-beta',
      snapshot,
      file: new File(['erste runde'], 'Entscheider-Script.docx')
    });
    const second = await createVersion({
      scriptId: script.id,
      userId: FAKE_USER_ID,
      version: '1.3',
      note: 'Einwand Sammel-Mail ergänzt',
      snapshot: incoming(),
      file: new File(['zweite runde'], 'Entscheider-Script V1.3.docx')
    });

    expect(first?.file_path).toBe(`${script.id}/${first!.id}.docx`);
    expect(second?.note).toBe('Einwand Sammel-Mail ergänzt');

    // Beide Originale sind abrufbar, nicht nur das letzte.
    for (const [row, content] of [
      [first!, 'erste runde'],
      [second!, 'zweite runde']
    ] as const) {
      const stored = await readOne<{ blob: Blob }>('files', row.file_path!);
      expect(await stored!.blob.text()).toBe(content);
    }

    const { data: updated } = await db
      .from('scripts')
      .select('*')
      .eq('id', script.id)
      .maybeSingle();
    expect(updated.current_version).toBe('1.3');
  });

  it('sortiert die Liste nach Versionsnummer, nicht nach Datum', async () => {
    const { script, sections, branches } = await seed();
    const snapshot = snapshotFromRows(sections, branches);

    for (const version of ['1.3', '2.0-alpha', '1.2-beta']) {
      await createVersion({ scriptId: script.id, userId: FAKE_USER_ID, version, snapshot });
    }

    const versions = await loadVersions(script.id);
    expect(versions.map((row) => row.version)).toEqual(['2.0-alpha', '1.3', '1.2-beta']);
  });
});
