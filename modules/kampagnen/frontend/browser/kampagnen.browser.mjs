/**
 * Browser-Tests der Kampagnen - `npm run test:browser -- --nur kampagnen` (`core/tools/browser-test.mjs`).
 *
 * Kampagnen 1.0: die Einstellungsseite schaltet die Erweiterung Umami im Modul (`<ModuleExtensions>`), und
 * der Treffer der Suche über alle Module (`/kampagnen/formulare?formular=<id>`) öffnet das Formular.
 * Mit `KAMPAGNEN_FOTOS=<ordner>`: Bildschirmfotos hell/dunkel bei 390 und 1280 px.
 */
import assert from 'node:assert/strict';
import { join } from 'node:path';

/** @typedef {{ page: import('playwright-core').Page, api: (method: string, path: string, body?: unknown) => Promise<any>, step: (text: string) => void }} Ctx */

/** @param {import('playwright-core').Page} page @param {string} name */
async function photos(page, name) {
  const folder = process.env.KAMPAGNEN_FOTOS;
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
}

/** Ist die Erweiterung Umami laut Server an? */
async function umamiOn(/** @type {Ctx['api']} */ api) {
  const overview = await api('GET', '/api/modules');
  const mod = overview.modules.find((/** @type {any} */ m) => m.name === 'kampagnen');
  return mod.extensions.find((/** @type {any} */ e) => e.name === 'umami')?.enabled;
}

/** Wartet, bis der Server den Schalter übernommen hat. */
async function settled(/** @type {import('playwright-core').Page} */ page, /** @type {Ctx['api']} */ api, /** @type {boolean} */ want) {
  const end = Date.now() + 15_000;
  while ((await umamiOn(api)) !== want && Date.now() < end) await page.waitForTimeout(200);
  assert.equal(await umamiOn(api), want);
}

export const tests = [
  {
    name: 'Einstellungen: Umami im Modul schalten',
    /** @param {Ctx} ctx */
    async run({ page, api, step }) {
      step('Kampagnen → Einstellungen öffnen');
      await page.goto('/kampagnen/einstellungen', { waitUntil: 'networkidle', timeout: 120_000 });
      await page.getByRole('heading', { name: 'Einstellungen', level: 1 }).waitFor({ timeout: 20_000 });
      const before = await umamiOn(api);
      const toggle = page.getByRole('switch', { name: /Besucher aus Umami/ });
      await toggle.waitFor({ timeout: 20_000 });
      await photos(page, 'einstellungen');
      if (await toggle.isDisabled()) {
        step('Umami braucht ein anderes Modul (Webseiten) - nur sichtbar, nicht schaltbar');
        return;
      }
      step(before ? 'Ausschalten' : 'Einschalten');
      await toggle.click();
      await settled(page, api, !before);
      step('Zurück');
      await page.getByRole('switch', { name: /Besucher aus Umami/ }).click();
      await settled(page, api, before);
    }
  },
  {
    name: 'Suche über alle Module: der Treffer öffnet das Formular',
    /** @param {Ctx} ctx */
    async run({ page, api, step }) {
      const form = await api('POST', '/api/kampagnen/forms', { name: 'Herbst-Landingpage' });
      const found = await api('GET', '/api/search?q=Herbst');
      const hit = found.groups.find((/** @type {any} */ g) => g.module === 'kampagnen')?.hits[0];
      assert.equal(hit?.href, `/kampagnen/formulare?formular=${form.id}`);
      step('Treffer öffnen');
      await page.goto(hit.href, { waitUntil: 'networkidle', timeout: 120_000 });
      const dialog = page.getByRole('dialog');
      await dialog.waitFor({ timeout: 20_000 });
      const values = await dialog.locator('input').evaluateAll((inputs) => inputs.map((i) => /** @type {HTMLInputElement} */ (i).value));
      assert.ok(values.includes('Herbst-Landingpage'), `Formular nicht geöffnet: ${values}`);
      assert.equal(new URL(page.url()).search, '');
    }
  }
];
