/**
 * Browser-Tests der Projekte - `npm run test:browser -- --nur projekte` (`core/tools/browser-test.mjs`,
 * eigener Server mit Wegwerf-Datenbank).
 *
 * **Projektseite:** in der Mitte nur die Meilensteine (Stand, x/y, Frist), aufklappen zeigt Status und Aufgaben
 * zum Abhaken; rechts „Verbindungen“ mit Kunde, Tickets und dem Deck-Board (`projekte.deck`, gegen einen
 * kleinen Deck-Ersatz auf einem freien Port), „In Deck öffnen“ am Meilenstein.
 *
 * **Zeitplan** (`projekte.gantt`): ein Balken lässt sich mit der Maus und mit den Pfeiltasten
 * verschieben; Beginn und Frist rücken gemeinsam um ganze Tage. Mit `PROJEKTE_FOTOS=<ordner>` legt der
 * Test Bildschirmfotos hell/dunkel bei 390 und 1280 px ab.
 */
import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import { join } from 'node:path';

/** @typedef {{ page: import('playwright-core').Page, api: (method: string, path: string, body?: unknown) => Promise<any>, step: (text: string) => void }} Ctx */

const day = (/** @type {number} */ offset) => new Date(Date.now() + offset * 86_400_000).toISOString().slice(0, 10);

/** Bildschirmfotos hell/dunkel bei 390 und 1280 px, wenn `PROJEKTE_FOTOS` gesetzt ist; nichts darf quer scrollen. */
async function photos(/** @type {import('playwright-core').Page} */ page, /** @type {string} */ name) {
  const folder = process.env.PROJEKTE_FOTOS;
  if (!folder) return;
  // Meldungen unten rechts erst gehen lassen - sie verdecken sonst die Seite.
  await page.locator('[data-sonner-toast]').first().waitFor({ state: 'detached', timeout: 15_000 }).catch(() => {});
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
  await page.setViewportSize({ width: 1280, height: 900 });
}

/** Ein kleiner Ersatz für Nextcloud Deck: nur `GET /boards`, mit Benutzer und App-Passwort. */
async function fakeDeck() {
  const server = createServer((request, response) => {
    const auth = `Basic ${Buffer.from('deck:app-pass').toString('base64')}`;
    if (request.headers.authorization !== auth) return void response.writeHead(401).end();
    if (request.url === '/index.php/apps/deck/api/v1.0/boards') {
      response.writeHead(200, { 'Content-Type': 'application/json' });
      return void response.end(JSON.stringify([{ id: 7, title: 'Webseite Sonnenschein' }, { id: 8, title: 'Alt', archived: true }]));
    }
    response.writeHead(404).end();
  });
  await new Promise((done) => server.listen(0, '127.0.0.1', () => done(undefined)));
  const address = server.address();
  assert.ok(address && typeof address === 'object');
  return { server, url: `http://127.0.0.1:${address.port}` };
}

