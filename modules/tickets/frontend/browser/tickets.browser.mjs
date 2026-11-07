/**
 * Browser-Tests der Tickets - `npm run test:browser -- --nur tickets` (`core/tools/browser-test.mjs`,
 * eigener Server mit Wegwerf-Datenbank).
 *
 * **Alle Tickets einer Organisation:** Die Karte „Tickets“ an der Organisation im CRM zeigt die neuesten
 * 50; der Satz darunter führt zur Liste der Tickets, gefiltert auf die Organisation - der Filter steht als
 * Chip über der Liste und lässt sich mit dem Kreuz entfernen. Mit `TICKETS_FOTOS=<ordner>` legt der Test
 * Bildschirmfotos hell/dunkel bei 390 und 1280 px ab (Seite der Organisation, Liste mit Chip, Anmeldung).
 */
import assert from 'node:assert/strict';
import { join } from 'node:path';

/** @typedef {{ page: import('playwright-core').Page, api: (method: string, path: string, body?: unknown) => Promise<any>, step: (text: string) => void }} Ctx */

/** @param {import('playwright-core').Page} page @param {string} folder @param {string} name */
async function photos(page, folder, name) {
  for (const scheme of /** @type {const} */ (['light', 'dark'])) {
    for (const width of [390, 1280]) {
      await page.emulateMedia({ colorScheme: scheme });
      await page.setViewportSize({ width, height: 900 });
      // Neu laden: die Seitenleiste richtet sich beim Laden nach der Breite.
      await page.reload({ waitUntil: 'networkidle' });
      await page.waitForTimeout(400);
      // Nach dem Klick steht die Liste sonst weiter unten - oben anfangen.
      await page.evaluate(() => {
        window.scrollTo(0, 0);
        for (const el of document.querySelectorAll('*')) if (el.scrollTop) el.scrollTop = 0;
      });
      // Statt `fullPage` (die feste Seitenleiste läge dann über dem Inhalt): ein Fenster so hoch wie die Seite.
      const height = await page.evaluate(() => Math.max(...[...document.querySelectorAll('*')].map((el) => el.scrollHeight)));
      await page.setViewportSize({ width, height: Math.min(Math.max(height, 900), 6000) });
      await page.waitForTimeout(300);
      await page.screenshot({ path: join(folder, `${name}-${width}-${scheme}.png`) });
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth);
      assert.equal(overflow, false, `${name} scrollt quer bei ${width} px`);
    }
  }
  await page.emulateMedia({ colorScheme: 'light' });
  await page.setViewportSize({ width: 1280, height: 800 });
}

export const tests = [
  {
    name: 'Organisation: Link zu allen Tickets, Filter als Chip',
    /** @param {Ctx} ctx */
    async run({ page, api, step }) {
      const folder = process.env.TICKETS_FOTOS;
      step('Organisation mit 51 offenen Tickets, eine zweite mit einem');
      const [muster] = await api('POST', '/api/db/crm_organizations', { name: 'Muster GmbH' });
      const [andere] = await api('POST', '/api/db/crm_organizations', { name: 'Andere AG' });
      await api('POST', '/api/db/tickets_tickets',
        Array.from({ length: 51 }, (_, i) => ({ title: `Drucker ${i + 1}`, organization_id: muster.id })));
      await api('POST', '/api/db/tickets_tickets', { title: 'Fremdes Anliegen', organization_id: andere.id });

      step('Seite der Organisation: „Die neuesten 50 …“ ist ein Link');
      await page.goto(`/crm/organisation/${muster.id}`, { waitUntil: 'networkidle', timeout: 120_000 });
      const link = page.locator('[data-organization-tickets]');
      await link.waitFor({ timeout: 20_000 });
      assert.equal(await link.getAttribute('href'), `/tickets?organisation=${muster.id}`);
      if (folder) await photos(page, folder, 'organisation');

      step('Klick: Liste der Tickets mit Chip „Organisation: Muster GmbH“');
      await link.click();
      await page.waitForURL(`**/tickets?organisation=${muster.id}`);
      const chip = page.locator('[data-filter-chip="organisation"]');
      await chip.waitFor({ timeout: 20_000 });
      await page.getByText('51 Einträge').waitFor({ timeout: 20_000 });
      await page.waitForFunction(() => document.querySelector('[data-filter-chip="organisation"]')?.textContent?.includes('Muster GmbH'));
      assert.equal(await page.getByText('Fremdes Anliegen').count(), 0);
      // Im Menü „Filter“ steht er nicht, und er zählt dort nicht mit.
      assert.equal(await page.getByRole('button', { name: /^Filter\s*\(/ }).count(), 0);
      if (folder) await photos(page, folder, 'tickets-chip');

      step('Kreuz am Chip: Filter weg, alle Tickets');
      await page.getByRole('button', { name: 'Filter „Organisation“ entfernen' }).click();
      await page.waitForURL((url) => !url.searchParams.has('organisation'));
      await page.getByText('52 Einträge').waitFor({ timeout: 20_000 });
      assert.equal(await chip.count(), 0);

      if (folder) {
        step('Anmeldung (Kartentitel)');
        await api('POST', '/api/auth/logout');
        await page.goto('/login', { waitUntil: 'networkidle' });
        await photos(page, folder, 'anmeldung');
      }
    }
  }
];
