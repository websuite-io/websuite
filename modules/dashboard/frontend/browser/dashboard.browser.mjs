/**
 * Browser-Tests des Dashboards (Dashboard 1.0) - `npm run test:browser -- --nur dashboard`
 * (`core/tools/browser-test.mjs`, eigener Server mit Wegwerf-Datenbank).
 *
 * **Leistung mit 30 Widgets:** eine Seite mit 30 Widgets (Kennzahl, Verlauf, Aktivität, Uhr, Apps,
 * Links, Aufgaben …) ist in unter zwei Sekunden bedienbar - alle Widgets im sichtbaren Bereich zeigen
 * ihren Inhalt -, und die weiter unten laden erst, wenn sie in die Nähe kommen (`WidgetShell`).
 */
import assert from 'node:assert/strict';

/** @typedef {{ page: import('playwright-core').Page, api: (method: string, path: string, body?: unknown) => Promise<any>, step: (text: string) => void }} Ctx */

/** Die Frist aus der Roadmap (Dashboard 1.0, Qualität → Leistung). */
const LIMIT_MS = 2000;

/** 30 Widgets auf einer Seite - `kind`: eine Art, die es gibt (sonst zählt die Kennzahl ins Leere). */
export function board30(/** @type {string} */ kind) {
  /** @type {{ id: string, type: string, w: number, h: number, config?: Record<string, unknown> }[]} */
  const widgets = [];
  const add = (/** @type {string} */ type, /** @type {number} */ w, /** @type {number} */ h, /** @type {Record<string, unknown> | undefined} */ config = undefined) =>
    widgets.push({ id: `w-l${widgets.length}`, type, w, h, ...(config ? { config } : {}) });
  for (let i = 0; i < 8; i++) add('dashboard.zahlen.kpi', 3, 2, { kind, days: i % 2 ? '30' : '7' });
  for (let i = 0; i < 6; i++) add('dashboard.zahlen.chart', 6, 3, { kind, days: '30', form: ['area', 'line', 'bar'][i % 3] });
  add('dashboard.zahlen.activity', 6, 3);
  add('dashboard.clock', 3, 2);
  add('dashboard.apps', 6, 3);
  add('dashboard.actions', 6, 3);
  for (let i = 0; i < 6; i++) add('dashboard.link', 3, 1, { url: `/kpi?probe=${i}`, description: `Link ${i}`, icon: 'Link' });
  for (let i = 0; i < 6; i++) add('dashboard.tasks', 6, 2, { tasks: [{ id: `t${i}`, text: `Aufgabe ${i}`, done: false }] });
  return { version: 1, active: 'b-leistung', boards: [{ id: 'b-leistung', name: 'Leistung', widgets }] };
}

/** Laden alle Widgets im sichtbaren Bereich nicht mehr (kein `aria-busy`)? Und wie viele gibt es dort? */
async function visibleState(/** @type {import('playwright-core').Page} */ page) {
  return page.evaluate(() => {
    const items = [...document.querySelectorAll('[data-widget]')];
    const inView = items.filter((el) => {
      const box = el.getBoundingClientRect();
      return box.bottom > 0 && box.top < window.innerHeight;
    });
    return { all: items.length, inView: inView.length, busy: inView.filter((el) => el.querySelector('[aria-busy="true"]')).length };
  });
}

/** Wartet, bis alle sichtbaren Widgets ihren Inhalt zeigen - gibt die Zeit seit `since` zurück. */
async function settled(/** @type {import('playwright-core').Page} */ page, /** @type {number} */ since, ms = 10_000) {
  const end = Date.now() + ms;
  let state = null;
  while (Date.now() < end) {
    state = await visibleState(page);
    if (state.all >= 30 && state.inView > 0 && state.busy === 0) return Date.now() - since;
    await page.waitForTimeout(25);
  }
  throw new Error(`Nicht fertig geladen: ${JSON.stringify(state)}`);
}

