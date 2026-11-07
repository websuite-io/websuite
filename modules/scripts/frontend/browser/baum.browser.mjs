/**
 * Browser-Tests des Gesprächsbaums - `npm run test:browser -- --nur baum` (`core/tools/browser-test.mjs`).
 *
 * Mehrere Antworten zwischen denselben zwei Abschnitten sind eine Linie mit einem Etikett, nicht je
 * Antwort eine Linie. Mit `SKRIPT_FOTOS=<ordner>`: Bildschirmfotos hell/dunkel bei 390 und 1280 px.
 */
import assert from 'node:assert/strict';
import { join } from 'node:path';

/** @typedef {{ page: import('playwright-core').Page, api: (method: string, path: string, body?: unknown) => Promise<any>, step: (text: string) => void }} Ctx */

/** @param {import('playwright-core').Page} page @param {string} name */
async function photos(page, name) {
  const folder = process.env.SKRIPT_FOTOS;
  if (!folder) return;
  for (const scheme of /** @type {const} */ (['light', 'dark'])) {
    for (const width of [390, 1280]) {
      await page.emulateMedia({ colorScheme: scheme });
      await page.setViewportSize({ width, height: 900 });
      await page.waitForTimeout(400);
      await page.screenshot({ path: join(folder, `${name}-${width}-${scheme}.png`), fullPage: true });
    }
  }
  await page.emulateMedia({ colorScheme: 'light' });
  await page.setViewportSize({ width: 1280, height: 800 });
}

export const tests = [
  {
    name: 'Baum: Antworten zum selben Abschnitt teilen sich eine Linie',
    /** @param {Ctx} ctx */
    async run({ page, api, step }) {
      const [script] = await api('POST', '/api/db/scripts', { title: 'Baum-Test' });
      const make = async (n, title, text) =>
        (await api('POST', '/api/db/script_sections', { script_id: script.id, section_order: n, title, section_text: text }))[0];
      const frage = await make(0, 'Frage', 'Wie lösen Sie das heute?');
      const skala = await make(1, 'Skala-Technik', 'Auf einer Skala von eins bis zehn …');
      const ende = await make(2, 'Ende', 'Danke für das Gespräch.');
      const answer = (from, to, label, position) =>
        api('POST', '/api/db/script_branches', {
          script_id: script.id, from_section_id: from.id, to_section_id: to.id, label, position
        });
      await answer(frage, skala, 'Agentur', 0);
      await answer(frage, skala, 'inhouse', 1);
      await answer(frage, skala, 'läuft gut', 2);
      await answer(skala, ende, 'Ja', 0);
      await api('PATCH', `/api/db/scripts?id=eq.${script.id}`, { root_section_id: frage.id });

      step('Bearbeiten, Ansicht „Baum“');
      await page.goto(`/scripts/${script.id}/edit`);
      await page.locator('[aria-label="Baum"], [title="Baum"]').first().click();
      await page.locator('.svelte-flow__node').first().waitFor();

      step('drei Antworten, aber nur eine Linie je Paar');
      assert.equal(await page.locator('.svelte-flow__edge').count(), 2);
      for (const text of ['Agentur', 'inhouse', 'läuft gut']) {
        await page.locator('.svelte-flow').getByText(text, { exact: true }).waitFor();
      }
      await photos(page, 'baum');

      step('eine Antwort im gemeinsamen Etikett ändern');
      await page.locator('.svelte-flow').getByText('inhouse', { exact: true }).click();
      const input = page.locator('.svelte-flow .answers input');
      await input.fill('selbst gemacht');
      await input.press('Enter');
      await page.locator('.svelte-flow').getByText('selbst gemacht', { exact: true }).waitFor();
      const saved = await api('GET', `/api/db/script_branches?script_id=eq.${script.id}&order=position`);
      assert.deepEqual(saved.map((b) => b.label).sort(), ['Agentur', 'Ja', 'läuft gut', 'selbst gemacht']);
    }
  }
];
