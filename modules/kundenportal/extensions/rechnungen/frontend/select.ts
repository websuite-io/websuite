/**
 * Welche Rechnungen eine Liste zeigt - je nach Platz (`InvoiceList.svelte`):
 *
 * - `all` (eigene Seite „Rechnungen“, wenn eingeschaltet): alle, in jedem Stand
 * - `numbers` (Seite einer Leistung): genau diese, in jedem Stand
 * - `exclude` (Seite „Leistungen“): alle, die zu keiner Leistung gehören
 * - sonst (Übersicht): nur offene - noch nicht ganz bezahlt -, höchstens `limit * 2`
 *
 * Die Reihenfolge bleibt die des Servers (neueste zuerst).
 */

export interface InvoiceChoice {
  /** Eigene Seite „Rechnungen“ - alle. */
  all?: boolean;
  /** Nummern einer Leistung - nur diese. */
  numbers?: string[];
  /** Nummern, die schon bei einer Leistung stehen - alle anderen. */
  exclude?: string[];
  /** Auf der Übersicht: wie viele es etwa sein sollen; gezeigt werden höchstens doppelt so viele. */
  limit?: number;
}

/** Offen heißt: noch nicht ganz bezahlt - offen, überfällig, teilweise bezahlt. */
export const isOpen = (invoice: { outstanding_amount: string }) => Number(invoice.outstanding_amount) > 0;

export function selectInvoices<T extends { number: string; outstanding_amount: string }>(invoices: T[], choice: InvoiceChoice): T[] {
  if (choice.all) return invoices;
  if (choice.numbers) {
    const wanted = new Set(choice.numbers);
    return invoices.filter((invoice) => wanted.has(invoice.number));
  }
  if (choice.exclude) {
    const taken = new Set(choice.exclude);
    return invoices.filter((invoice) => !taken.has(invoice.number));
  }
  const open = invoices.filter(isOpen);
  return choice.limit === undefined ? open : open.slice(0, Math.max(0, choice.limit * 2));
}
