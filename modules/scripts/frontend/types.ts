/**
 * Die Begriffe des Moduls „Skript üben".
 *
 * Skript, Abschnitt, Zweig, Fortschritt, Versuch - alles, was nur hier etwas
 * bedeutet. Ein CRM-Modul erbt davon nichts und soll es auch nicht.
 *
 * Was allen Modulen gehört, steht in `core/frontend/platform/types.ts`.
 */

export type LearningMode = 1 | 2 | 3 | 4 | 5;

export interface Script {
  id: string;
  user_id: string;
  title: string;
  description?: string;
  created_at: string;
  updated_at: string;
  mastery_achieved?: boolean;
  master_practice_completed?: boolean;
  tags?: string[];
  /** Entry node of the tree; null means "lowest section_order". */
  root_section_id?: string | null;
  /** What new passages of this script start out as. Defaults to verbatim. */
  default_grading?: Grading;
  /**
   * How far the chain has been recited in one go, as a count of passages.
   * Learning passage by passage and then reciting the whole thing is too big
   * a step; the chain grows with the passages - A, then A+B, then A+B+C.
   */
  chain_progress?: number;
  /**
   * Which of the script's versions the passages currently show - "1.2-beta".
   * The version lives in the Word title, which is where it is edited, so it
   * is read from there on import rather than counted up here.
   */
  current_version?: string | null;
  /**
   * Whether passages of this script carry notes. On while a script is being
   * written, off once it is settled - a note button on a script nobody is
   * changing any more is one more thing in the way during practice.
   */
  notes_enabled?: boolean | null;
  /**
   * Telefon- oder Videoskript. Steuert Verhalten, deshalb kein Tag: ein
   * Videoskript braucht keine Kette, und die Anrufansicht des CRM bietet nur
   * Telefonskripte an. Fehlt der Wert (Zeilen von vorher), ist es ein Telefonskript.
   */
  kind?: ScriptKind;
  /** Archiviert statt gelöscht (1.0): nicht in der Liste und nicht in der fälligen Übung. */
  archived?: boolean;
  /** Eine eigene Vorlage (1.0): steht unter „Aus Vorlage“, nicht in der Liste. */
  is_template?: boolean;
  /** Teilen mit Gruppen (Core 1.3.8): `owner`, `write` oder `read` - vom Server. */
  share_level?: 'owner' | 'write' | 'read' | null;
  /** Wem das Skript gehört - vom Server. */
  owner_name?: string | null;
}

export type ScriptKind = 'phone' | 'video';

/**
 * One round of a script, with the Word file it came from.
 *
 * These scripts are not written in the app; they are written in Word and
 * imported, over and over. Without this the previous wording is gone the
 * moment a new file is read in - and the wording is the work.
 *
 * The snapshot is what makes a version more than a filing cabinet: it is the
 * passages and answers as they stood, so an older round can be looked at and
 * restored without going back through Word.
 */
export interface ScriptVersion {
  id: string;
  script_id: string;
  user_id: string;
  /** "1.0-beta", "1.0", "1.7.5-alpha" - see `modules/scripts/frontend/lib/version.ts`. */
  version: string;
  /** Why this round exists - "Einwand Sammel-Mail ergänzt". */
  note?: string | null;
  created_at: string;
  /** Where the original .docx is stored, if it was imported from one. */
  file_path?: string | null;
  file_name?: string | null;
  snapshot: ScriptSnapshot;
}

/** Passages and answers as they stood, in the shape the import speaks. */
export interface ScriptSnapshot {
  sections: SnapshotSection[];
  branches: SnapshotBranch[];
  description?: string;
}

export interface SnapshotSection {
  key: string;
  title: string;
  text: string;
  goal?: string;
  /** Bedeutung beim Anruf (seit 0.11). Fehlt in älteren Fassungen und im Word-Import. */
  outcome?: string;
}

export interface SnapshotBranch {
  from: string;
  to: string;
  label: string;
  /** Bedeutung beim Anruf (seit 0.11). Fehlt in älteren Fassungen und im Word-Import. */
  outcome?: string;
}

