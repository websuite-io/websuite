/**
 * Browser-Test „Learn“ (Learn 0.1 Schritt 3) - `npm run test:browser -- --nur learn`.
 *
 * Als Autor (das Testkonto ist Administrator, hat also `learn.author`): Akademie, Kurs, Modul und Lektion anlegen,
 * im Blockeditor schreiben, automatisch speichern, neu laden; ohne Alt-Text nicht veröffentlichen; Lektionen mit
 * Alt + Pfeil ordnen; Konflikt zwischen zwei Fenstern mit „Meine Fassung behalten“.
 */
import assert from 'node:assert/strict';

/** @typedef {{ page: import('playwright-core').Page, context: import('playwright-core').BrowserContext, api: (method: string, path: string, body?: unknown) => Promise<any>, step: (text: string) => void }} Ctx */

/** @param {import('playwright-core').Page} page @param {string} name */
async function nameDialog(page, name) {
  await page.getByTestId('learn-name').fill(name);
  await page.getByTestId('learn-name').press('Enter');
}

/** @param {import('playwright-core').Page} page */
async function gespeichert(page) {
  await page.locator('[data-save-state="saved"]').waitFor({ timeout: 10_000 });
}

/** @param {import('playwright-core').Page} page */
const felder = (page) => page.locator('[data-block-editor] textarea[data-text]');

