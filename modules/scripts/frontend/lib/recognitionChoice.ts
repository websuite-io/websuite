import type { SpeechEngine } from './settings';

/**
 * Welche Erkennung eine Übungsseite nimmt - dieselbe Regel auf allen drei Seiten.
 *
 * Bis 0.7 las nur die Sprechübung die Einstellung; die Tipp- und die Kettenübung
 * nahmen immer die Erkennung des Browsers, wenn es sie gab. Damit galt die Wahl
 * „Lokal" an zwei von drei Stellen nicht - und das Audio ging trotzdem hinaus.
 *
 * Lokal, wenn so eingestellt, oder wenn „automatisch" gilt und der Browser keine
 * eigene Erkennung hat. „Web Speech" ohne Unterstützung bleibt Web Speech: dann ist
 * der Knopf nicht verfügbar, statt still auf etwas anderes auszuweichen.
 */
export function usesLocalRecognition(
  choice: SpeechEngine,
  webSpeechSupported: boolean,
  /** Ist die Erweiterung `scripts.whisper` an (`hasLocalRecognition`)? Ohne sie gibt es nur Web Speech. */
  localAvailable = true
): boolean {
  if (!localAvailable) return false;
  return choice === 'local' || (choice === 'auto' && !webSpeechSupported);
}