export interface ScriptSection {
  id: string;
  script_id: string;
  section_text: string;
  section_order: number;
  created_at: string;
  /**
   * What this passage is called - "Bedarf", "Skala-Technik", "Ende Pattern".
   * A branching script is impossible to read without names: several answers
   * lead into the same passage, so its position in the list says nothing
   * about what it is. Optional, and empty for every script written so far.
   */
  title?: string | null;
  /**
   * A handover to another script - "Erfolg: du wirst durchgestellt" leading
   * into the decision-maker script. The passage then has no text of its own:
   * reaching it ends the run here and offers the next script.
   *
   * Modelled as a passage rather than as a property of the branch, because
   * several answers may lead to the same handover, and because a branch needs
   * something at the other end to be drawn at all.
   */
  links_to_script_id?: string | null;
  /** Position on the tree canvas; null until the node has been placed. */
  pos_x?: number | null;
  pos_y?: number | null;
  /**
   * What this passage is meant to achieve - "Bedarf sichtbar machen". Unlike
   * the title, which names the passage, this says why it is said at all. It
   * is the retrieval cue once the words themselves are hidden: recalling an
   * intention carries a passage further than recalling its first three words.
   */
  goal?: string | null;
  /** Word for word, or by meaning. Falls back to the script's default. */
  grading?: Grading;
  /** What a paraphrase has to cover, for a passage graded by meaning. */
  key_words?: string[] | null;
  /**
   * Prompts for practice, uncovered one at a time when the passage will not
   * come. Deliberately not `key_words`: those are what a paraphrase is graded
   * against, so offering them as help would make every hint a requirement.
   *
   * The order is the order in which help is given, so it is content rather
   * than presentation.
   */
  key_points?: string[] | null;
  /**
   * What the author wants to change about this passage. Written during
   * practice, where it occurs to them, and read in the editor, where it gets
   * done. Never spoken, never graded.
   */
  note?: string | null;
  /**
   * Was es für einen Anruf bedeutet, hier anzukommen - `appointment` an einem
   * Abschnitt „Termin vereinbart". Ein freier Schlüssel: das Modul kennt das
   * CRM nicht. Angeboten werden die aus `lib/outcomes.ts`; leer heißt nichts.
   */
  outcome?: string | null;
}

/** The name to show for a passage, falling back to its place in the list. */
export function sectionName(section: ScriptSection, index?: number): string {
  const title = section.title?.trim();
  if (title) return title;
  return `Abschnitt ${index != null ? index + 1 : section.section_order}`;
}

/** An answer the other side can give, and where it leads. */
export interface ScriptBranch {
  id: string;
  user_id: string;
  script_id: string;
  from_section_id: string;
  to_section_id: string;
  label: string;
  position: number;
  /**
   * Which side of the box the arrow leaves and enters on the canvas
   * ('top' | 'right' | 'bottom' | 'left'). Purely how it is drawn - the
   * branch means the same thing whichever side it is attached to.
   */
  from_handle?: string | null;
  to_handle?: string | null;
  /** Was diese Antwort für den Anruf bedeutet - siehe `ScriptSection.outcome`. */
  outcome?: string | null;
  created_at?: string;
}

/** An answer no branch covered, noted during a run. */
export interface ScriptOpenAnswer {
  id: string;
  user_id: string;
  script_id: string;
  from_section_id: string;
  answer_text: string;
  continued_to_section_id?: string | null;
  resolved: boolean;
  created_at?: string;
}

export interface LearningProgress {
  id: string;
  user_id: string;
  section_id: string;
  /** How reliably the passage can be typed, 0-15. */
  reliability_score: number;
  /**
   * The same for saying it out loud. Kept apart from the typed score because
   * they are different skills: being able to write a passage says little about
   * being able to speak it under pressure, and speaking it is the point.
   * Missing on rows written before the spoken exercise scored anything.
   */
  speech_score?: number;
  /**
   * Clean runs in a row, reset by any mistake. The cue level moves on two,
   * not on one - a single lucky run is not a threshold.
   */
  clean_streak?: number;
  /**
   * How much of the text is still shown, 1-5. Stored rather than derived from
   * the score, because it may only move on once the criterion is met - and it
   * moves back down after a slip, which is the whole point of fading cues.
   * Missing means the lowest level.
   */
  cue_level?: LearningMode;
  last_practiced: string;
  /** When the passage is worth practising again. Missing means "now". */
  due_at?: string;
  /** The rung of the interval ladder this passage currently sits on. */
  interval_min?: number;
  /** How often it fell back after having been due. */
  lapses?: number;
}

export interface PracticeAttempt {
  id: string;
  user_id: string;
  section_id: string;
  mode: LearningMode;
  error_count: number;
  completed_at: string;
  typed_text: string;
  /** Typed or spoken. Missing on rows from before the spoken exercise scored. */
  channel?: PracticeChannel;
  /**
   * Die Fassung des Skripts, gegen die geübt wurde. `null` auf Zeilen von vor
   * dieser Spalte - unbekannt, nicht geraten.
   */
  script_version?: string | null;
}

export type PracticeChannel = 'typed' | 'spoken';

/**
 * Word for word, or by meaning.
 *
 * A sales script is a mixture: the opening, the positioning and the close are
 * worth learning verbatim, while needs analysis and free answers should stay
 * modular or the call sounds recited. So this belongs to the passage, not to
 * the script - a single switch per script would make that mixture impossible.
 */
export type Grading = 'verbatim' | 'gist';

export type RecordingKind = 'audio' | 'video';

