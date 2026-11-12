/**
 * Browser-Test „Edition“ (Plan `docs/roadmap/v1-3/editionen.md`) - `npm run test:browser -- --nur core`.
 *
 * Ohne Schlüssel: Abzeichen „Community“ in der Kopfzeile, Karte „Edition“ unter Einstellungen → Über, Dialog
 * zum Eintragen; ein Schlüssel, der nicht gilt, wird mit Meldung am Feld abgelehnt und nirgends gezeigt. Mit
 * `EDITION_FOTOS=<ordner>`: Bildschirmfotos hell/dunkel bei 390 und 1280 px.
 */
import assert from 'node:assert/strict';
import { join } from 'node:path';

/** @param {import('playwright-core').Page} page @param {string} name */
async function photos(page, name) {
  const folder = process.env.EDITION_FOTOS;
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
    name: 'Edition: Community ohne Schlüssel, Karte, ungültiger Schlüssel wird abgelehnt',
    /** @param {{ page: import('playwright-core').Page, step: (text: string) => void }} ctx */
    async run({ page, step }) {
      step('Kopfzeile: Abzeichen Community - mit „Beta“, solange das Produkt Beta ist (product.json)');
      await page.goto('/settings?tab=ueber');
      const badge = page.getByLabel('Community Beta', { exact: true });
      await badge.first().waitFor();
      assert.match(await badge.first().innerText(), /Community · Beta/);

      step('Karte „Edition“ mit Knopf „Schlüssel eintragen“');
      await page.getByRole('button', { name: 'Schlüssel eintragen' }).waitFor();
      await photos(page, 'edition');

      step('Dialog: ein ungültiger Schlüssel wird abgelehnt und nicht angezeigt');
      await page.getByRole('button', { name: 'Schlüssel eintragen' }).click();
      const field = page.getByLabel('Schlüssel', { exact: true });
      assert.equal(await field.getAttribute('type'), 'password');
      await field.fill('wsb1.geheim.geheim');
      await page.getByRole('button', { name: 'Eintragen', exact: true }).click();
      await page.locator('#edition-key-error').waitFor();
      const text = await page.locator('body').innerText();
      assert.ok(!text.includes('wsb1.geheim.geheim'), 'der Schlüssel darf nirgends als Text stehen');
      await photos(page, 'edition-dialog');
    }
  },
  {
    name: 'Einrichtung: nach der Lizenz kommt der Schritt Edition, ohne Schlüssel geht es weiter',
    /** @param {{ page: import('playwright-core').Page, step: (text: string) => void }} ctx */
    async run({ page, step }) {
      step('Lizenz für die Seite als „noch nicht bestätigt“ ausgeben');
      let accepted = false;
      await page.route('**/api/license', async (route) => {
        if (route.request().method() !== 'GET') return route.continue();
        const response = await route.fetch();
        const body = await response.json();
        await route.fulfill({ response, json: { ...body, accepted } });
      });
      await page.route('**/api/license/accept', async (route) => {
        accepted = true;
        await route.continue();
      });
      await page.goto('/einrichtung');
      await page.getByRole('button', { name: 'Weiter' }).click();

      step('Lizenz bestätigen');
      await page.getByRole('checkbox').click();
      await page.getByRole('button', { name: 'Zustimmen und weiter' }).click();

      step('Schritt Edition: Feld maskiert, Weiter ohne Eingabe');
      const field = page.getByLabel('Business-Schlüssel (freiwillig)');
      await field.waitFor();
      assert.equal(await field.getAttribute('type'), 'password');
      await photos(page, 'einrichtung-edition');
      await page.getByRole('button', { name: 'Weiter' }).click();
      await page.getByRole('heading', { level: 1 }).first().waitFor();
      assert.ok(!(await page.getByLabel('Business-Schlüssel (freiwillig)').count()), 'der Schritt Edition ist vorbei');
    }
  }
];
