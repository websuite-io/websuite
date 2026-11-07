import { afterEach, describe, expect, it } from 'vitest';
import { modules } from '#core/shell/registry.svelte.ts';
import {
  acceptedFiles,
  activeExporters,
  readScriptFile,
  readerFor
} from '#modules/scripts/public/index.ts';
import { register } from './extension';

/**
 * Aus heißt aus (`scripts.word`): ist die Erweiterung aus, liest das Modul nur Text - kein .docx im
 * Dateidialog, kein Word im Export, und eine .docx-Datei wird abgewiesen.
 */
register();
afterEach(() => modules.setAvailable(null));

describe('scripts.word', () => {
  it('an: .docx lesen und schreiben', () => {
    modules.setAvailable(['scripts', 'scripts.word']);
    expect(readerFor('Skript.DOCX')?.id).toBe('scripts.word');
    expect(acceptedFiles()).toContain('.docx');
    expect(activeExporters().map((e) => e.extension)).toEqual(['docx']);
  });

  it('aus: nur Text', async () => {
    modules.setAvailable(['scripts']);
    expect(readerFor('Skript.docx')).toBeNull();
    expect(acceptedFiles()).not.toContain('.docx');
    expect(activeExporters()).toEqual([]);
    await expect(readScriptFile(new File(['x'], 'Skript.docx'))).rejects.toThrow('scripts.import.unsupported');
    const text = await readScriptFile(new File(['1. Einstieg\nHallo'], 'Skript.md'));
    expect(text.outline).toContain('Einstieg');
  });
});
