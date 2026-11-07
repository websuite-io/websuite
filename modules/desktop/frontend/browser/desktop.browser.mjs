/**
 * Browser-Tests des Desktops (Desktop 1.0) - `npm run test:browser -- --nur desktop`
 * (`core/tools/browser-test.mjs`, eigener Server mit Wegwerf-Datenbank).
 *
 * Was Vitest ohne Browser nicht sieht: ein Fenster öffnen, andocken per Kürzel, neu laden (die
 * Fenster kommen vom Server wieder), Escape gibt den Fokus zurück, die Fensterliste ab 5 Fenstern.
 */
import assert from 'node:assert/strict';

/** @typedef {{ page: import('playwright-core').Page, api: (method: string, path: string, body?: unknown) => Promise<any>, step: (text: string) => void }} Ctx */

const WINDOWS = '/api/desktop/windows';

/** Ein Fenster für eine Seite der App, wie es der Desktop speichert. */
function pageWindow(/** @type {string} */ href, /** @type {number} */ z, state = 'normal') {
  return { id: `page:${href}`, kind: 'desktop.page', title: `Seite ${z}`, params: { href }, state, z,
    x: 60 + 30 * z, y: 40 + 20 * z, width: 700, height: 480, restore: null };
}

/** @param {import('playwright-core').Page} page @param {string} id */
const win = (page, id) => page.locator(`[data-window-id="${id}"]`);

/** Was der Server gespeichert hat - der Desktop schreibt nach 0,8 s Ruhe. */
async function saved(/** @type {Ctx['api']} */ api, /** @type {(state: any) => boolean} */ ok, ms = 5000) {
  const end = Date.now() + ms;
  let state;
  while (Date.now() < end) {
    state = await api('GET', WINDOWS);
    if (ok(state)) return state;
    await new Promise((r) => setTimeout(r, 200));
  }
  throw new Error(`Nicht gespeichert: ${JSON.stringify(state)}`);
}

/**
 * Lage des Fensters und Breite seiner Ebene (ohne Bildlaufleiste) - die Ebene ist die Fläche,
 * auf die angedockt wird.
 */
async function geometry(/** @type {import('playwright-core').Page} */ page, /** @type {string} */ id) {
  return page.evaluate((id) => {
    const el = /** @type {HTMLElement | null} */ (document.querySelector(`[data-window-id="${CSS.escape(id)}"]`));
    const layer = el?.offsetParent?.getBoundingClientRect();
    const box = el?.getBoundingClientRect();
    return box && layer ? { x: box.x - layer.x, width: box.width, area: layer.width } : null;
  }, id);
}

/** Wartet, bis das Fenster in der linken (0) oder rechten (1) Hälfte liegt. */
async function inHalf(/** @type {import('playwright-core').Page} */ page, /** @type {string} */ id, /** @type {0 | 1} */ zone) {
  const end = Date.now() + 5000;
  let g = null;
  while (Date.now() < end) {
    g = await geometry(page, id);
    if (g && Math.abs(g.width - g.area / 2) <= 2 && Math.abs(g.x - (zone ? g.area / 2 : 0)) <= 2) return;
    await page.waitForTimeout(100);
  }
  throw new Error(`nicht in der ${zone ? 'rechten' : 'linken'} Hälfte: ${JSON.stringify(g)}`);
}

/** Steht der Fokus in diesem Fenster? */
async function focusIn(/** @type {import('playwright-core').Page} */ page, /** @type {string} */ id) {
  return page.evaluate((id) => !!document.activeElement?.closest(`[data-window-id="${CSS.escape(id)}"]`), id);
}

/** @param {Ctx} ctx */
async function reset({ api }) {
  await api('PUT', WINDOWS, { windows: [], snapped: {}, shortcuts: true });
}