export const tests = [
  {
    name: 'Leistung: 30 Widgets in unter zwei Sekunden, die unten laden erst beim Scrollen',
    /** @param {Ctx} ctx */
    async run({ page, api, step }) {
      const kinds = (await api('GET', '/api/dashboard/zahlen/kinds')).kinds;
      assert.ok(kinds.length > 0, 'keine Ereignisse zum Zählen angemeldet');
      await api('POST', '/api/settings', { modules: { dashboard: board30(kinds[0].name) } });

      step('Zweimal laden und ganz nach unten - Vite übersetzt die Widgets, das zählt nicht');
      // Zweimal: findet Vite dabei neue Pakete (Diagramme), lädt es die Seite einmal von selbst neu -
      // fiele das in die Messung, zählten die Abrufe doppelt.
      for (let i = 0; i < 2; i++) {
        await page.goto('/dashboard', { waitUntil: 'networkidle', timeout: 120_000 });
        await page.evaluate(() => window.scrollTo(0, document.body.scrollHeight));
        await page.waitForLoadState('networkidle');
        await page.waitForTimeout(500);
      }

      /**
       * Eine Messung. Lädt sich die Seite dabei von selbst neu (Vite nach einer Änderung an Dateien oder
       * neuen Paketen), zählten die Abrufe doppelt - dann gilt sie nicht (`reloaded`).
       */
      const measure = async () => {
        /** @type {string[]} */
        const series = [];
        let navigations = 0;
        const onRequest = (/** @type {import('playwright-core').Request} */ r) => {
          if (r.url().includes('/api/dashboard/zahlen/series')) series.push(r.url());
        };
        // `domcontentloaded`, nicht `framenavigated` - das kommt auch, wenn die App nur die Adresse ändert.
        const onNavigated = () => navigations++;
        page.on('request', onRequest);
        page.on('domcontentloaded', onNavigated);
        try {
          const started = Date.now();
          await page.goto('/dashboard', { waitUntil: 'domcontentloaded' });
          const ms = await settled(page, started);
          const early = series.length;
          for (let i = 0; i < 20; i++) {
            const more = await page.evaluate(() => {
              window.scrollBy(0, window.innerHeight * 0.8);
              return window.scrollY + window.innerHeight < document.documentElement.scrollHeight - 2;
            });
            await settled(page, Date.now());
            if (!more) break;
          }
          await page.waitForLoadState('networkidle');
          return { ms, early, total: series.length, reloaded: navigations > 1 };
        } finally {
          page.off('request', onRequest);
          page.off('domcontentloaded', onNavigated);
        }
      };

      step('Neu laden und messen');
      let result = await measure();
      for (let i = 0; i < 3 && result.reloaded; i++) {
        step('Die Seite lud sich während der Messung neu - noch einmal');
        result = await measure();
      }
      assert.equal(result.reloaded, false, 'die Seite lud sich bei jeder Messung von selbst neu');
      const { ms, early, total } = result;
      step(`sichtbar fertig nach ${ms} ms`);
      console.log(`      30 Widgets: sichtbar fertig nach ${ms} ms, ${early} von 14 Zahlen-Widgets abgerufen`);
      assert.ok(ms < LIMIT_MS, `30 Widgets brauchten ${ms} ms (Grenze ${LIMIT_MS} ms)`);

      step('Unten erst beim Scrollen geholt: zuerst weniger Abrufe als Kennzahlen und Verläufe, danach alle');
      assert.ok(early < 14, `alle 14 Zahlen-Widgets riefen schon ab (${early}) - Widgets laden nicht erst sichtbar`);
      assert.equal(total, 14, `nach dem Scrollen ${total} von 14 Abrufen`);
      const failed = await page.getByText(/Dieses Widget hat einen Fehler|Nicht geladen:/).count();
      assert.equal(failed, 0, 'ein Widget ist kaputt');
    }
  }
];
