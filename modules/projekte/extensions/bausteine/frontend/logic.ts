/**
 * Was die Bausteine im Browser rechnen - ohne Svelte, damit es Vitest prüft.
 *
 * - „So erstellst du das“ ist Markdown; gelesen und gezeichnet vom Blockeditor des Core (`Markdown.svelte`).
 * - Stand eines Bausteins (`missing`, `draft`, `stale`, `ready`) mit Punktfarbe aus den Tokens.
 * - Bereiche und Fragen bearbeiten (`withSections`, `moveQuestion`, `emptyQuestion`, `choicesFrom`), offene
 *   Pflichtfragen (`missingRequired`) und Fortschritt (`progress`), Antworten mit Listen (`cleanAnswers`).
 */

import { questionsIn, type Question, type QuestionKind, type Section } from '#modules/projekte/public/index.ts';

// Fragen, Bereiche und Antworten stehen seit 0.4 bei den Projekten (`public/`) - das Kunden-Portal füllt sie
// mit demselben Feld (`kundenportal.bausteine`). Hier für die Seiten der Bausteine weitergereicht.
export {
  DEFAULT_SECTION, answered, cleanAnswers, missingRequired, progress, questionsIn, withSections,
  type Answer, type Question, type QuestionKind, type Section
} from '#modules/projekte/public/index.ts';

export type AssetState = 'missing' | 'draft' | 'stale' | 'ready';

/** Punktfarbe und Name je Stand - Farben nur über Tokens. */
export const STATES: Record<AssetState, { dot: string; labelKey: string }> = {
  missing: { dot: 'bg-muted-foreground/40', labelKey: 'projekte.bausteine.state.missing' },
  draft: { dot: 'bg-info', labelKey: 'projekte.bausteine.state.draft' },
  stale: { dot: 'bg-warning', labelKey: 'projekte.bausteine.state.stale' },
  ready: { dot: 'bg-success', labelKey: 'projekte.bausteine.state.ready' }
};

/** Wie `state_of` am Server: fertig und gültig ist bereit, abgelaufen „zu prüfen“. */
export function stateOf(asset: { status: string; valid_until: string | null } | null | undefined, today = new Date()): AssetState {
  if (!asset) return 'missing';
  if (asset.status !== 'done') return 'draft';
  const day = today.toISOString().slice(0, 10);
  return asset.valid_until && asset.valid_until < day ? 'stale' : 'ready';
}

export const KINDS: QuestionKind[] = ['text', 'long', 'choice', 'link', 'list', 'file'];

/** Eine Frage beim Bearbeiten: die Auswahl als Text, je Zeile eine. */
export type DraftQuestion = Question & { choicesText: string };

/** Eine Kennung für einen neuen Bereich oder eine neue Frage - wie der Server sie vergibt (8 Zeichen). */
export function newId(): string {
  return Math.random().toString(16).slice(2, 10).padEnd(8, '0');
}

export function emptyQuestion(section = ''): Question {
  return { id: newId(), label: '', kind: 'text', required: false, help: '', section };
}

export function emptySection(label = ''): Section {
  return { id: newId(), label, help: '' };
}

/** Ein Eintrag an eine andere Stelle - `to` ist die Stelle nach dem Verschieben (wie im Modul Skript). */
export function moveTo<T>(items: T[], from: number, to: number): T[] {
  if (from === to || from < 0 || from >= items.length) return items;
  const next = [...items];
  const [moved] = next.splice(from, 1);
  next.splice(Math.max(0, Math.min(to, next.length)), 0, moved);
  return next;
}

/**
 * Eine Frage innerhalb ihres Bereichs verschieben (`to` ist die Stelle im Bereich) oder in einen anderen
 * Bereich (dort ans Ende). Die Liste bleibt nach Bereichen geordnet - wie der Server sie speichert.
 */
export function moveQuestion(questions: Question[], sections: Section[], id: string, target: { section?: string; index?: number }): Question[] {
  const question = questions.find((q) => q.id === id);
  if (!question) return questions;
  const section = target.section ?? question.section ?? '';
  const rest = questions.filter((q) => q.id !== id);
  const inTarget = questionsIn(rest, section);
  const index = Math.max(0, Math.min(target.index ?? inTarget.length, inTarget.length));
  const moved = { ...question, section };
  const grouped = sections.map((s) => {
    const own = questionsIn(rest, s.id);
    return s.id === section ? [...own.slice(0, index), moved, ...own.slice(index)] : own;
  });
  return grouped.flat();
}

/** Auswahl als Zeilen im Textfeld - leere und doppelte fallen weg. */
export function choicesFrom(text: string): string[] {
  return [...new Set(text.split('\n').map((x) => x.trim()).filter(Boolean))];
}

/**
 * Wohin „Zurück“ führt: nur ein Weg innerhalb der App (`/…`, nicht `//…`) - sonst die Seite „Bausteine“.
 * So wird aus `?von=` kein Sprung auf eine fremde Seite.
 */
export function backPath(value: string | null | undefined): string {
  const path = (value ?? '').trim();
  return path.startsWith('/') && !path.startsWith('//') && !path.includes('\\') && !path.includes(':') ? path : '/projekte/bausteine';
}

/**
 * Die Seite eines Bausteins: der vorhandene unter `/projekte/bausteine/<id>`, ein neuer unter
 * `/projekte/bausteine/neu?art=…&organisation=…` (entsteht beim ersten Speichern, `projekt`: entstanden in).
 * `from`: wohin „Zurück“ führt (die Seite, von der man kam).
 */
export function assetHref(target: { assetId?: string | null; typeId: string; organizationId: string; projectId?: string | null; from?: string }): string {
  const query = new URLSearchParams();
  if (!target.assetId) {
    query.set('art', target.typeId);
    query.set('organisation', target.organizationId);
    if (target.projectId) query.set('projekt', target.projectId);
  }
  if (target.from) query.set('von', target.from);
  const text = query.toString();
  return `/projekte/bausteine/${target.assetId ?? 'neu'}${text ? `?${text}` : ''}`;
}
