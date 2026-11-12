/**
 * Browser-Test „Blockeditor“ (Core 1.3.11) - `npm run test:browser -- --nur core`.
 *
 * Auf der Prüfseite `/dev/editor` (nur in der Entwicklung), ohne Learn: Vorschau ohne Fokus, tippen mit kurzer Schreibweise, Enter
 * teilt, `/todo` macht eine Checkliste, Backspace verbindet, Alt + Pfeil verschiebt, ⌘Z/Strg+Z bringt Inhalt und
 * Cursor zurück, gespeichert wird JSON mit Abschnitten und Marken, die Ansicht zeigt fett als `<strong>`. Dazu
 * die Palette (Klick und Ziehen) und Medien über die Ablage der Prüfseite (nur im Browser).
 */
import assert from 'node:assert/strict';

/** @typedef {{ page: import('playwright-core').Page, step: (text: string) => void }} Ctx */

const MOD = process.platform === 'darwin' ? 'Meta' : 'Control';

/** „Speichern“ klicken und den Fokus zurück an das Feld geben, in dem er stand (sonst gingen die Tasten an den Knopf). @param {import('playwright-core').Page} page */
async function saved(page) {
  const field = await page.evaluateHandle(() => document.activeElement);
  await page.getByTestId('save').click();
  await field.evaluate((el) => /** @type {HTMLElement} */ (el).focus?.());
  await field.dispose();
  return JSON.parse((await page.getByTestId('json').textContent()) ?? '{}');
}

/** Den Cursor ans Ende (`true`) oder an den Anfang des fokussierten Felds - End/Home tun das unter macOS nicht. @param {import('playwright-core').Page} page @param {boolean} end */
async function caretTo(page, end) {
  await page.evaluate((atEnd) => {
    const area = /** @type {HTMLTextAreaElement} */ (document.activeElement);
    const at = atEnd ? area.value.length : 0;
    area.setSelectionRange(at, at);
  }, end);
}

/** @param {import('playwright-core').Page} page */
const fields = (page) => page.locator('[data-block-editor] textarea[data-text]');

