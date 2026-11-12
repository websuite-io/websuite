/**
 * Beispieldaten aus der Checkliste (Onboarding, Core `platform/samples.py`) - `npm run test:browser -- --nur crm`.
 *
 * Ein Administrator öffnet im CRM „Erste Schritte“, legt Beispieldaten an, sieht sie in der Liste und entfernt
 * genau diese wieder. Mit `CRM_FOTOS=<ordner>`: Bildschirmfotos der Checkliste hell/dunkel bei 390 und 1280 px.
 */
import assert from 'node:assert/strict';
import { join } from 'node:path';

/** @typedef {{ page: import('playwright-core').Page, api: (method: string, path: string, body?: unknown) => Promise<any>, step: (text: string) => void }} Ctx */

/** @param {import('playwright-core').Page} page @param {string} name */
async function photos(page, name) {
  const folder = process.env.CRM_FOTOS;
  if (!folder) return;
  for (const scheme of /** @type {const} */ (['light', 'dark'])) {
    for (const width of [390, 1280]) {
      await page.emulateMedia({ colorScheme: scheme });
      await page.setViewportSize({ width, height: 900 });
      await page.waitForTimeout(300);
      await page.screenshot({ path: join(folder, `${name}-${width}-${scheme}.png`) });
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth);
      assert.equal(overflow, false, `Seite scrollt quer bei ${width} px`);
    }
  }
  await page.emulateMedia({ colorScheme: 'light' });
  await page.setViewportSize({ width: 1280, height: 800 });
}

export const tests = [
  {
    name: 'Beispieldaten: aus der Checkliste anlegen und genau diese entfernen',
    /** @param {Ctx} ctx */
    async run({ page, api, step }) {
      const echt = await api('POST', '/api/db/crm_organizations', { name: 'Echte GmbH' });

      step('Checkliste im CRM öffnen');
      await page.goto('/crm');
      await page.getByRole('button', { name: 'Erste Schritte' }).click();
      const create = page.getByRole('button', { name: 'Beispieldaten anlegen' });
      await create.waitFor();
      await photos(page, 'checkliste-beispieldaten');

      step('Anlegen: Meldung, Einträge in der Liste');
      await create.click();
      await page.getByText(/Beispieldaten angelegt \(\d+ Einträge\)/).waitFor();
      // Neu geladen: die Liste zeigt die Beispiele.
      await page.getByText('1 Eintrag').waitFor({ state: 'detached' });
      await page.getByRole('button', { name: 'Erste Schritte' }).click();
      const remove = page.getByRole('button', { name: 'Beispieldaten entfernen' });
      await remove.waitFor();
      await photos(page, 'checkliste-beispieldaten-angelegt');
      const orgs = await api('GET', '/api/db/crm_organizations?select=id,name');
      assert.ok(orgs.length > 2, `nur ${orgs.length} Organisationen`);

      step('Entfernen mit Rückfrage: nur die Echte GmbH bleibt');
      await remove.click();
      await page.getByRole('dialog').filter({ hasText: 'Beispieldaten von CRM entfernen?' })
        .getByRole('button', { name: 'Beispieldaten entfernen' }).click();
      await page.getByText('Beispieldaten entfernt').waitFor();
      await page.getByText('1 Eintrag').waitFor();
      const left = await api('GET', '/api/db/crm_organizations?select=id,name');
      assert.deepEqual(left.map((/** @type {any} */ o) => o.name), ['Echte GmbH']);
      assert.equal(left[0].id, echt[0].id);
    }
  }
];
