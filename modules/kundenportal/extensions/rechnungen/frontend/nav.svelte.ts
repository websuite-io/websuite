/**
 * Ob der Eintrag „Rechnungen“ in der Seitenleiste des Portals steht: nur wenn ein Admin die eigene
 * Seite eingeschaltet hat (`own_page`) und die Organisation Rechnungen hat - sonst führte er zu einer
 * leeren Seite. Einmal gefragt, beim ersten Zeichnen der Leiste.
 */
import { loadInvoices, loadPortalInvoiceSettings } from './invoices';

export const nav = $state({ has: false });
let asked = false;

export function hasInvoicePage(): boolean {
  if (!asked) {
    asked = true;
    loadPortalInvoiceSettings()
      .then(async ({ own_page }) => {
        if (own_page) nav.has = (await loadInvoices()).length > 0;
      })
      .catch(() => {});
  }
  return nav.has;
}
