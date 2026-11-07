/**
 * Browser-Test der KI - `npm run test:browser -- --nur ki`.
 *
 * Grenzen und Verbrauch (KI 1.0): unter KI → Einstellungen die Grenzen ändern und speichern, in der
 * Übersicht des Verbrauchs eine eigene Grenze für das eigene Konto setzen (Toast) und wieder leeren.
 * Mit `KI_FOTOS=<ordner>` legt der Test Bildschirmfotos hell/dunkel bei 390 und 1280 px ab und prüft,
 * dass nichts quer scrollt.
 */
import assert from 'node:assert/strict';
import { join } from 'node:path';

/** @typedef {{ page: import('playwright-core').Page, api: (method: string, path: string, body?: unknown) => Promise<any>, step: (text: string) => void }} Ctx */

/** @param {import('playwright-core').Page} page @param {string} name */
async function photos(page, name) {
  const folder = process.env.KI_FOTOS;
  if (!folder) return;
  // Erst breit, dann schmal: von schmal auf breit bliebe die Leiste der Seite noch als Overlay offen.
  for (const width of [1280, 390]) {
    for (const scheme of /** @type {const} */ (['light', 'dark'])) {
      await page.emulateMedia({ colorScheme: scheme });
      await page.setViewportSize({ width, height: 900 });
      await page.waitForTimeout(400);
      await page.screenshot({ path: join(folder, `ki-${name}-${width}-${scheme}.png`), fullPage: true });
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth);
      assert.equal(overflow, false, `${name} scrollt quer bei ${width} px`);
    }
  }
  await page.emulateMedia({ colorScheme: 'light' });
  await page.setViewportSize({ width: 1280, height: 900 });
}

export const tests = [
  {
    name: 'Einstellungen: Grenzen und Verbrauch je Konto',
    /** @param {Ctx} ctx */
    async run({ page, api, step }) {
      step('KI → Einstellungen öffnen');
      await page.goto('/ki/einstellungen', { waitUntil: 'networkidle', timeout: 120_000 });
      await page.getByRole('heading', { name: 'Einstellungen', level: 1 }).waitFor({ timeout: 20_000 });
      const seconds = page.getByLabel('Laufzeit je Antwort (Sekunden)');
      await seconds.waitFor({ timeout: 20_000 });
      assert.equal(await seconds.inputValue(), '300');
      await page.getByTestId('ki-usage-row').first().waitFor({ timeout: 20_000 });
      await photos(page, 'einstellungen');

      step('Laufzeit auf 120 Sekunden, speichern');
      await seconds.fill('120');
      await page.getByRole('button', { name: 'Speichern', exact: true }).click();
      await page.getByText('Gespeichert').first().waitFor({ timeout: 10_000 });
      assert.equal((await api('GET', '/api/ki/settings')).limits.answer_seconds, 120);

      step('Eigene Grenze für das eigene Konto in der Übersicht');
      const row = page.getByTestId('ki-usage-row').first();
      await row.waitFor({ timeout: 20_000 });
      const own = row.getByLabel(/Anfragen\/Tag/);
      await own.fill('25');
      await own.press('Tab');
      await page.getByText(/^Grenze für .* gespeichert$/).first().waitFor({ timeout: 10_000 });
      const overview = await api('GET', '/api/ki/usage');
      assert.ok(overview.accounts.some((/** @type {any} */ a) => a.daily_requests === 25));

      step('Leeren - wieder die Vorgabe');
      await own.fill('');
      await own.press('Tab');
      await page.waitForTimeout(500);
      const after = await api('GET', '/api/ki/usage');
      assert.ok(after.accounts.every((/** @type {any} */ a) => a.daily_requests === null));
      await api('PUT', '/api/ki/settings', { limits: { answer_seconds: 300 } });
    }
  }
];