export const tests = [
  {
    name: 'Learn: Gliederung anlegen, Lektion schreiben, speichern, neu laden, veröffentlichen, ordnen, Konflikt',
    viewport: { width: 1280, height: 1100 },
    /** @param {Ctx} ctx */
    async run({ page, context, api, step }) {
      step('Akademie und Kurs anlegen');
      await page.goto('/learn', { waitUntil: 'networkidle' });
      await page.getByTestId('learn-new-academy').click();
      await nameDialog(page, 'WebSuite-Akademie');
      await page.getByTestId('learn-new-course').click();
      await nameDialog(page, 'Grundlagen');
      await page.waitForURL(/\/learn\/kurs\//);

      step('Modul und zwei Lektionen');
      await page.getByTestId('learn-new-module').click();
      await nameDialog(page, 'Einführung');
      await page.getByRole('button', { name: 'Neue Lektion' }).click();
      await nameDialog(page, 'Willkommen');
      await page.waitForURL(/\/bearbeiten$/);
      const lessonUrl = page.url();

      step('Schreiben, automatisch speichern, neu laden');
      // Eine neue Lektion beginnt mit einem leeren Absatz.
      await felder(page).first().click();
      await page.keyboard.type('Hallo **Team**');
      await gespeichert(page);
      await page.reload({ waitUntil: 'networkidle' });
      await page.locator('[data-block-editor] [data-preview] strong', { hasText: 'Team' }).waitFor();

      step('Bild ohne Alt-Text: veröffentlichen geht nicht');
      await felder(page).first().focus();
      await page.locator('[data-palette-block="image#editor.block.image"]').click();
      const png = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==', 'base64');
      await page.locator('[data-media="image"] input[type=file]').setInputFiles({ name: 'plan.png', mimeType: 'image/png', buffer: png });
      await page.locator('[data-media="image"] img').waitFor();
      await gespeichert(page);
      await page.getByTestId('learn-publish').click();
      await page.getByText('Vor dem Veröffentlichen braucht jedes Bild einen Alt-Text.').waitFor();
      await page.locator('[data-media="image"] input:not([type=file])').fill('Schaltplan');
      await gespeichert(page);
      await page.getByTestId('learn-publish').click();
      await page.getByRole('button', { name: 'Zurück in den Entwurf' }).waitFor();

      step('Zweite Lektion, mit Alt + Pfeil nach oben');
      await page.getByRole('link', { name: 'Zurück zum Kurs' }).click();
      await page.waitForURL(/\/learn\/kurs\//);
      const kursUrl = page.url();
      await page.getByRole('button', { name: 'Neue Lektion' }).click();
      await nameDialog(page, 'Zweite');
      await page.waitForURL(/\/bearbeiten$/);
      await page.goto(kursUrl, { waitUntil: 'networkidle' });
      const titel = () => page.locator('[data-learn-lesson] a').allTextContents();
      assert.deepEqual(await titel(), ['Willkommen', 'Zweite']);
      await page.locator('[data-learn-lesson]').nth(1).getByRole('button', { name: /Zum Verschieben/ }).focus();
      await page.keyboard.press('Alt+ArrowUp');
      await page.waitForFunction(() => document.querySelector('[data-learn-lesson] a')?.textContent === 'Zweite');
      await page.reload({ waitUntil: 'networkidle' });
      assert.deepEqual(await titel(), ['Zweite', 'Willkommen']);

      step('Konflikt: zwei Fenster schreiben an derselben Lektion');
      await page.goto(lessonUrl, { waitUntil: 'networkidle' });
      const andere = await context.newPage();
      await andere.goto(lessonUrl, { waitUntil: 'networkidle' });
      await felder(andere).first().waitFor();
      await felder(andere).first().focus();
      await andere.keyboard.press('End');
      await andere.keyboard.type(' aus dem zweiten Fenster');
      await gespeichert(andere);
      await felder(page).first().focus();
      await page.keyboard.type('Erstes Fenster: ');
      await page.getByRole('heading', { name: 'Jemand anderes hat gespeichert' }).waitFor({ timeout: 10_000 });
      await page.getByTestId('learn-keep-mine').click();
      await gespeichert(page);
      await andere.reload({ waitUntil: 'networkidle' });
      await andere.locator('[data-block-editor]', { hasText: 'Erstes Fenster' }).waitFor();
      await andere.close();

      step('Zwei Akademien gleichen Namens: die Seitenleiste zeigt beide (Gruppen nach Kennung, nicht nach Namen)');
      const zweite = await api('POST', '/api/learn/academies', { title: 'WebSuite-Akademie' });
      await api('POST', '/api/learn/courses', { academy: zweite.id, title: 'Aufbau' });
      await page.goto('/learn', { waitUntil: 'networkidle' });
      await page.getByRole('link', { name: 'Aufbau' }).first().waitFor();
      assert.equal(await page.getByText('WebSuite-Akademie').count() >= 2, true);
    }
  },
  {
    name: 'Learn: Lektion lernen - Inhalt, Karten des Moduls, erledigt markieren, weiter zur nächsten',
    viewport: { width: 1280, height: 1000 },
    /** @param {Ctx} ctx */
    async run({ page, api, step }) {
      const a = await api('POST', '/api/learn/academies', { title: 'Vertrieb' });
      const k = await api('POST', '/api/learn/courses', { academy: a.id, title: 'Einstieg' });
      const m1 = await api('POST', '/api/learn/modules', { course: k.id, title: 'Teil 1' });
      const m2 = await api('POST', '/api/learn/modules', { course: k.id, title: 'Teil 2' });
      const eins = await api('POST', '/api/learn/lessons', { module: m1.id, title: 'Erste Lektion' });
      const zwei = await api('POST', '/api/learn/lessons', { module: m2.id, title: 'Zweite Lektion' });
      await api('PUT', `/api/learn/lessons/${eins.id}/content`, { revision: 1, content: { schemaVersion: 1, content: [
        { id: 'a', type: 'paragraph', text: [{ text: 'Willkommen ' }, { text: 'im Vertrieb', marks: ['bold'] }] }] } });
      for (const lesson of [eins, zwei]) await api('PATCH', `/api/learn/lessons/${lesson.id}`, { status: 'published' });

      step('Lektion lesen: Inhalt links, Karten des Moduls rechts');
      await page.goto(`/learn/lektion/${eins.id}`, { waitUntil: 'networkidle' });
      await page.locator('[data-learn-lesson-page] [data-block-view] strong', { hasText: 'im Vertrieb' }).waitFor();
      assert.equal(await page.locator('aside a[aria-current="page"]').textContent().then((t) => t?.includes('Erste Lektion')), true);

      step('Erledigt markieren, weiter zur nächsten Lektion (nächstes Modul)');
      await page.getByTestId('learn-done').click();
      await page.getByRole('button', { name: 'Doch nicht erledigt' }).waitFor();
      await page.getByTestId('learn-next').click();
      await page.waitForURL(new RegExp(`/learn/lektion/${zwei.id}$`));
      await page.getByRole('heading', { name: 'Zweite Lektion' }).waitFor();

      step('Der Kurs zeigt den Haken');
      await page.goto(`/learn/kurs/${k.id}`, { waitUntil: 'networkidle' });
      const lektion = await api('GET', `/api/learn/lessons/${eins.id}`);
      assert.equal(lektion.done, true);
    }
  }
];
