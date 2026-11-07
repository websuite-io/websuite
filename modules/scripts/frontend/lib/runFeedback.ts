import type { WordStatus } from './readAlong';

/**
 * Was ein Beitrag am Platz `scripts.run.feedback` bekommt (1.0, `scripts.coach`): der Wortvergleich
 * des letzten gesprochenen Durchgangs - welche Wörter des Skripts sicher, ungefähr oder gar nicht kamen,
 * und was zusätzlich gesagt wurde. Kein Ton: die Aufnahme bleibt, wo sie ist.
 */
// Ein Typ statt einer Schnittstelle, damit er als Props an `<Contributions>` passt (`Record<string, unknown>`).
export type RunFeedbackProps = {
  scriptId: string;
  /** Die Abschnitte des gegangenen Pfads, in Reihenfolge. */
  sectionIds: string[];
  /** Je Wort des Skripts (ohne Regieanweisungen): wie geschrieben und wie es kam. */
  words: { word: string; status: WordStatus }[];
  /** Erkannte Wörter, die zu keinem des Skripts passten (meist Füllwörter). */
  extra: string[];
  /** Dauer des Durchgangs in Sekunden. */
  seconds: number;
};
