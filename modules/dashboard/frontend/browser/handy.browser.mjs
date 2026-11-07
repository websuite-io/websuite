/**
 * Browser-Test des Dashboards am Handy (Dashboard 1.0, Qualität → Handy) -
 * `npm run test:browser -- --nur dashboard`.
 *
 * Ein Touchgerät mit 390 px (eigener Browser-Kontext mit `hasTouch` und `isMobile`): das Raster hat
 * zwei Spalten, nichts scrollt quer; im Bearbeiten verschiebt der Finger ein Widget am Griff, zieht an
 * der Ecke die Breite (am Handy halb oder ganz), und hält er den Finger am unteren Rand, rollt die Seite
 * mit. Danach ist alles gespeichert. axe bei 390 und 1280 px, hell und dunkel.
 *
 * Bildschirmfotos (390 und 1280 px, hell und dunkel): `DASHBOARD_FOTOS=<ordner>`.
 */
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { join } from 'node:path';
import { login } from '../../../../core/tools/browser-test.mjs';

/** @typedef {import('playwright-core').Page} Page */
/** @typedef {{ page: Page, context: import('playwright-core').BrowserContext, base: string, api: (method: string, path: string, body?: unknown) => Promise<any>, step: (text: string) => void }} Ctx */

/** Schwere Funde von axe (critical, serious) - wie `npm run a11y`. @param {Page} page */
async function axe(page) {
  if (!(await page.evaluate(() => 'axe' in window))) {
    await page.addScriptTag({ content: readFileSync(createRequire(import.meta.url).resolve('axe-core/axe.min.js'), 'utf8') });
  }
  return page.evaluate(async () =>
    // @ts-expect-error - axe kommt aus dem Skript oben
    (await window.axe.run(document, { resultTypes: ['violations'] })).violations
      .filter((/** @type {{ impact: string }} */ v) => v.impact === 'critical' || v.impact === 'serious')
      .map((/** @type {{ id: string, nodes: { target: string[] }[] }} */ v) => `${v.id}: ${v.nodes.map((n) => n.target.join(' ')).join(', ')}`)
  );
}

/** Eine Seite, lang genug zum Rollen: zwei kleine Widgets oben, ein Link ganz unten. */
function board() {
  const widgets = [
    { id: 'w-a', type: 'dashboard.clock', w: 3, h: 2 },
    { id: 'w-b', type: 'dashboard.tasks', w: 3, h: 2, config: { title: 'Heute erledigen', tasks: [{ id: 't', text: 'Rechnung schicken', done: false }] } },
    { id: 'w-c', type: 'dashboard.actions', w: 6, h: 3 }
  ];
  for (let i = 0; i < 6; i++) widgets.push({ id: `w-t${i}`, type: 'dashboard.tasks', w: 6, h: 2, config: { title: `Liste ${i}`, tasks: [] } });
  widgets.push({ id: 'w-z', type: 'dashboard.link', w: 3, h: 1, config: { url: '/kpi', description: 'KPI', icon: 'Link' } });
  return { version: 1, active: 'b-handy', boards: [{ id: 'b-handy', name: 'Handy', widgets }, { id: 'b-zwei', name: 'Betrieb', widgets: [] }] };
}

/** Die Reihenfolge der Widgets, wie sie gezeichnet sind. @param {Page} page */
const order = (page) => page.evaluate(() => [...document.querySelectorAll('[data-widget]')].map((el) => /** @type {HTMLElement} */ (el).dataset.widget));

/** Mitte eines Elements im sichtbaren Bereich. @param {Page} page @param {string} selector */
async function center(page, selector) {
  const box = await page.locator(selector).first().boundingBox();
  assert.ok(box, `${selector} nicht zu sehen`);
  return { x: box.x + box.width / 2, y: box.y + box.height / 2 };
}

/**
 * Mit dem Finger ziehen (Touch-Ereignisse über CDP - Chromium macht daraus Pointer-Ereignisse wie am
 * Handy). `hold`: so lange am Ziel liegen bleiben, bevor der Finger losgeht.
 * @param {import('playwright-core').CDPSession} cdp
 * @param {{ x: number, y: number }} from @param {{ x: number, y: number }} to
 */
async function swipe(cdp, from, to, hold = 0) {
  const point = (/** @type {{ x: number, y: number }} */ p) => [{ x: Math.round(p.x), y: Math.round(p.y), id: 1 }];
  await cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: point(from) });
  const steps = 12;
  for (let i = 1; i <= steps; i++) {
    await cdp.send('Input.dispatchTouchEvent', {
      type: 'touchMove',
      touchPoints: point({ x: from.x + ((to.x - from.x) * i) / steps, y: from.y + ((to.y - from.y) * i) / steps })
    });
    await new Promise((r) => setTimeout(r, 16));
  }
  if (hold) await new Promise((r) => setTimeout(r, hold));
  await cdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
}

/** @param {Page} page @param {string} name */
async function photos(page, name) {
  const folder = process.env.DASHBOARD_FOTOS;
  if (!folder) return;
  for (const scheme of /** @type {const} */ (['light', 'dark'])) {
    for (const width of [390, 1280]) {
      await page.emulateMedia({ colorScheme: scheme });
      await page.setViewportSize({ width, height: 844 });
      await page.evaluate(() => window.scrollTo(0, 0));
      await page.waitForTimeout(400);
      await page.screenshot({ path: join(folder, `dashboard-${name}-${width}-${scheme}.png`) });
    }
  }
  await page.emulateMedia({ colorScheme: 'light' });
  await page.setViewportSize({ width: 390, height: 844 });
}

