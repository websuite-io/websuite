/**
 * Maps German number words and digits onto one canonical form.
 *
 * Speech recognisers decide for themselves whether to write a spoken number as
 * a word or as digits - "zwei drei" usually comes back as "23". The script
 * spells it out, so a literal comparison reports errors that the speaker never
 * made. Everything numeric is therefore reduced to its value before matching.
 */

const UNITS: Record<string, number> = {
  null: 0,
  ein: 1, eins: 1, eine: 1, einer: 1, einen: 1,
  zwei: 2, zwo: 2,
  drei: 3,
  vier: 4,
  'fünf': 5, fuenf: 5,
  sechs: 6,
  sieben: 7,
  acht: 8,
  neun: 9
};

const TEENS: Record<string, number> = {
  zehn: 10,
  elf: 11,
  'zwölf': 12, zwoelf: 12,
  dreizehn: 13,
  vierzehn: 14,
  'fünfzehn': 15, fuenfzehn: 15,
  sechzehn: 16,
  siebzehn: 17,
  achtzehn: 18,
  neunzehn: 19
};

const TENS: Record<string, number> = {
  zwanzig: 20,
  'dreißig': 30, dreissig: 30,
  vierzig: 40,
  'fünfzig': 50, fuenfzig: 50,
  sechzig: 60,
  siebzig: 70,
  achtzig: 80,
  neunzig: 90
};

/** Ordinal adverbs are folded onto the plain value: "viertens" behaves as 4. */
const ORDINALS: Record<string, number> = {
  erstens: 1, zweitens: 2, drittens: 3, viertens: 4,
  'fünftens': 5, fuenftens: 5, sechstens: 6, siebtens: 7, siebentens: 7,
  achtens: 8, neuntens: 9, zehntens: 10, elftens: 11, 'zwölftens': 12
};

/** Parses a written-out German number below one million. */
export function parseGermanNumber(input: string): number | null {
  const word = input.trim().toLowerCase();
  if (!word) return null;

  if (word in ORDINALS) return ORDINALS[word];
  if (word in TEENS) return TEENS[word];
  if (word in TENS) return TENS[word];
  if (word in UNITS) return UNITS[word];

  const thousandAt = word.lastIndexOf('tausend');
  if (thousandAt !== -1) {
    const head = word.slice(0, thousandAt);
    const tail = word.slice(thousandAt + 'tausend'.length);
    const factor = head ? parseGermanNumber(head) : 1;
    const rest = tail ? parseGermanNumber(tail) : 0;
    if (factor === null || rest === null) return null;
    return factor * 1000 + rest;
  }

  const hundredAt = word.lastIndexOf('hundert');
  if (hundredAt !== -1) {
    const head = word.slice(0, hundredAt);
    const tail = word.slice(hundredAt + 'hundert'.length);
    const factor = head ? parseGermanNumber(head) : 1;
    const rest = tail ? parseGermanNumber(tail) : 0;
    if (factor === null || rest === null) return null;
    return factor * 100 + rest;
  }

  // "einundzwanzig" - the unit is spoken before the ten.
  const undAt = word.indexOf('und');
  if (undAt > 0) {
    const unit = UNITS[word.slice(0, undAt)];
    const ten = TENS[word.slice(undAt + 3)];
    if (unit !== undefined && ten !== undefined) return unit + ten;
  }

  return null;
}

/**
 * Returns the canonical form of a word: its numeric value when it is a number
 * in any notation, otherwise the word unchanged.
 */
export function canonicalizeWord(word: string): string {
  if (/^\d+$/.test(word)) return String(Number(word));
  const parsed = parseGermanNumber(word);
  return parsed === null ? word : String(parsed);
}

/**
 * A run of digits that a recogniser glued together, e.g. "23" for a spoken
 * "zwei drei". Returned as the individual digits so a caller can try matching
 * them against consecutive words when the whole number does not fit.
 */
export function splitDigits(word: string): string[] | null {
  if (!/^\d{2,}$/.test(word)) return null;
  return word.split('');
}

/**
 * Splits digit runs that a recogniser glued together, but only where the
 * script actually asks for the separate digits.
 *
 * "zwei drei" comes back as "23"; expanding it lets the two words line up.
 * A year like "2026" must stay whole, so a run is only split when its own
 * value appears nowhere in the script while every one of its digits does.
 */
export function expandGluedDigits(actualWords: string[], expectedWords: string[]): string[] {
  const expected = new Set(expectedWords.map(canonicalizeWord));

  return actualWords.flatMap((word) => {
    const digits = splitDigits(word);
    if (!digits) return [word];
    if (expected.has(canonicalizeWord(word))) return [word];
    return digits.every((digit) => expected.has(digit)) ? digits : [word];
  });
}
