import type { Component } from 'svelte';
import { modules } from '#core/shell/registry.svelte.ts';
import type { Script, ScriptBranch, ScriptSection } from '../types';

/**
 * Dateiformate für Import und Export - ein Platz für Erweiterungen (1.0, `scripts.word`).
 *
 * Text (`.md`, `.txt`) kann das Modul selbst. Word kam bis 1.0 fest dazu, mit `jszip` und
 * `@xmldom/xmldom`; jetzt meldet die Erweiterung einen Leser und einen Schreiber hier an
 * (`registerScriptReader`, `registerScriptExporter` aus `public/`). Das Modul nimmt nur die
 * Formate von Erweiterungen, die gerade an sind.
 */

/** Was ein Leser aus einer Datei macht: Text in der Gliederung des Imports, dazu was die Datei weiß. */
export interface ScriptDocument {
  outline: string;
  /** Ziel je Abschnittstitel. */
  goals: Record<string, string>;
  title?: string | null;
  version?: string | null;
  description?: string | null;
}

export interface ScriptReader {
  /** Kennung der Erweiterung (`scripts.word`). */
  id: string;
  /** Dateiendungen mit Punkt, klein: `['.docx']`. */
  extensions: string[];
  read: (file: File) => Promise<ScriptDocument>;
}

export interface ScriptExporter {
  id: string;
  /** Dateiendung ohne Punkt: `docx`. */
  extension: string;
  /** Schlüssel für `t()`. */
  label: string;
  icon?: Component;
  write: (
    script: Pick<Script, 'root_section_id' | 'title' | 'description' | 'current_version'>,
    sections: ScriptSection[],
    branches: ScriptBranch[]
  ) => Promise<Blob>;
}

const readers: ScriptReader[] = [];
const exporters: ScriptExporter[] = [];

export function registerScriptReader(reader: ScriptReader): void {
  if (!readers.some((r) => r.id === reader.id)) readers.push(reader);
}

export function registerScriptExporter(exporter: ScriptExporter): void {
  if (!exporters.some((e) => e.id === exporter.id && e.extension === exporter.extension)) exporters.push(exporter);
}

/** Was das Modul selbst lesen kann. */
export const TEXT_EXTENSIONS = ['.md', '.markdown', '.txt', '.json'];

export function activeReaders(): ScriptReader[] {
  return readers.filter((r) => modules.isAvailable(r.id));
}

export function activeExporters(): ScriptExporter[] {
  return exporters.filter((e) => modules.isAvailable(e.id));
}

/** Der Leser für diese Datei - `null` für Text, den das Modul selbst liest. */
export function readerFor(fileName: string): ScriptReader | null {
  const name = fileName.toLowerCase();
  return activeReaders().find((r) => r.extensions.some((ext) => name.endsWith(ext))) ?? null;
}

/** Für `<input accept>`: Text und die Endungen der Leser, die an sind. */
export function acceptedFiles(): string {
  return [...activeReaders().flatMap((r) => r.extensions), ...TEXT_EXTENSIONS].join(',');
}

/** Liest Text, oder mit einem Leser - eine Datei, für die es keinen gibt, ist ein Fehler. */
export async function readScriptFile(file: File): Promise<ScriptDocument & { fromReader: boolean }> {
  const reader = readerFor(file.name);
  if (reader) return { ...(await reader.read(file)), fromReader: true };
  const name = file.name.toLowerCase();
  if (!TEXT_EXTENSIONS.some((ext) => name.endsWith(ext))) {
    throw new Error('scripts.import.unsupported');
  }
  return { outline: await file.text(), goals: {}, fromReader: false };
}