export const tests = [
  {
    name: 'Fenster öffnen: Seite am Reiter der App als Fenster',
    /** @param {Ctx} ctx */
    async run(ctx) {
      const { page, api, step } = ctx;
      await reset(ctx);
      step('Seite der Kennzahlen laden');
      await page.goto('/kpi', { waitUntil: 'networkidle' });
      const button = page.locator('button[aria-label$="als Fenster öffnen"]').first();
      await button.focus();
      await page.keyboard.press('Enter');
      step('Fenster erscheint und nimmt den Fokus');
      const id = 'page:/kpi';
      await win(page, id).waitFor({ state: 'visible', timeout: 10_000 });
      assert.equal(await win(page, id).getAttribute('role'), 'dialog');
      await page.waitForFunction((id) => !!document.activeElement?.closest(`[data-window-id="${id}"]`), id, { timeout: 5000 });
      await saved(api, (s) => (s.windows ?? []).some((/** @type {any} */ w) => w.id === id));
    }
  },
  {
    name: 'Andocken per Kürzel, neu laden: das Fenster kommt angedockt wieder',
    /** @param {Ctx} ctx */
    async run(ctx) {
      const { page, api, step } = ctx;
      const id = 'page:/dashboard?andocken';
      await api('PUT', WINDOWS, { windows: [pageWindow('/dashboard?andocken', 1)], snapped: {}, shortcuts: true });
      await page.goto('/dashboard', { waitUntil: 'networkidle' });
      await win(page, id).waitFor({ state: 'visible' });
      step('Fokus ins Fenster, Alt+Umschalt+←');
      await win(page, id).focus();
      await page.keyboard.press('Alt+Shift+ArrowLeft');
      await inHalf(page, id, 0);
      step('Server hat die Zone');
      await saved(api, (s) => s.snapped?.[id]?.zone?.layout === 'halves' && s.snapped[id].zone.zone === 0);
      step('Neu laden');
      await page.reload({ waitUntil: 'networkidle' });
      await win(page, id).waitFor({ state: 'visible' });
      await inHalf(page, id, 0);
      step('Alt+Umschalt+→ dockt rechts an');
      await win(page, id).focus();
      await page.keyboard.press('Alt+Shift+ArrowRight');
      await inHalf(page, id, 1);
      await saved(api, (s) => s.snapped?.[id]?.zone?.zone === 1);
    }
  },
  {
    name: 'Escape schließt das Fenster und gibt den Fokus zurück',
    /** @param {Ctx} ctx */
    async run(ctx) {
      const { page, api, step } = ctx;
      const id = 'page:/dashboard?escape';
      await api('PUT', WINDOWS, { windows: [pageWindow('/dashboard?escape', 1, 'minimized')], snapped: {}, shortcuts: true });
      await page.goto('/dashboard', { waitUntil: 'networkidle' });
      await page.locator('nav[aria-label="Offene Fenster"]').waitFor({ state: 'visible' });
      step('Fokus auf den Reiter „Dashboard“, Alt+Umschalt+N holt das Fenster nach vorn');
      const origin = page.locator('header a[href="/dashboard"]').first();
      await origin.focus();
      await page.keyboard.press('Alt+Shift+KeyN');
      await win(page, id).waitFor({ state: 'visible' });
      await page.waitForFunction((id) => !!document.activeElement?.closest(`[data-window-id="${id}"]`), id, { timeout: 5000 });
      step('Escape');
      await page.keyboard.press('Escape');
      await win(page, id).waitFor({ state: 'detached', timeout: 5000 });
      await page.waitForFunction(() => document.activeElement?.matches('header a[href="/dashboard"]'), null, { timeout: 5000 });
      assert.equal(await focusIn(page, id), false);
      await saved(api, (s) => Array.isArray(s.windows) && s.windows.length === 0);
    }
  },
  {
    name: 'Fensterliste am Rechner erst ab 5 Fenstern',
    /** @param {Ctx} ctx */
    async run(ctx) {
      const { page, api, step } = ctx;
      const list = page.locator('button[aria-label^="Fenster: "]');
      const four = [1, 2, 3, 4].map((n) => pageWindow(`/dashboard?liste=${n}`, n, 'minimized'));
      await api('PUT', WINDOWS, { windows: four, snapped: {}, shortcuts: true });
      step('4 Fenster: keine Liste');
      await page.goto('/dashboard', { waitUntil: 'networkidle' });
      await page.locator('nav[aria-label="Offene Fenster"]').waitFor({ state: 'visible' });
      assert.equal(await list.isVisible(), false, 'Fensterliste schon bei 4 Fenstern');
      step('5 Fenster: Liste mit Zähler');
      await api('PUT', WINDOWS, { windows: [...four, pageWindow('/dashboard?liste=5', 5, 'minimized')], snapped: {}, shortcuts: true });
      await page.reload({ waitUntil: 'networkidle' });
      await list.waitFor({ state: 'visible' });
      assert.equal(await list.getAttribute('aria-label'), 'Fenster: 5');
      step('Liste öffnen, „Alle schließen“');
      await list.click();
      await page.getByRole('button', { name: 'Alle schließen' }).click();
      await list.waitFor({ state: 'hidden' });
      await saved(api, (s) => Array.isArray(s.windows) && s.windows.length === 0);
    }
  },
  {
    name: 'Seite verbietet das Einbetten: gleich „Im Tab öffnen“',
    /** @param {Ctx} ctx */
    async run(ctx) {
      const { page, api, step } = ctx;
      // Das Urteil des Servers (`/api/desktop/frame`) prüft pytest; hier nur, was das Fenster daraus macht.
      await page.route('**/api/desktop/frame', (route) => route.fulfill({ json: { frameable: false } }));
      await page.route('https://gesperrt.example/**', (route) => route.fulfill({ body: 'x', headers: { 'X-Frame-Options': 'DENY' } }));
      const id = 'link:https://gesperrt.example/';
      await api('PUT', WINDOWS, { windows: [{ id, kind: 'desktop.link', title: 'Gesperrt', params: { url: 'https://gesperrt.example/' },
        state: 'normal', z: 1, x: 80, y: 60, width: 700, height: 460, restore: null }], snapped: {}, shortcuts: true });
      await page.goto('/dashboard', { waitUntil: 'networkidle' });
      step('Hinweis statt Rahmen');
      const notice = win(page, id).getByRole('status').filter({ hasText: 'verbietet das Einbetten' });
      await notice.waitFor({ state: 'visible', timeout: 5000 });
      assert.equal(await win(page, id).locator('iframe').count(), 0);
      await notice.getByRole('button', { name: 'Im Tab öffnen' }).waitFor({ state: 'visible' });
      step('„Trotzdem laden“ zeigt den Rahmen');
      await notice.getByRole('button', { name: 'Trotzdem laden' }).click();
      await win(page, id).locator('iframe').waitFor({ state: 'attached' });
    }
  }
];
