/**
 * Fragen und Antworten, wie sie die Bausteine (`projekte.bausteine`) haben - ohne Svelte, damit es Vitest
 * prüft. Hier im Modul (und über `public/` erreichbar), damit das Team und das Kunden-Portal
 * (`kundenportal.bausteine`) dieselben Felder, denselben Fortschritt und dieselben Pflichtfragen rechnen.
 *
 * - Eine Frage: `{id, label, kind, required, help, choices, section}` - wie `questions.py` am Server.
 * - Ein Bereich: `{id, label, help}`; Fragen älterer Arten ohne Bereich kommen in `DEFAULT_SECTION`.
 * - Eine Antwort: Text, bei Fragen der Art „Liste“ mehrere Einträge; Dateifragen haben Dateien statt Text.
 */

/** Die Arten einer Frage. */
export type QuestionKind = 'text' | 'long' | 'choice' | 'link' | 'list' | 'file';

export interface Question {
  id: string;
  label: string;
  kind: QuestionKind;
  required: boolean;
  help: string;
  choices?: string[];
  /** Der Bereich, in dem die Frage steht (`Section.id`). */
  section?: string;
}

/** Ein Bereich einer Bausteinart - etwa „Zielgruppe“ oder „Positionierung“. */
export interface Section {
  id: string;
  label: string;
  help: string;
}

/** Eine Antwort: Text, bei Fragen der Art „Liste“ mehrere Einträge. */
export type Answer = string | string[];

/** Wie am Server (`questions.DEFAULT_SECTION`): der Bereich ohne Namen für Fragen älterer Arten. */
export const DEFAULT_SECTION = 'allgemein';

/**
 * Wie `questions.with_sections` am Server: jede Frage in einem Bereich, den es gibt (sonst im ersten);
 * gibt es Fragen, aber keinen Bereich, entsteht einer ohne Namen. Für ältere Arten und frisch Gelesenes.
 */
export function withSections(questions: Question[], sections: Section[] | null | undefined): { questions: Question[]; sections: Section[] } {
  const list = [...(sections ?? [])].map((s) => ({ id: s.id, label: s.label ?? '', help: s.help ?? '' }));
  if (questions.length && !list.length) list.push({ id: DEFAULT_SECTION, label: '', help: '' });
  const known = new Set(list.map((s) => s.id));
  const placed = questions.map((q) => ({ ...q, help: q.help ?? '', section: q.section && known.has(q.section) ? q.section : list[0]?.id }));
  const order = new Map(list.map((s, n) => [s.id, n]));
  placed.sort((a, b) => (order.get(a.section ?? '') ?? 0) - (order.get(b.section ?? '') ?? 0));
  return { questions: placed, sections: list };
}

/** Die Fragen eines Bereichs in ihrer Reihenfolge. */
export function questionsIn(questions: Question[], sectionId: string): Question[] {
  return questions.filter((q) => q.section === sectionId);
}

/** Ist die Frage beantwortet? Listen mit mindestens einem Eintrag, Dateifragen mit Datei. */
export function answered(question: Question, answers: Record<string, Answer | undefined>, fileQuestions: Set<string>): boolean {
  if (question.kind === 'file') return fileQuestions.has(question.id);
  const value = answers[question.id];
  if (Array.isArray(value)) return value.some((entry) => entry.trim());
  return Boolean((value ?? '').trim());
}

/** Die Pflichtfragen ohne Antwort (Dateifragen: ohne Datei) - der Server prüft dasselbe beim Fertigsetzen. */
export function missingRequired(questions: Question[], answers: Record<string, Answer | undefined>, fileQuestions: Set<string>): string[] {
  return questions.filter((q) => q.required && !answered(q, answers, fileQuestions)).map((q) => q.label);
}

/** Wie weit ein Baustein ist: beantwortete Pflichtfragen von allen. */
export function progress(questions: Question[], answers: Record<string, Answer | undefined>, fileQuestions: Set<string>): { done: number; total: number } {
  const required = questions.filter((q) => q.required);
  return { done: required.filter((q) => answered(q, answers, fileQuestions)).length, total: required.length };
}

/** Antworten zum Speichern: Listen ohne leere Einträge, leere Antworten weg. */
export function cleanAnswers(questions: Question[], answers: Record<string, Answer | undefined>): Record<string, Answer> {
  const out: Record<string, Answer> = {};
  for (const question of questions) {
    if (question.kind === 'file') continue;
    const value = answers[question.id];
    if (Array.isArray(value)) {
      const entries = value.map((x) => x.trim()).filter(Boolean);
      if (entries.length) out[question.id] = entries;
    } else if (value && value.trim()) out[question.id] = value;
  }
  return out;
}

