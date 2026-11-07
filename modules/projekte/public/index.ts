/**
 * Die öffentliche Schnittstelle der Projekte im Frontend - für die Erweiterungen der Projekte und für
 * Module mit `projekte` in `depends_on`. Alles andere in `modules/projekte/` darf sich ohne Ankündigung ändern.
 */

// Ein Abschnitt unter „Verbindungen“ (Platz `projekte.project.links`) - damit alle Beiträge gleich aussehen.
export { default as LinkSection } from '../frontend/components/LinkSection.svelte';
// Farbe und Name eines Status (Aufgaben, und Tickets mit denselben Werten).
export { TASK_STATUSES, taskStatus } from '../frontend/lib/status';
// Fragen und Antworten der Bausteine (`projekte.bausteine`) - dasselbe Feld und dieselbe Rechnung im Team und
// im Kunden-Portal (`kundenportal.bausteine`).
export { default as AnswerField } from '../frontend/components/AnswerField.svelte';
export {
  DEFAULT_SECTION, answered, cleanAnswers, missingRequired, progress, questionsIn, withSections,
  type Answer, type Question, type QuestionKind, type Section
} from '../frontend/lib/answers';