export const tests = [
  {
    name: 'Blockeditor: tippen, Enter, /todo, Backspace, verschieben, Rückgängig, speichern, lesen',
    /** @param {Ctx} ctx */
    async run({ page, step }) {
      await page.goto('/dev/editor', { waitUntil: 'networkidle' });
      await fields(page).first().waitFor();
      assert.equal(await fields(page).count(), 2);

      step('Ohne Fokus zeigt der Block die Vorschau, ein Klick setzt den Cursor in die kurze Schreibweise');
      const preview = page.locator('[data-block-editor] [data-preview]');
      assert.equal(await preview.count(), 1);
      assert.equal(await preview.locator('strong', { hasText: 'Absatz' }).count(), 1);
      await preview.locator('strong').click();
      assert.equal(await preview.count(), 0);
      const at = await page.evaluate(() => /** @type {HTMLTextAreaElement} */ (document.activeElement).selectionStart);
      assert.ok(at > 6 && at < 12, `Cursor bei ${at}, erwartet in „**Absatz**“`);

      step('Enter am Ende teilt, Text mit Kurzschreibweise');
      await caretTo(page, true);
      await page.keyboard.press('Enter');
      await page.keyboard.type('Neu mit **fett** und [Link](https://example.org)');
      let doc = await saved(page);
      assert.equal(doc.content.length, 3);
      assert.deepEqual(doc.content[2].text, [
        { text: 'Neu mit ' },
        { text: 'fett', marks: ['bold'] },
        { text: ' und ' },
        { text: 'Link', marks: ['link'], href: 'https://example.org/' }
      ]);
      assert.equal(await page.getByTestId('view').locator('strong', { hasText: 'fett' }).count(), 1);
      assert.equal(await page.getByTestId('view').locator('a[href="https://example.org/"]').count(), 1);

      step('/todo macht aus einem leeren Block eine Checkliste');
      await fields(page).nth(2).focus();
      await caretTo(page, true);
      await page.keyboard.press('Enter');
      await page.keyboard.type('/todo');
      await page.getByRole('listbox').waitFor();
      assert.equal(await page.getByRole('option').count(), 1);
      await page.keyboard.press('Enter');
      await page.keyboard.type('Erste Aufgabe');
      doc = await saved(page);
      assert.equal(doc.content[3].type, 'todo');
      assert.deepEqual(doc.content[3].text, [{ text: 'Erste Aufgabe' }]);

      step('Alt + Pfeil hoch verschiebt, der Fokus bleibt');
      await page.keyboard.press('Alt+ArrowUp');
      doc = await saved(page);
      assert.deepEqual(doc.content.map((/** @type {any} */ b) => b.type), ['heading', 'paragraph', 'todo', 'paragraph']);
      assert.equal(await page.evaluate(() => document.activeElement?.closest('[data-block]')?.querySelector('textarea')?.value), 'Erste Aufgabe');

      step('Rückgängig bringt die alte Reihenfolge zurück');
      await page.keyboard.press(`${MOD}+z`);
      doc = await saved(page);
      assert.deepEqual(doc.content.map((/** @type {any} */ b) => b.type), ['heading', 'paragraph', 'paragraph', 'todo']);

      step('Backspace am Anfang: erst Absatz, dann an den vorigen Block');
      await fields(page).nth(3).focus();
      await caretTo(page, false);
      await page.keyboard.press('Backspace');
      doc = await saved(page);
      assert.equal(doc.content[3].type, 'paragraph');
      await page.keyboard.press('Backspace');
      doc = await saved(page);
      assert.equal(doc.content.length, 3);
      assert.equal(doc.content[2].text.at(-1).text, 'Erste Aufgabe');

      step('Rückgängig bis zum Anfang, Wiederholen');
      for (let i = 0; i < 40; i++) await page.keyboard.press(`${MOD}+z`);
      doc = await saved(page);
      assert.equal(doc.content.length, 2);
      await page.keyboard.press(`${MOD}+Shift+z`);
      doc = await saved(page);
      assert.equal(doc.content.length, 3);
    }
  },
  {
    name: 'Blockeditor: Palette (Klick und Ziehen), Bild mit Alt-Text, Datei hineinziehen',
    // Hoch genug, dass nichts scrollt - sonst verschiebt sich die mitlaufende Palette unter der Maus.
    viewport: { width: 1280, height: 1600 },
    /** @param {Ctx} ctx */
    async run({ page, step }) {
      await page.goto('/dev/editor', { waitUntil: 'networkidle' });
      await fields(page).first().waitFor();
      const tile = (/** @type {string} */ key) => page.locator(`[data-palette-block="${key}"]`);

      step('Klick in der Palette fügt hinter dem Block mit dem Cursor ein');
      await fields(page).nth(1).focus();
      await tile('quote#editor.block.info').click();
      let doc = await saved(page);
      assert.deepEqual(doc.content.map((/** @type {any} */ b) => b.type), ['heading', 'paragraph', 'quote']);
      assert.equal(doc.content[2].attrs.variant, 'info');
      assert.equal(await page.evaluate(() => document.activeElement?.closest('[data-block]')?.getAttribute('data-block')), doc.content[2].id);

      step('Aus der Palette ziehen: über die obere Hälfte der Überschrift = davor');
      await tile('divider#editor.block.divider').dragTo(page.locator('[data-block="start"]'), { targetPosition: { x: 80, y: 3 } });
      doc = await saved(page);
      assert.deepEqual(doc.content.map((/** @type {any} */ b) => b.type), ['divider', 'heading', 'paragraph', 'quote']);

      step('Bild: Datei wählen, Alt-Text, Ansicht');
      await tile('image#editor.block.image').click();
      const png = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==', 'base64');
      await page.locator('[data-media="image"] input[type=file]').setInputFiles({ name: 'plan.png', mimeType: 'image/png', buffer: png });
      await page.locator('[data-media="image"] img').waitFor();
      await page.locator('[data-media="image"] input:not([type=file])').fill('Schaltplan');
      doc = await saved(page);
      const image = doc.content.find((/** @type {any} */ b) => b.type === 'image');
      assert.ok(image.attrs.media, 'Bild ohne Kennung');
      assert.equal(image.attrs.alt, 'Schaltplan');
      assert.equal(await page.getByTestId('view').locator('img[alt="Schaltplan"]').count(), 1);

      step('Eine Datei auf einen Block ziehen: neuer Dateiblock mit Namen dahinter');
      await page.locator('[data-block="eins"]').evaluate((row) => {
        const data = new DataTransfer();
        data.items.add(new File(['%PDF-1.4'], 'Plan.pdf', { type: 'application/pdf' }));
        const box = row.getBoundingClientRect();
        const at = { clientX: box.left + 40, clientY: box.bottom - 2, bubbles: true, cancelable: true, dataTransfer: data };
        row.dispatchEvent(new DragEvent('dragover', at));
        row.dispatchEvent(new DragEvent('drop', at));
      });
      await page.locator('[data-media="file"] [data-slot="attachment"]').waitFor();
      doc = await saved(page);
      const at = doc.content.findIndex((/** @type {any} */ b) => b.id === 'eins');
      assert.equal(doc.content[at + 1].type, 'file');
      assert.equal(doc.content[at + 1].attrs.name, 'Plan.pdf');
      assert.ok(doc.content[at + 1].attrs.media);
      assert.equal(await page.getByTestId('view').getByText('Plan.pdf').count(), 1);
    }
  },
  {
    name: 'Blockeditor: Einfügen aus HTML und Markdown',
    /** @param {Ctx} ctx */
    async run({ page, step }) {
      await page.goto('/dev/editor', { waitUntil: 'networkidle' });
      await fields(page).first().waitFor();
      /** Einfügen wie aus der Zwischenablage in das fokussierte Feld. @param {Record<string, string>} data */
      const paste = (data) =>
        page.evaluate((items) => {
          const transfer = new DataTransfer();
          for (const [type, value] of Object.entries(items)) transfer.setData(type, value);
          document.activeElement?.dispatchEvent(new ClipboardEvent('paste', { clipboardData: transfer, bubbles: true, cancelable: true }));
        }, data);

      step('Ein fettes Wort aus einer Webseite kommt an den Cursor, in kurzer Schreibweise');
      await fields(page).first().focus();
      await caretTo(page, true);
      await paste({ 'text/html': '<meta charset="utf-8"><b>Neu</b>', 'text/plain': 'Neu' });
      assert.equal(await page.evaluate(() => /** @type {HTMLTextAreaElement} */ (document.activeElement).value), 'Blockeditor**Neu**');
      let doc = await saved(page);
      assert.deepEqual(doc.content[0].text, [{ text: 'Blockeditor' }, { text: 'Neu', marks: ['bold'] }]);

      step('HTML mit Überschrift, Liste und Skript: Blöcke, Skript weg, Text nach dem Cursor bleibt');
      await fields(page).nth(1).focus();
      await page.evaluate(() => /** @type {HTMLTextAreaElement} */ (document.activeElement).setSelectionRange(4, 4));
      await paste({ 'text/html': '<h2>Titel</h2><script>window.boese = 1</script><ul><li>a</li><li><a href="javascript:alert(1)">b</a></li></ul>', 'text/plain': 'x' });
      doc = await saved(page);
      assert.deepEqual(doc.content.map((/** @type {any} */ b) => b.type), ['heading', 'paragraph', 'heading', 'bullet', 'bullet']);
      assert.deepEqual(doc.content[2].text, [{ text: 'Titel' }]);
      assert.deepEqual(doc.content[1].text, [{ text: 'Ein ' }]);
      assert.deepEqual(doc.content[4].text, [{ text: 'b' }, { text: 'Absatz', marks: ['bold'] }, { text: '.' }]);
      assert.equal(await page.evaluate(() => /** @type {any} */ (window).boese), undefined);
      assert.ok(!JSON.stringify(doc).includes('javascript'));

      step('Mehrzeiliger Text wird als Markdown gelesen');
      await page.locator('[data-block-editor] textarea[data-text]').last().focus();
      await caretTo(page, true);
      await page.keyboard.press('Enter');
      await paste({ 'text/plain': '- [ ] Aufgabe\n- [x] erledigt' });
      doc = await saved(page);
      assert.deepEqual(doc.content.slice(-2).map((/** @type {any} */ b) => [b.type, b.attrs?.checked]), [['todo', false], ['todo', true]]);

      step('Über Markdown hin und zurück: Fett, Listen und Häkchen bleiben, das Markdown ist danach dasselbe');
      const markdown = await page.getByTestId('markdown').inputValue();
      assert.match(markdown, /\*\*Absatz\*\*/);
      await page.getByRole('button', { name: 'Aus Markdown laden' }).click();
      const again = await saved(page);
      assert.deepEqual(again.content.map((/** @type {any} */ b) => b.type), doc.content.map((/** @type {any} */ b) => b.type));
      assert.equal(await page.getByTestId('markdown').inputValue(), markdown);
    }
  },
  {
    name: 'Medien im Core: Bild hochladen, neu laden, vom Server lesen, Video spulen, fremder Ort verboten',
    viewport: { width: 1280, height: 1600 },
    /** @param {Ctx} ctx */
    async run({ page, step }) {
      await page.goto('/dev/editor', { waitUntil: 'networkidle' });
      await fields(page).first().waitFor();

      step('Bild über die Palette, hochladen in die Ablage des Core, speichern');
      await fields(page).nth(1).focus();
      await page.locator('[data-palette-block="image#editor.block.image"]').click();
      const png = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==', 'base64');
      await page.locator('[data-media="image"] input[type=file]').setInputFiles({ name: 'plan.png', mimeType: 'image/png', buffer: png });
      await page.locator('[data-media="image"] img').waitFor();
      const doc = await saved(page);
      const image = doc.content.find((/** @type {any} */ b) => b.type === 'image');
      assert.match(image.attrs.media, /^[0-9a-f]{32}$/);

      step('Neu laden: das Bild ist da und kommt vom Server');
      await page.reload({ waitUntil: 'networkidle' });
      const img = page.getByTestId('view').locator('img').first();
      await img.waitFor();
      assert.equal(await img.getAttribute('src'), `/api/core-media/${image.attrs.media}`);
      await page.waitForFunction(() => {
        const el = /** @type {HTMLImageElement | null} */ (document.querySelector('[data-testid="view"] img'));
        return Boolean(el && el.complete && el.naturalWidth > 0);
      });

      step('Video: Range liefert 206, ein fremder Ort ist verboten');
      const result = await page.evaluate(async () => {
        const csrf = document.cookie.split('; ').find((c) => c.startsWith('csrftoken='))?.split('=')[1] ?? '';
        const me = await (await fetch('/api/auth/me')).json();
        const video = new Uint8Array([0, 0, 0, 32, ...new TextEncoder().encode('ftypisom'), ...new Array(200).fill(7)]);
        const put = (place) => fetch(`/api/core-media?place=${place}&name=film.mp4`, {
          method: 'PUT', headers: { 'X-CSRFToken': csrf, 'Content-Type': 'application/octet-stream' }, body: video
        });
        const up = await put(`core.dev:${me.id}`);
        const { id, content_type } = await up.json();
        const part = await fetch(`/api/core-media/${id}`, { headers: { Range: 'bytes=4-11' } });
        const fremd = await put('core.dev:999999');
        return { up: up.status, content_type, part: part.status, range: part.headers.get('content-range'), text: await part.text(), fremd: fremd.status };
      });
      assert.deepEqual(result, { up: 201, content_type: 'video/mp4', part: 206, range: 'bytes 4-11/212', text: 'ftypisom', fremd: 403 });
    }
  }
];