export const tests = [
  {
    name: 'Handy: zwei Spalten, Bearbeiten mit dem Finger (Ziehen, Breite, Rollen am Rand), axe',
    /** @param {Ctx} ctx */
    async run({ context, base, api, step }) {
      await api('POST', '/api/settings', { modules: { dashboard: board() } });

      const phone = await /** @type {import('playwright-core').Browser} */ (context.browser()).newContext({
        baseURL: base,
        viewport: { width: 390, height: 844 },
        hasTouch: true,
        isMobile: true,
        locale: 'de-DE'
      });
      try {
        await login(phone, base);
        const page = await phone.newPage();
        await page.goto('/dashboard', { waitUntil: 'networkidle' });
        await page.locator('[data-widget="w-z"]').waitFor({ state: 'attached' });

        step('Zwei Spalten: kleine Widgets zu zweit, große über die ganze Breite, nichts quer');
        const layout = await page.evaluate(() => {
          const grid = /** @type {HTMLElement} */ (document.querySelector('.dashboard-grid'));
          const box = (/** @type {string} */ id) => /** @type {HTMLElement} */ (document.querySelector(`[data-widget="${id}"]`)).getBoundingClientRect();
          return {
            columns: getComputedStyle(grid).gridTemplateColumns.split(' ').length,
            grid: grid.clientWidth,
            a: box('w-a').toJSON(),
            b: box('w-b').toJSON(),
            c: box('w-c').toJSON(),
            overflow: document.documentElement.scrollWidth > window.innerWidth
          };
        });
        assert.equal(layout.columns, 2);
        assert.equal(Math.round(layout.a.top), Math.round(layout.b.top), 'die zwei kleinen stehen nebeneinander');
        assert.ok(layout.b.left > layout.a.right, 'die zwei kleinen stehen nebeneinander');
        assert.ok(Math.abs(layout.c.width - layout.grid) < 2, 'ein mittleres Widget nimmt die ganze Breite');
        assert.equal(layout.overflow, false, 'die Seite scrollt quer');
        await photos(page, 'handy');

        step('Bearbeiten antippen: ein primärer Knopf („Fertig“), keine doppelten „+“');
        await page.getByRole('button', { name: 'Bearbeiten' }).tap();
        await page.getByRole('button', { name: 'Fertig' }).waitFor();
        const plus = await page.locator('button:visible', { has: page.locator('svg.lucide-plus') }).count();
        assert.equal(plus, 1, `${plus} Knöpfe mit „+“ am Handy`);
        await photos(page, 'handy-bearbeiten');

        step('axe beim Bearbeiten, 390 und 1280 px, hell und dunkel');
        for (const scheme of /** @type {const} */ (['light', 'dark'])) {
          for (const width of [390, 1280]) {
            await page.emulateMedia({ colorScheme: scheme });
            await page.setViewportSize({ width, height: 844 });
            await page.waitForTimeout(300);
            assert.deepEqual(await axe(page), [], `axe ${width} ${scheme}`);
          }
        }
        await page.emulateMedia({ colorScheme: 'light' });
        await page.setViewportSize({ width: 390, height: 844 });
        await page.evaluate(() => window.scrollTo(0, 0));
        await page.waitForTimeout(300);

        const cdp = await phone.newCDPSession(page);

        step('Mit dem Finger am Griff: „Uhr“ auf den Platz von „Heute erledigen“');
        await swipe(cdp, await center(page, '[data-widget="w-a"] [data-drag-handle]'), await center(page, '[data-widget="w-b"]'));
        assert.deepEqual((await order(page)).slice(0, 3), ['w-b', 'w-a', 'w-c']);
        assert.equal(await page.locator('p[aria-live]').textContent(), 'Heute: Platz 2 von 10', 'Ansage nach dem Ziehen');

        step('Mit dem Finger an der Ecke: „Heute erledigen“ von halb auf ganz');
        const corner = await center(page, '[data-widget="w-b"] [data-resize-handle]');
        const half = (await page.locator('[data-widget="w-b"]').boundingBox())?.width ?? 0;
        await swipe(cdp, corner, { x: corner.x + half, y: corner.y });
        const full = (await page.locator('[data-widget="w-b"]').boundingBox())?.width ?? 0;
        assert.ok(full > half * 1.8, `Breite ${half} → ${full}`);

        step('Finger am unteren Rand halten: die Seite rollt mit, „Uhr“ wandert nach unten');
        await page.evaluate(() => window.scrollTo(0, 0));
        await page.waitForTimeout(200);
        const before = (await order(page)).indexOf('w-a');
        await swipe(cdp, await center(page, '[data-widget="w-a"] [data-drag-handle]'), { x: 195, y: 840 }, 1500);
        const scrolled = await page.evaluate(() => window.scrollY);
        const after = (await order(page)).indexOf('w-a');
        assert.ok(scrolled > 300, `die Seite rollte nur ${scrolled} px`);
        assert.ok(after > before + 2, `„Uhr“ von Platz ${before + 1} nur auf ${after + 1}`);

        step('Fertig: gespeichert wie gezeichnet');
        const drawn = await order(page);
        await page.getByRole('button', { name: 'Fertig' }).tap();
        await page.getByRole('button', { name: 'Bearbeiten' }).waitFor();
        const saved = (await api('GET', '/api/settings')).modules.dashboard.boards[0].widgets;
        assert.deepEqual(saved.map((/** @type {{ id: string }} */ w) => w.id), drawn);
        const b = saved.find((/** @type {{ id: string }} */ w) => w.id === 'w-b');
        assert.equal(b.w, 6, 'am Handy ganz breit heißt am Rechner ein mittleres Widget');
      } finally {
        await phone.close();
      }
    }
  }
];
