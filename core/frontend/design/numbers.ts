/**
 * Nummern lesbar zeigen (Core 1.3.8, „Nummern lesbar zeigen“): gespeichert, verlinkt, exportiert und
 * kopiert wird eine Nummer, wie sie ist (`O3305PR1T1`), angezeigt mit Strichen zwischen ihren Gliedern
 * (`O3305-PR1-T1`) - `RecordNumber.svelte`. Die Suche nimmt die Striche wieder heraus
 * (`database/numbers.py`), so findet man, was man sieht.
 *
 * Die Regel kennt kein Modul, nur die Form: Glieder aus Buchstaben und Zahl (`O3305`, `P1002`, `PR8`,
 * `T3`), davor höchstens ein Kurzzeichen des Unternehmens mit Strich (`OM-`), das stehen bleibt.
 * Was anders aussieht (`ACC-SINV-2026-0001`, `KD-12`, eine Zahl, leer), bleibt unverändert.
 */

const COMPANY = /^[A-Z0-9]{2,6}$/;
const CHAIN = /^(?:[A-Za-z]+\d+)+$/;

/** `O13398P1002PR8T3` → `O13398-P1002-PR8-T3`; `OM-O3305PR1` → `OM-O3305-PR1`; was nicht passt, bleibt. */
export function formatNumber(code: string | null | undefined): string {
  const value = (code ?? '').trim();
  let company = '';
  let rest = value;
  const dash = value.indexOf('-');
  if (dash > 0 && COMPANY.test(value.slice(0, dash)) && CHAIN.test(value.slice(dash + 1))) {
    company = value.slice(0, dash + 1);
    rest = value.slice(dash + 1);
  }
  if (!CHAIN.test(rest)) return value;
  return company + (rest.match(/[A-Za-z]+\d+/g) ?? []).join('-');
}

const LONG = /^(?:[A-Z0-9]{2,6}-)?(?:[A-Za-z]+\d+){2,}$/;

/**
 * Platzhalter einer Meldung (Glocke) lesbar zeigen: der Platzhalter `number` und jeder Wert, der wie eine
 * Nummer aus mehreren Gliedern aussieht (`O3305PR1T1`). Ein Wort wie „V2“ bleibt, wie es ist.
 */
export function formatParams<T extends Record<string, unknown>>(params: T | null | undefined): T | undefined {
  if (!params) return undefined;
  const out: Record<string, unknown> = { ...params };
  for (const [key, value] of Object.entries(params)) {
    if (typeof value === 'string' && (key === 'number' || LONG.test(value))) out[key] = formatNumber(value);
  }
  return out as T;
}
