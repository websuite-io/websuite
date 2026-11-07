/**
 * The other side, out loud.
 *
 * In a real call the objection arrives through the ear, unannounced. On
 * screen it arrives as a row of buttons carrying the answer in writing, which
 * turns recognising an objection - the actual skill - into reading. Speaking
 * the answer and withholding the buttons puts that back.
 *
 * Deliberately not used to read the script itself: listening to a passage
 * being recited is the one practice method that reliably feels productive
 * and is not.
 */

let voice: SpeechSynthesisVoice | null = null;
let voicesRequested = false;

export function isAvailable(): boolean {
  return typeof window !== 'undefined' && 'speechSynthesis' in window;
}

/**
 * Voices arrive asynchronously in most browsers, and on the very first call
 * the list is usually still empty - hence the retry on `voiceschanged`
 * rather than a single lookup.
 */
function pickVoice(): SpeechSynthesisVoice | null {
  if (!isAvailable()) return null;
  if (voice) return voice;

  const voices = window.speechSynthesis.getVoices();
  if (voices.length === 0) {
    if (!voicesRequested) {
      voicesRequested = true;
      window.speechSynthesis.addEventListener('voiceschanged', () => pickVoice(), { once: true });
    }
    return null;
  }

  voice =
    voices.find((v) => v.lang === 'de-DE' && v.localService) ??
    voices.find((v) => v.lang === 'de-DE') ??
    voices.find((v) => v.lang.startsWith('de')) ??
    null;

  return voice;
}

export interface SpeakOptions {
  /** 1 is the browser default; the other side of a call is rarely hurried. */
  rate?: number;
  onEnd?: () => void;
}

/**
 * Says one line. Anything still being spoken is cut off first - two voices
 * over each other is worse than a clipped one.
 */
export function speak(text: string, options: SpeakOptions = {}): boolean {
  const line = text.trim();
  if (!isAvailable() || !line) return false;

  cancel();

  const utterance = new SpeechSynthesisUtterance(line);
  const selected = pickVoice();
  if (selected) utterance.voice = selected;
  utterance.lang = selected?.lang ?? 'de-DE';
  utterance.rate = options.rate ?? 0.95;
  if (options.onEnd) utterance.addEventListener('end', options.onEnd);

  window.speechSynthesis.speak(utterance);
  return true;
}

/** Must be called when leaving a page: speech outlives the component. */
export function cancel(): void {
  if (!isAvailable()) return;
  window.speechSynthesis.cancel();
}

/**
 * Which answer the other side gives - drawn rather than chosen.
 *
 * Picking your own objection means practising the branch you already expect;
 * the point of a branching script is the one you did not.
 */
export function pickRandom<T>(items: T[]): T | null {
  if (items.length === 0) return null;
  return items[Math.floor(Math.random() * items.length)];
}
