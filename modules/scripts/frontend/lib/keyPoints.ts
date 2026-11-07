import { moveTo } from '#modules/scripts/frontend/lib/sectionOrder.ts';

/**
 * Stichpunkte: die Merksätze, die in der Übung einer nach dem anderen
 * aufgedeckt werden, wenn ein Abschnitt nicht kommen will.
 *
 * Bewusst nicht `tags.ts` mitbenutzt, obwohl beides Listen von Zeichenketten
 * sind. Tags sind eine Menge - ungeordnet, dedupliziert, ein Wort lang.
 * Stichpunkte sind eine Folge: ihre Reihenfolge ist die Reihenfolge, in der
 * geholfen wird, zwei gleichlautende an verschiedenen Stellen sind erlaubt,
 * und ein Merksatz ist ein halber Satz. Dieselbe Datenform, eine andere
 * Bedeutung - und `addTag` würde beides kaputt machen.
 */

/** Mehr Hilfen als das sind keine Hilfe mehr, sondern der Text noch einmal. */
export const MAX_KEY_POINTS = 12;
export const MAX_KEY_POINT_LENGTH = 120;

/**
 * Nur fürs Speichern gedacht: beim Tippen würde das Zusammenfassen von
 * Leerzeichen das gerade gesetzte wieder wegnehmen.
 */
export function normalizeKeyPoint(raw: string): string {
  return raw.replace(/\s+/g, ' ').trim().slice(0, MAX_KEY_POINT_LENGTH);
}

/**
 * Was wirklich in die Datenbank geht: leere Zeilen fallen weg, der Rest
 * behält seine Position. Verträgt `null` und `undefined`, weil Abschnitte aus
 * der Zeit vor diesem Feld keines haben.
 */
export function cleanKeyPoints(points: readonly string[] | null | undefined): string[] {
  return (points ?? [])
    .map(normalizeKeyPoint)
    .filter((point) => point.length > 0)
    .slice(0, MAX_KEY_POINTS);
}

/** Eine leere Zeile zum Tippen, solange noch Platz ist. */
export function addKeyPoint(points: readonly string[]): string[] {
  if (points.length >= MAX_KEY_POINTS) return [...points];
  return [...points, ''];
}

export function setKeyPoint(points: readonly string[], index: number, raw: string): string[] {
  if (index < 0 || index >= points.length) return [...points];
  const next = [...points];
  next[index] = raw.slice(0, MAX_KEY_POINT_LENGTH);
  return next;
}

export function removeKeyPointAt(points: readonly string[], index: number): string[] {
  return points.filter((_, i) => i !== index);
}

/**
 * Eine Stelle hoch oder runter. `moveTo` liest `to` als Zielposition *nach*
 * dem Verschieben - genau das, was ein Pfeil-Knopf meint.
 */
export function moveKeyPoint(points: readonly string[], from: number, to: number): string[] {
  if (to < 0 || to >= points.length) return [...points];
  return moveTo([...points], from, to);
}

/**
 * Einer mehr, aber nie mehr als es gibt.
 *
 * Eine Zeile als eigene Funktion, weil das die ganze Regel des Aufdeckens ist
 * und sie ohne gerenderte Übungsseite prüfbar sein soll.
 */
export function revealOneMore(revealed: number, total: number): number {
  return Math.min(revealed + 1, Math.max(0, total));
}
