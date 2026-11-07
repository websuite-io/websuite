/**
 * Browser-Test der Bausteine (`projekte.bausteine`) - `npm run test:browser -- --nur projekte`.
 *
 * Das Beispiel aus der Hilfe: eine Marketing-Thesis gehört zum Kunden. In der Vorlage „Webseite“ hängt
 * „+ Baustein“ einen Meilenstein „Marketing-Thesis“ an; im Projekt aus der Vorlage steht daran „Marketing-Thesis
 * ausfüllen“ - die Thesis in Bereichen ausfüllen (eine Liste mit mehreren Einträgen) und fertig setzen, der
 * Meilenstein ist erreicht. Im Projekt „Local Ads“ legt „+ Baustein“ den Meilenstein an, er zeigt gleich
 * „vorhanden“ und ist erreicht. Dann eine neue Bausteinart auf ihrer Seite: Bereich anlegen, Frage hinein.
 * Mit `PROJEKTE_FOTOS=<ordner>` legt der Test Bildschirmfotos hell/dunkel bei 390 und 1280 px ab
 * (Vorlage, Projekt, Baustein, Organisation, Seite „Bausteine“, Bausteinart) und prüft, dass nichts quer scrollt.
 */
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { join } from 'node:path';

/**
 * Schwere Funde von axe (critical, serious) auf der Seite, wie `npm run a11y` - hier, weil die Seite einer
 * Bausteinart mit Menü nur mit Daten aus dem Test entsteht.
 * @param {import('playwright-core').Page} page
 */
async function axe(page) {
  if (!(await page.evaluate(() => 'axe' in window))) {
    await page.addScriptTag({ content: readFileSync(createRequire(import.meta.url).resolve('axe-core/axe.min.js'), 'utf8') });
  }
  return page.evaluate(async () =>
    // @ts-expect-error - axe kommt aus dem Skript oben
    (await window.axe.run(document, { resultTypes: ['violations'] })).violations
      .filter((/** @type {{ impact: string }} */ v) => v.impact === 'critical' || v.impact === 'serious')
      .map((/** @type {{ id: string, nodes: { target: string[] }[] }} */ v) => `${v.id}: ${v.nodes.map((n) => n.target.join(' ') + ' ' + /** @type {any} */ (n).html + ' ' + /** @type {any} */ (n).failureSummary).join(', ')}`)
  );
}

/** @typedef {{ page: import('playwright-core').Page, api: (method: string, path: string, body?: unknown) => Promise<any>, step: (text: string) => void }} Ctx */

/** @param {import('playwright-core').Page} page @param {string} name */
async function photos(page, name) {
  const folder = process.env.PROJEKTE_FOTOS;
  if (!folder) return;
  for (const scheme of /** @type {const} */ (['light', 'dark'])) {
    for (const width of [390, 1280]) {
      await page.emulateMedia({ colorScheme: scheme });
      await page.setViewportSize({ width, height: 900 });
      await page.waitForTimeout(400);
      await page.screenshot({ path: join(folder, `bausteine-${name}-${width}-${scheme}.png`), fullPage: true });
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth);
      assert.equal(overflow, false, `${name} scrollt quer bei ${width} px`);
    }
  }
  await page.emulateMedia({ colorScheme: 'light' });
  await page.setViewportSize({ width: 1280, height: 900 });
}

/**
 * Bildschirmfotos mit offenem Menü - je Breite neu geöffnet (`open`), weil das Menü beim Ändern der Größe zugeht.
 * @param {import('playwright-core').Page} page @param {string} name @param {() => Promise<void>} open
 */
