/**
 * Die öffentliche Schnittstelle von „Skript üben" - und **nur** das.
 *
 * Wer hier importiert, braucht `scripts` in `depends_on` seiner `module.json`;
 * das prüfen `core/tools/check-layers.mjs` und `test_layers.py`. Alles andere
 * in `modules/scripts/` darf sich ohne Ankündigung ändern, das hier nicht:
 * jede Änderung trägt man auch unter `public_api` in `module.json` ein.
 *
 * Der erste Nutzer ist das CRM: seine Anrufansicht führt durch ein
 * Telefonskript, Abschnitt für Abschnitt, mit denselben Antwortknöpfen wie die
 * Übung - nur dass nichts bewertet wird.
 */

import { db } from '#core/api/db.ts';
import {
  buildTree,
  continuationsFrom,
  initialPath,
  type Continuation,
  type ScriptTree
} from '#modules/scripts/frontend/lib/scriptTree.ts';
import {
  sectionName,
  type Script,
  type ScriptBranch,
  type ScriptKind,
  type ScriptSection
} from '#modules/scripts/frontend/types.ts';

import {
  OUTCOMES,
  outcomeLabelKey,
  pathOutcomes,
  type OutcomeKey,
  type PathOutcome
} from '#modules/scripts/frontend/lib/outcomes.ts';

export { buildTree, continuationsFrom, initialPath, sectionName };
export type { Continuation, Script, ScriptBranch, ScriptKind, ScriptSection, ScriptTree };

/*
 * Bedeutung beim Anruf (Skript 0.11). Eine Antwort (`ScriptBranch.outcome`,
 * `Continuation.outcome`) oder ein Abschnitt (`ScriptSection.outcome`) trägt
 * einen Schlüssel aus `OUTCOMES` oder ''. Was er im CRM auslöst, entscheidet
 * das CRM; die Texte dazu liefert `t(labelKey)`.
 */
export { OUTCOMES, outcomeLabelKey, pathOutcomes };
export type { OutcomeKey, PathOutcome };

/** Kurzform eines Skripts für eine Auswahlliste. */
export interface ScriptChoice {
  id: string;
  title: string;
  kind: ScriptKind;
}

/**
 * Die Skripte des angemeldeten Kontos, die zum Telefonieren taugen.
 *
 * Skripte gehören einem Konto; seit 1.0 kommen die dazu, die eine Gruppe
 * des Kontos geteilt bekommen hat - so ruft ein Team mit demselben Skript an. Zeilen ohne Sorte stammen von
 * vor dem Feld und waren alle Telefonskripte.
 */
export async function listPhoneScripts(): Promise<ScriptChoice[]> {
  const { data, error } = await db.from('scripts').select('id, title, kind, archived, is_template').order('title');
  if (error) throw new Error(error.message);
  // Archivierte Skripte und Vorlagen bietet der Anruf nicht an (1.0); geteilte schon.
  return ((data ?? []) as (ScriptChoice & { archived?: boolean; is_template?: boolean })[])
    .filter((script) => script.kind !== 'video' && !script.archived && !script.is_template)
    .map(({ id, title }) => ({ id, title, kind: 'phone' as const }));
}

/** Ein Skript mit Abschnitten und Zweigen, fertig als Baum zum Durchgehen. */
export async function loadScriptTree(
  scriptId: string
): Promise<{ script: Script; tree: ScriptTree } | null> {
  const [{ data: script }, { data: sections }, { data: branches }] = await Promise.all([
    db.from('scripts').select('*').eq('id', scriptId).maybeSingle(),
    db.from('script_sections').select('*').eq('script_id', scriptId).order('section_order'),
    db.from('script_branches').select('*').eq('script_id', scriptId)
  ]);
  if (!script) return null;
  return {
    script: script as Script,
    tree: buildTree(script as Script, (sections ?? []) as ScriptSection[], (branches ?? []) as ScriptBranch[])
  };
}

/*
 * Plätze für die Erweiterungen des Moduls (1.0). Eine Erweiterung meldet sich hier an; das Modul
 * nimmt sie nur, solange sie an ist (`modules.isAvailable`), und läuft ohne sie.
 */
export {
  hasLocalRecognition,
  localModels,
  registerLocalRecognition,
  useLocalRecognition,
  type LocalRecognitionOptions,
  type LocalRecognitionProvider,
  type LocalRecognitionStatus,
  type LocalRecognizer
} from '#modules/scripts/frontend/lib/localRecognition.svelte.ts';
export { DEFAULT_WHISPER_MODEL } from '#modules/scripts/frontend/lib/settings.ts';
export {
  acceptedFiles,
  activeExporters,
  readScriptFile,
  readerFor,
  registerScriptExporter,
  registerScriptReader,
  type ScriptDocument,
  type ScriptExporter,
  type ScriptReader
} from '#modules/scripts/frontend/lib/documentFormats.ts';
/* Bausteine, die ein Dateiformat braucht (`scripts.word`): der Gang durch das Skript, Markierungen,
 * Überschriften, Versionen, Säubern - dieselben, die das Modul für Text nimmt. */
export { walkScript, type ExportNode, type Walk } from '#modules/scripts/frontend/lib/scriptExport.ts';
export { parseMarkup } from '#modules/scripts/frontend/lib/scriptMarkup.ts';
export { headingTitle, parseImport, type ImportedScript } from '#modules/scripts/frontend/lib/scriptImport.ts';
export { detectVersion, titleWithVersion } from '#modules/scripts/frontend/lib/version.ts';
export { sanitizeText } from '#modules/scripts/frontend/lib/errorDetection.ts';
export { usesLocalRecognition } from '#modules/scripts/frontend/lib/recognitionChoice.ts';

/*
 * Plätze für Video und Coach (1.0). `scripts.video` meldet einen Modus des Skripts an
 * (`registerScriptMode`, Seite unter `/scripts/<id>/video`) und nimmt Aufnahme, Hochladen und die
 * Liste der eigenen Aufnahmen aus dem Modul (`public/components.ts`) - mit denselben Grenzen wie die Sprechübung.
 * `scripts.coach` füllt den Platz `scripts.run.feedback` nach einem gesprochenen Durchgang.
 */
export { extensionModes, registerScriptMode, type ScriptMode } from '#modules/scripts/frontend/lib/scriptModes.ts';
export {
  useVideoRecorder,
  type MediaRecorderReturn
} from '#modules/scripts/frontend/lib/mediaRecorder.svelte.ts';
export { saveRecording, type SaveRecordingInput } from '#modules/scripts/frontend/lib/recordingStorage.ts';
export type { RunFeedbackProps } from '#modules/scripts/frontend/lib/runFeedback.ts';
