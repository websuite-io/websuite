/**
 * Das gemeinsame Vokabular der Plattform.
 *
 * Was hier steht, bedeutet in jedem Modul dasselbe. Was nur in einem Modul
 * etwas bedeutet, gehört zu dem Modul - siehe `modules/scripts/frontend/types.ts`.
 *
 * Vorher lag beides in einer Datei: `Brightness` stand neben `ScriptSection`,
 * und 33 Dateien hingen daran. Damit zog jeder Plattformteil die
 * Skript-Fachlichkeit mit, und ein zweites Modul hätte sie ebenso geerbt.
 */

/**
 * Die Helligkeit, wie man sie einstellt.
 *
 * `system` ist ein echter Wert und nicht die Abwesenheit einer Wahl - ohne ihn
 * kommt man nach dem ersten Klick nie wieder zu „folge dem System" zurück.
 */
export type Brightness = 'system' | 'light' | 'dark';

/** Die Helligkeit, wie sie gerade aussieht - abgeleitet, keine Einstellung. */
export type Mode = 'light' | 'dark';
