import 'fake-indexeddb/auto';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { clearAll, fakeDb } from '#modules/scripts/frontend/test/fakeDb.ts';

vi.mock('#core/api/db.ts', async () => ({
  db: (await import('#core/api/testing/client.ts')).fakeDb
}));
import { copyScript, createScriptFromImport } from './scriptCreate';
import { BUILTIN_TEMPLATES } from './templates';

/**
 * Vorlagen und Kopien (1.0): aus einer Vorlage entsteht ein ganzes Skript mit Abschnitten, Zweigen und
 * Einstieg; eine eigene Vorlage ist eine Kopie mit `is_template`, ohne Lernstand.
 */
// eslint-disable-next-line @typescript-eslint/no-explicit-any
const db = fakeDb as any;

beforeEach(async () => {
  await clearAll();
});

describe('mitgelieferte Vorlagen', () => {
  for (const template of BUILTIN_TEMPLATES) {
    for (const locale of ['de', 'en'] as const) {
      it(`${template.id} (${locale}): jeder Zweig zeigt auf einen Abschnitt, jeder Abschnitt hat Text und Ziel`, () => {
        const built = template.build(locale);
        const keys = new Set(built.sections.map((s) => s.key));
        expect(built.title).toBeTruthy();
        for (const section of built.sections) {
          expect(section.text.length).toBeGreaterThan(10);
          expect(section.title).toBeTruthy();
          expect(section.goal).toBeTruthy();
        }
        for (const branch of built.branches) {
          expect(keys.has(branch.from)).toBe(true);
          expect(keys.has(branch.to)).toBe(true);
          expect(branch.label).toBeTruthy();
        }
      });
    }
  }

  it('Englisch ist wirklich Englisch', () => {
    const de = BUILTIN_TEMPLATES[0].build('de');
    const en = BUILTIN_TEMPLATES[0].build('en');
    expect(en.title).not.toBe(de.title);
    expect(en.sections[1].text).not.toBe(de.sections[1].text);
  });
});

describe('createScriptFromImport', () => {
  it('legt Skript, Abschnitte, Zweige und den Einstieg an', async () => {
    const created = await createScriptFromImport(BUILTIN_TEMPLATES[0].build('de'), { title: 'Mein Anruf' });
    expect(created).not.toBeNull();
    const { data: sections } = await db.from('script_sections').select('*').eq('script_id', created!.script.id);
    const { data: branches } = await db.from('script_branches').select('*').eq('script_id', created!.script.id);
    const { data: script } = await db.from('scripts').select('*').eq('id', created!.script.id).single();
    expect(sections).toHaveLength(6);
    expect(branches).toHaveLength(6);
    expect(script.title).toBe('Mein Anruf');
    expect(script.root_section_id).toBe(created!.idByKey.get('gatekeeper'));
    expect(script.is_template).toBe(false);
  });
});

describe('copyScript', () => {
  it('kopiert Text und Zweige als Vorlage und lässt das Original stehen', async () => {
    const original = await createScriptFromImport(BUILTIN_TEMPLATES[1].build('de'), { title: 'Rückruf' });
    const copy = await copyScript(original!.script.id, { title: 'Vorlage: Rückruf', isTemplate: true });
    expect(copy).not.toBeNull();
    expect(copy!.id).not.toBe(original!.script.id);
    expect(copy!.is_template).toBe(true);
    const { data: copied } = await db.from('script_sections').select('*').eq('script_id', copy!.id);
    const { data: kept } = await db.from('script_sections').select('*').eq('script_id', original!.script.id);
    expect(copied).toHaveLength(4);
    expect(kept).toHaveLength(4);
    expect(copied.map((s: { section_text: string }) => s.section_text).sort()).toEqual(
      kept.map((s: { section_text: string }) => s.section_text).sort()
    );
    const { data: script } = await db.from('scripts').select('*').eq('id', copy!.id).single();
    // Der Einstieg der Kopie ist ihr eigener Abschnitt, nicht der des Originals.
    expect(copied.map((s: { id: string }) => s.id)).toContain(script.root_section_id);
  });
});
