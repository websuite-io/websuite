import { getWords } from './errorDetection';
import { canonicalizeWord } from './numberWords';
import { similarity } from './readAlong';
import { textToType } from './scriptMarkup';

/**
 * Graded by meaning instead of by wording.
 *
 * A sales script is not one kind of text. The opening, the positioning and
 * the close are worth learning word for word - they are built to land in a
 * particular order. A needs question or an answer to an objection is not:
 * recited verbatim it sounds recited, which is the thing it was written to
 * avoid. For those passages what has to survive is the substance.
 *
 * So a passage can be marked on whether the points came across, not on
 * whether the sentence matched. Which points those are is the author's call;
 * the suggestion here is only a starting point.
 */

/**
 * Words that carry no content of their own. Only used to propose key words -
 * never to mark, so a word wrongly on this list costs a suggestion and
 * nothing else.
 */
const STOPWORDS = new Set([
  'aber', 'alle', 'allem', 'allen', 'aller', 'alles', 'als', 'also', 'am', 'an', 'ander',
  'anders', 'auch', 'auf', 'aus', 'bei', 'beim', 'bin', 'bis', 'bist', 'da', 'damit', 'dann',
  'das', 'dass', 'dein', 'deine', 'dem', 'den', 'denn', 'der', 'des', 'dessen', 'dich', 'die',
  'dies', 'diese', 'diesem', 'diesen', 'dieser', 'dieses', 'dir', 'doch', 'dort', 'du',
  'durch', 'ein', 'eine', 'einem', 'einen', 'einer', 'eines', 'er', 'es', 'etwas', 'euer',
  'eure', 'für', 'ganz', 'gar', 'gegen', 'gewesen', 'hab', 'habe', 'haben', 'hat', 'hatte',
  'hatten', 'hier', 'hin', 'ich', 'ihm', 'ihn', 'ihnen', 'ihr', 'ihre', 'im', 'in', 'indem',
  'ins', 'ist', 'ja', 'je', 'jede', 'jedem', 'jeden', 'jeder', 'jedes', 'jetzt', 'kann',
  'kannst', 'können', 'mal', 'man', 'mein', 'meine', 'mich', 'mir', 'mit', 'muss', 'müssen',
  'nach', 'nicht', 'nichts', 'noch', 'nun', 'nur', 'ob', 'oder', 'ohne', 'schon', 'sehr',
  'sein', 'seine', 'seit', 'sich', 'sie', 'sind', 'so', 'soll', 'sollen', 'sondern', 'über',
  'um', 'und', 'uns', 'unser', 'unsere', 'unter', 'viel', 'vom', 'von', 'vor', 'war', 'waren',
  'was', 'wenn', 'werden', 'wie', 'wieder', 'wir', 'wird', 'wo', 'wollen', 'würde', 'zu',
  'zum', 'zur', 'zwar'
]);

export function isStopword(word: string): boolean {
  const [normalized] = getWords(word);
  return normalized ? STOPWORDS.has(normalized) : true;
}

/**
 * A first pass at what the passage is about: its content words, longest
 * first, since a long word in German is usually the specific one.
 * Meant to be corrected by hand, not trusted.
 */
export function suggestKeyWords(raw: string, max = 8): string[] {
  const seen = new Set<string>();
  const candidates: string[] = [];

  for (const word of getWords(textToType(raw))) {
    if (word.length < 4 || isStopword(word) || seen.has(word)) continue;
    seen.add(word);
    candidates.push(word);
  }

  return candidates.sort((a, b) => b.length - a.length).slice(0, max).sort();
}

export interface GistResult {
  hits: string[];
  missed: string[];
  /** 0..1 over the key words. */
  coverage: number;
}

/** A paraphrase rarely uses the exact form - "Empfehlung" for
 *  "Empfehlungen" is the point being made, not a mistake. */
const NEAR_ENOUGH = 0.8;

export function gradeGist(keyWords: string[], spoken: string): GistResult {
  const wanted = keyWords.map((word) => getWords(word)[0]).filter(Boolean);
  if (wanted.length === 0) return { hits: [], missed: [], coverage: 1 };

  const said = getWords(spoken).map(canonicalizeWord);
  const hits: string[] = [];
  const missed: string[] = [];

  for (const word of wanted) {
    const key = canonicalizeWord(word);
    const found = said.some(
      (spokenWord) => spokenWord === key || similarity(spokenWord, key) >= NEAR_ENOUGH
    );
    (found ? hits : missed).push(word);
  }

  return { hits, missed, coverage: hits.length / wanted.length };
}

/** From here the substance came across. */
export const GIST_PASS = 0.9;

export function gistPassed(result: GistResult): boolean {
  return result.coverage >= GIST_PASS;
}
