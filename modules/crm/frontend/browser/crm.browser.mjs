/**
 * Browser-Tests des CRM - `npm run test:browser -- --nur crm` (`core/tools/browser-test.mjs`).
 *
 * Unbestätigte Adresse (Kunden-Portal 1.0): ein Kontakt, dessen Adresse aus dem Portal kommt
 * (`email_unconfirmed`), zeigt an Organisation und Kontakt einen Punkt mit Tooltip; „Adresse bestätigen“
 * nimmt ihn weg. Mit `CRM_FOTOS=<ordner>`: Bildschirmfotos hell/dunkel bei 390 und 1280 px.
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
      await page.screenshot({ path: join(folder, `${name}-${width}-${scheme}.png`), fullPage: true });
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth);
      assert.equal(overflow, false, `Seite scrollt quer bei ${width} px`);
    }
  }
  await page.emulateMedia({ colorScheme: 'light' });
  await page.setViewportSize({ width: 1280, height: 800 });
}

export const tests = [
  {
    name: 'unbestätigte Adresse: Punkt, Tooltip, bestätigen',
    /** @param {Ctx} ctx */
    async run({ page, api, step }) {
      const [org] = await api('POST', '/api/db/crm_organizations', { name: 'Acme Portal' });
      const [contact] = await api('POST', '/api/db/crm_contacts', {
        organization_id: org.id, first_name: 'Opfer', last_name: 'Fremd', email: 'opfer@andere.example', email_unconfirmed: true
      });
      const dot = page.getByRole('img', { name: /nicht bestätigt/ });

      step('Organisation: Punkt neben dem Kontakt');
      await page.goto(`/crm/organisation/${org.id}`);
      await dot.first().waitFor();
      await photos(page, 'organisation-unbestaetigt');

      step('Kontakt: Punkt mit Tooltip und „Adresse bestätigen“');
      await page.goto(`/crm/kontakt/${contact.id}`);
      await dot.waitFor();
      await dot.hover();
      await page.getByText('ordnet keine Mails und Formulare zu').first().waitFor();
      await page.mouse.move(0, 0);
      await photos(page, 'kontakt-unbestaetigt');
      await page.getByRole('button', { name: 'Adresse bestätigen' }).click();
      await page.getByText('Adresse bestätigt.').waitFor();
      await dot.waitFor({ state: 'detached' });
      const [saved] = await api('GET', `/api/db/crm_contacts?id=eq.${contact.id}`);
      assert.equal(saved.email_unconfirmed, false);
    }
  }
];