export const tests = [
  {
    name: 'Projektseite: Meilensteine aufklappen und abhaken, Verbindungen, Deck',
    /** @param {Ctx} ctx */
    async run({ page, api, step }) {
      const deck = await fakeDeck();
      try {
        const [org] = await api('POST', '/api/db/crm_organizations', { name: 'Bäckerei Sonnenschein' });
        const [project] = await api('POST', '/api/db/projekte_projects', { name: 'Webseite', status: 'active', organization_id: org.id });
        const [konzept] = await api('POST', '/api/db/projekte_milestones', { project_id: project.id, title: 'Konzept', due_date: day(10), position: 0 });
        await api('POST', '/api/db/projekte_milestones', { project_id: project.id, title: 'Umsetzung', due_date: day(-2), position: 1 });
        await api('POST', '/api/db/projekte_tasks', { project_id: project.id, milestone_id: konzept.id, title: 'Entwurf', done: true, position: 0 });
        const [texte] = await api('POST', '/api/db/projekte_tasks', { project_id: project.id, milestone_id: konzept.id, title: 'Texte', position: 1 });
        await api('POST', '/api/db/projekte_tasks', { project_id: project.id, title: 'Domain klären', position: 2 });
        for (const title of ['Logo fehlt im Kopf', 'Impressum anpassen']) {
          const [ticket] = await api('POST', '/api/db/tickets_tickets', { title, organization_id: org.id });
          await api('POST', '/api/db/projekte_ticket_links', { project_id: project.id, ticket_id: ticket.id });
        }
        await api('POST', '/api/connections', { kind: 'nextcloud', label: 'Cloud', url: deck.url, secret: 'app-pass', options: { username: 'deck' } });

        step('Mitte: nur Meilensteine, zugeklappt, mit Stand und 1/2');
        await page.goto(`/projekte/projekt/${project.id}`, { waitUntil: 'networkidle', timeout: 120_000 });
        await page.getByRole('heading', { name: 'Meilensteine' }).waitFor({ timeout: 20_000 });
        const row = page.getByRole('button', { name: /^Konzept/ });
        assert.equal(await row.getAttribute('aria-expanded'), 'false');
        assert.match((await row.textContent()) ?? '', /1\/2/);
        await page.getByRole('img', { name: 'Überfällig' }).first().waitFor();
        assert.equal(await page.getByRole('checkbox', { name: 'Texte' }).count(), 0, 'Aufgaben erst nach dem Aufklappen');

        step('Aufklappen: Aufgabe abhaken, Aufgabe hinzufügen');
        await row.click();
        let saved = page.waitForResponse((r) => r.url().includes('/api/db/projekte_tasks') && r.request().method() === 'PATCH');
        await page.getByRole('checkbox', { name: 'Texte' }).click();
        await saved;
        await page.getByText('„Texte“ erledigt').waitFor();
        const [done] = await api('GET', `/api/db/projekte_tasks?id=eq.${texte.id}`);
        assert.equal(done.done, true);
        await page.locator(`[data-milestone="${konzept.id}"]`).getByPlaceholder('Aufgabe hinzufügen …').fill('Bilder');
        await page.keyboard.press('Enter');
        await page.getByRole('checkbox', { name: 'Bilder' }).waitFor();
        const [bilder] = await api('GET', `/api/db/projekte_tasks?project_id=eq.${project.id}&title=eq.Bilder`);
        assert.equal(bilder.milestone_id, konzept.id);

        step('Status des Meilensteins: erreicht');
        saved = page.waitForResponse((r) => r.url().includes('/api/db/projekte_milestones') && r.request().method() === 'PATCH');
        await page.locator(`#milestone-state-${konzept.id}`).selectOption('done');
        await saved;
        assert.equal((await api('GET', `/api/db/projekte_milestones?id=eq.${konzept.id}`))[0].done, true);

        step('Seitenleiste: Kunde und Deck-Board wählen');
        const side = page.locator('[data-connections]');
        await side.getByRole('link', { name: 'Bäckerei Sonnenschein' }).waitFor();
        await side.getByText('Tickets (2)').waitFor();
        await side.getByRole('link', { name: 'Logo fehlt im Kopf' }).waitFor();
        await side.getByRole('button', { name: 'Board wählen' }).click();
        await side.getByLabel('Board').selectOption({ label: 'Webseite Sonnenschein' });
        await side.getByRole('button', { name: 'Speichern' }).click();
        await page.getByText('Mit „Webseite Sonnenschein“ verknüpft').waitFor();
        const board = side.getByRole('link', { name: 'Webseite Sonnenschein' });
        assert.equal(await board.getAttribute('href'), `${deck.url}/index.php/apps/deck/board/7`);
        assert.equal(await board.getAttribute('target'), '_blank');

        step('„In Deck öffnen“ am aufgeklappten Meilenstein');
        const open = page.locator(`[data-milestone="${konzept.id}"]`).getByRole('link', { name: 'In Deck öffnen' });
        await open.waitFor();
        assert.equal(await open.getAttribute('href'), `${deck.url}/index.php/apps/deck/board/7`);
        await page.getByRole('button', { name: /^Ohne Meilenstein/ }).click();
        await page.getByRole('checkbox', { name: 'Domain klären' }).waitFor();
        await photos(page, 'projektseite');

        step('Andere Ansichten bleiben: Liste');
        await page.getByRole('button', { name: 'Liste' }).click();
        await page.getByRole('heading', { name: 'Aufgaben' }).waitFor();
        await page.getByRole('button', { name: 'Meilensteine' }).click();
        await page.getByRole('heading', { name: 'Meilensteine' }).waitFor();
      } finally {
        deck.server.close();
      }
    }
  },
  {
    name: 'Zeitplan: Balken ziehen und mit Pfeiltasten verschieben',
    /** @param {Ctx} ctx */
    async run({ page, api, step }) {
      const [project] = await api('POST', '/api/db/projekte_projects', { name: 'Webseite Relaunch', status: 'active' });
      await api('POST', '/api/db/projekte_milestones', { project_id: project.id, title: 'Abnahme', due_date: day(20), position: 0 });
      const [entwurf] = await api('POST', '/api/db/projekte_tasks', {
        project_id: project.id, title: 'Entwurf', start_date: day(0), due_date: day(4), position: 0
      });
      await api('POST', '/api/db/projekte_tasks', { project_id: project.id, title: 'Umsetzung', start_date: day(5), due_date: day(15), position: 1 });
      await api('POST', '/api/db/projekte_tasks', { project_id: project.id, title: 'Ohne Termin', position: 2 });

      step('Ansicht „Zeitplan“ wählen');
      await page.goto(`/projekte/projekt/${project.id}`, { waitUntil: 'networkidle', timeout: 120_000 });
      await page.getByRole('button', { name: 'Zeitplan' }).click();
      const bar = page.getByRole('button', { name: /^Entwurf:/ });
      await bar.waitFor({ timeout: 20_000 });

      step('Mit der Maus um einige Tage nach rechts');
      const box = await bar.boundingBox();
      const track = await page.locator('[data-track]').first().boundingBox();
      assert.ok(box && track);
      const perDay = track.width / 23; // 21 Tage + je ein Tag Luft
      await page.mouse.move(box.x + 5, box.y + box.height / 2);
      await page.mouse.down();
      await page.mouse.move(box.x + 5 + perDay * 2, box.y + box.height / 2, { steps: 8 });
      let saved = page.waitForResponse((r) => r.url().includes('/api/db/projekte_tasks') && r.request().method() === 'PATCH');
      await page.mouse.up();
      await saved;
      let [row] = await api('GET', `/api/db/projekte_tasks?id=eq.${entwurf.id}`);
      assert.equal(row.start_date, day(2));
      assert.equal(row.due_date, day(6));

      step('Pfeil links: einen Tag zurück');
      await page.getByRole('button', { name: /^Entwurf:/ }).focus();
      saved = page.waitForResponse((r) => r.url().includes('/api/db/projekte_tasks') && r.request().method() === 'PATCH');
      await page.keyboard.press('ArrowLeft');
      await saved;
      [row] = await api('GET', `/api/db/projekte_tasks?id=eq.${entwurf.id}`);
      assert.equal(row.start_date, day(1));
      assert.equal(row.due_date, day(5));

      await photos(page, 'zeitplan');
    }
  }
];