async function photosMenu(page, name, open) {
  const folder = process.env.PROJEKTE_FOTOS;
  if (!folder) return;
  await page.keyboard.press('Escape');
  for (const scheme of /** @type {const} */ (['light', 'dark'])) {
    for (const width of [390, 1280]) {
      await page.emulateMedia({ colorScheme: scheme });
      await page.setViewportSize({ width, height: 900 });
      await page.waitForTimeout(400);
      await open();
      await page.waitForTimeout(300);
      await page.screenshot({ path: join(folder, `bausteine-${name}-${width}-${scheme}.png`) });
      await page.keyboard.press('Escape');
    }
  }
  await page.emulateMedia({ colorScheme: 'light' });
  await page.setViewportSize({ width: 1280, height: 900 });
  await page.waitForTimeout(300);
  await open();
}

export const tests = [
  {
    name: 'Bausteine: Vorlage „+ Baustein“, im Projekt ausfüllen - Meilenstein erreicht; Local Ads „vorhanden“; Bausteinart mit Bereichen',
    /** @param {Ctx} ctx */
    async run({ page, api, step }) {
      const [thesis] = await api('POST', '/api/db/projekte_asset_types', {
        name: 'Marketing-Thesis',
        description: '## So geht’s\n\n1. Interview mit dem Kunden\n2. **Kernbotschaft** in einem Satz\n\nVorlage: [Leitfaden](https://example.org/thesis)',
        valid_months: 12,
        sections: [
          { id: 'zielgruppe', label: 'Zielgruppe', help: 'Für wen der Kunde arbeitet.' },
          { id: 'positionierung', label: 'Positionierung' },
          { id: 'botschaften', label: 'Botschaften' }
        ],
        questions: [
          { label: 'Wer ist die Zielgruppe?', kind: 'long', required: true, section: 'zielgruppe', help: 'Alter, Lage, Lebenssituation.' },
          { label: 'Personas', kind: 'list', section: 'zielgruppe' },
          { label: 'Nutzenversprechen', kind: 'long', section: 'positionierung' },
          { label: 'Wettbewerb', kind: 'list', section: 'positionierung' },
          { label: 'Kernbotschaft', kind: 'long', required: true, section: 'botschaften' },
          { label: 'Tonalität', kind: 'choice', choices: ['locker', 'seriös'], section: 'botschaften' },
          { label: 'Quelle', kind: 'link', section: 'botschaften' }
        ]
      });
      await api('POST', '/api/db/projekte_asset_types', {
        name: 'Logo & CI', position: 1, questions: [{ label: 'Logo-Datei', kind: 'file', required: true }]
      });
      const [org] = await api('POST', '/api/db/crm_organizations', { name: 'Bäckerei Sonne' });
      const [template] = await api('POST', '/api/db/projekte_templates', {
        name: 'Webseite', items: [{ title: 'Gestaltung', offset_days: 14, tasks: [{ title: 'Entwurf zeigen' }] }]
      });

      step('Vorlage „Webseite“: „+ Baustein“ → Marketing-Thesis');
      await page.goto('/projekte/vorlagen', { waitUntil: 'networkidle', timeout: 120_000 });
      await page.getByRole('button', { name: 'Vorlage bearbeiten' }).first().click();
      await page.getByRole('button', { name: 'Baustein', exact: true }).click();
      await page.getByRole('menuitem', { name: 'Marketing-Thesis' }).click();
      await page.getByLabel('Baustein', { exact: true }).nth(1).waitFor();
      assert.equal(await page.getByLabel('Baustein', { exact: true }).nth(1).inputValue(), thesis.id);
      await photos(page, 'vorlage');
      await page.getByRole('button', { name: 'Speichern' }).click();
      await page.getByText('Vorlage gespeichert').waitFor({ timeout: 20_000 });
      const [saved] = await api('GET', `/api/db/projekte_templates?id=eq.${template.id}`);
      assert.equal(saved.items[1].title, 'Marketing-Thesis');
      assert.deepEqual(saved.items[1].ext, { 'projekte.bausteine': { type: thesis.id } });

      step('Projekt aus der Vorlage: am Meilenstein „Marketing-Thesis ausfüllen“');
      const [web] = await api('POST', '/api/db/projekte_projects', { name: 'Webseite', status: 'active', organization_id: org.id });
      await api('POST', `/api/projekte/projects/${web.id}/template`, { template_id: template.id });
      await page.goto(`/projekte/projekt/${web.id}`, { waitUntil: 'networkidle', timeout: 120_000 });
      const fill = page.getByRole('link', { name: 'Marketing-Thesis ausfüllen' });
      await fill.waitFor({ timeout: 20_000 });
      await photos(page, 'projekt');
      await fill.click();
      await page.waitForURL(/\/projekte\/bausteine\/neu\?/);
      await page.getByText('0 von 2 Pflichtfragen').first().waitFor({ timeout: 20_000 });

      step('Fertig ohne Pflichtfragen - Meldung und Feldfehler');
      await page.getByRole('button', { name: 'Fertig', exact: true }).click();
      await page.getByText('Noch 2 Pflichtfragen offen.').waitFor();
      await page.getByText('Pflicht – zum Fertigsetzen beantworten.').first().waitFor();

      step('Bereich „Zielgruppe“: langer Text und eine Liste mit zwei Personas');
      await page.getByLabel('Wer ist die Zielgruppe?').fill('Familien im Viertel, die morgens frisches Brot wollen.');
      await page.getByLabel('Personas – Eintrag 1').fill('Petra, 52, holt jeden Samstag Brötchen');
      await page.getByRole('button', { name: 'Eintrag hinzufügen' }).click();
      await page.getByLabel('Personas – Eintrag 2').fill('Jens, 34, kauft auf dem Weg zur Arbeit');
      await photos(page, 'baustein');
      await page.getByRole('link', { name: 'Weiter: Positionierung' }).click();
      await page.getByLabel('Nutzenversprechen').waitFor();
      await page.getByRole('link', { name: /^Botschaften/ }).first().click();
      await page.getByLabel('Kernbotschaft').fill('Frisches Brot, das schmeckt wie früher.');
      await page.getByLabel('Tonalität').selectOption('locker');
      await page.getByText('2 von 2 Pflichtfragen').first().waitFor();
      await page.getByRole('button', { name: 'Fertig', exact: true }).click();
      await page.getByText('Baustein fertig (Version 1).').waitFor();
      await page.waitForURL(/\/projekte\/bausteine\/[0-9a-f-]{36}/);
      const [stored] = await api('GET', `/api/db/projekte_assets?asset_type_id=eq.${thesis.id}`);
      assert.equal(stored.status, 'done');
      assert.equal(stored.source_project_id, web.id);
      assert.equal(stored.answers[thesis.questions[1].id].length, 2, 'Personas als Liste mit zwei Einträgen');

      step('Zurück ins Projekt: „Marketing-Thesis vorhanden“, Meilenstein erreicht');
      await page.getByRole('link', { name: 'Zurück' }).first().click();
      await page.waitForURL(new RegExp(`/projekte/projekt/${web.id}`));
      await page.getByRole('link', { name: 'Marketing-Thesis vorhanden' }).waitFor({ timeout: 20_000 });
      const reached = await api('GET', `/api/db/projekte_milestones?project_id=eq.${web.id}&title=eq.Marketing-Thesis`);
      assert.equal(reached[0].done, true);

      step('Projekt „Local Ads“: „+ Baustein“ → Marketing-Thesis ist gleich vorhanden');
      const [ads] = await api('POST', '/api/db/projekte_projects', { name: 'Local Ads', status: 'active', organization_id: org.id });
      await api('POST', '/api/db/projekte_milestones', { project_id: ads.id, title: 'Kampagne aufsetzen', position: 0 });
      await page.goto(`/projekte/projekt/${ads.id}`, { waitUntil: 'networkidle', timeout: 120_000 });
      await page.getByRole('button', { name: 'Baustein', exact: true }).click();
      await page.getByRole('menuitem', { name: 'Marketing-Thesis' }).click();
      await page.getByRole('link', { name: 'Marketing-Thesis vorhanden' }).waitFor({ timeout: 20_000 });
      const [adsMilestone] = await api('GET', `/api/db/projekte_milestones?project_id=eq.${ads.id}&title=eq.Marketing-Thesis`);
      assert.equal(adsMilestone.done, true);
      await photos(page, 'projekt-vorhanden');

      step('Organisation: 1 von 2 fertig');
      await page.goto(`/crm/organisation/${org.id}`, { waitUntil: 'networkidle', timeout: 120_000 });
      await page.getByText('Bausteine (1 von 2 fertig)').waitFor({ timeout: 20_000 });
      await photos(page, 'organisation');

      step('Seite „Bausteine“');
      await page.goto('/projekte/bausteine', { waitUntil: 'networkidle', timeout: 120_000 });
      await page.getByRole('heading', { name: 'Bausteinarten', exact: true }).waitFor({ timeout: 20_000 });
      await photos(page, 'seite');

      step('Bausteinart der Thesis: Bereich „Zielgruppe“ mit ihren Fragen');
      await page.goto(`/projekte/bausteine/art/${thesis.id}?bereich=zielgruppe`, { waitUntil: 'networkidle', timeout: 120_000 });
      await page.getByRole('listitem', { name: 'Wer ist die Zielgruppe?' }).waitFor({ timeout: 20_000 });
      await photos(page, 'art-bereich');
      step('Neue Bausteinart: Name als Titel, Bereich anlegen, Frage hinein - speichert von selbst');
      await page.goto('/projekte/bausteine', { waitUntil: 'networkidle', timeout: 120_000 });
      await page.getByRole('link', { name: 'Neue Bausteinart' }).click();
      await page.waitForURL(/\/projekte\/bausteine\/art\/neu/);
      await page.getByLabel('Name', { exact: true }).first().fill('Zielgruppe & Personas');
      await page.waitForURL(/\/projekte\/bausteine\/art\/[0-9a-f-]{36}/, { timeout: 20_000 });
      await page.getByRole('button', { name: 'Bereich hinzufügen' }).first().click();
      await page.getByPlaceholder('Bereich 2').fill('Personas');
      await page.getByRole('button', { name: 'Frage hinzufügen' }).click();
      await page.getByRole('textbox', { name: 'Frage', exact: true }).fill('Wer kauft?');
      await page.getByLabel('Art', { exact: true }).selectOption('list');
      await page.getByText('gespeichert', { exact: false }).first().waitFor({ timeout: 20_000 });
      await page.waitForTimeout(1500);
      await photos(page, 'art');
      const [created] = await api('GET', `/api/db/projekte_asset_types?name=eq.${encodeURIComponent('Zielgruppe & Personas')}`);
      assert.deepEqual(created.sections.map((/** @type {{ label: string }} */ s) => s.label), ['Fragen', 'Personas']);
      assert.equal(created.questions[0].section, created.sections[1].id);
      assert.equal(created.questions[0].kind, 'list');
    }
  },
  {
    name: 'Bausteine: Bereiche in der Seitenleiste umbenennen, verschieben (Ziehen, Alt + Pfeil) und entfernen',
    /** @param {Ctx} ctx */
    async run({ page, api, step }) {
      const [art] = await api('POST', '/api/db/projekte_asset_types', {
        name: 'Leiste',
        sections: [
          { id: 'eins', label: 'Eins', help: '' },
          { id: 'zwei', label: 'Zwei', help: '' },
          { id: 'drei', label: 'Drei', help: '' }
        ],
        questions: [{ label: 'Frage in Zwei', kind: 'short', section: 'zwei' }]
      });
      /** Die Bereiche, wie sie gespeichert sind - sobald sie `expected` entsprechen. */
      const stored = async (/** @type {string[]} */ expected) => {
        for (let i = 0; i < 40; i++) {
          const [row] = await api('GET', `/api/db/projekte_asset_types?id=eq.${art.id}`);
          const labels = row.sections.map((/** @type {{ label: string }} */ s) => s.label);
          if (JSON.stringify(labels) === JSON.stringify(expected)) return row;
          await page.waitForTimeout(250);
        }
        const [row] = await api('GET', `/api/db/projekte_asset_types?id=eq.${art.id}`);
        assert.deepEqual(row.sections.map((/** @type {{ label: string }} */ s) => s.label), expected);
        return row;
      };
      const leiste = page.getByRole('navigation', { name: 'Leiste' });
      await page.goto(`/projekte/bausteine/art/${art.id}?bereich=eins`, { waitUntil: 'networkidle', timeout: 120_000 });
      await leiste.getByRole('link', { name: 'Eins', exact: true }).waitFor({ timeout: 20_000 });

      step('Barrierefreiheit (axe) bei 390 und 1280 px, hell und dunkel - ohne und mit offenem Menü');
      for (const scheme of /** @type {const} */ (['light', 'dark'])) {
        for (const width of [390, 1280]) {
          await page.emulateMedia({ colorScheme: scheme });
          await page.setViewportSize({ width, height: 900 });
          await page.waitForTimeout(300);
          assert.deepEqual(await axe(page), [], `axe ${width} ${scheme}`);
          await page.locator('[data-side-item="zwei"]:visible').click({ button: 'right' });
          await page.getByRole('menuitem', { name: 'Umbenennen' }).waitFor();
          await page.waitForTimeout(300); // bis das Menü aufgeblendet ist
          assert.deepEqual(await axe(page), [], `axe mit Menü ${width} ${scheme}`);
          await page.keyboard.press('Escape');
        }
      }
      await page.emulateMedia({ colorScheme: 'light' });
      await page.setViewportSize({ width: 1280, height: 900 });

      step('⋯ → Umbenennen: „Eins“ wird „Start“ (Enter)');
      await leiste.getByRole('link', { name: 'Eins', exact: true }).hover();
      await leiste.getByRole('button', { name: 'Aktionen für „Eins“' }).click();
      await photosMenu(page, 'leiste-menue', async () => {
        await page.locator('[data-side-item="eins"]:visible').click({ button: 'right' });
      });
      await page.getByRole('menuitem', { name: 'Umbenennen' }).click();
      const feld = page.getByRole('textbox', { name: 'Neuer Name für „Eins“' });
      // Das Feld hat den Fokus, sobald das Menü zu ist.
      await page.waitForFunction(() => document.activeElement?.getAttribute('aria-label') === 'Neuer Name für „Eins“');
      await feld.fill('Start');
      await feld.press('Enter');
      await stored(['Start', 'Zwei', 'Drei']);
      await page.getByRole('complementary').getByText('· gespeichert').waitFor();
      // Der Fokus steht wieder auf der Zeile.
      assert.equal(await page.evaluate(() => document.activeElement?.textContent?.trim()), 'Start');

      step('Alt + Pfeil runter: „Start“ an Stelle 2');
      await leiste.getByRole('link', { name: 'Start', exact: true }).focus();
      await page.keyboard.press('Alt+ArrowDown');
      await stored(['Zwei', 'Start', 'Drei']);
      await page.getByText('„Start“ steht jetzt an Stelle 2 von 3').waitFor({ state: 'attached' });

      step('Ziehen: „Drei“ ganz nach oben');
      const drei = leiste.getByRole('link', { name: 'Drei', exact: true });
      const zwei = leiste.getByRole('link', { name: 'Zwei', exact: true });
      await drei.dragTo(zwei, { targetPosition: { x: 20, y: 3 } });
      await stored(['Drei', 'Zwei', 'Start']);

      step('Rechtsklick → Bereich entfernen (mit Frage: nachfragen)');
      await zwei.click({ button: 'right' });
      await page.getByRole('menuitem', { name: 'Bereich entfernen' }).click();
      await page.getByRole('button', { name: 'Löschen', exact: true }).click();
      const row = await stored(['Drei', 'Start']);
      assert.equal(row.questions.length, 0);
    }
  }
];
