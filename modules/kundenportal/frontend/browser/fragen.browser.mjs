/**
 * Browser-Test „Bausteine im Portal“ (`kundenportal.bausteine`) - `npm run test:browser -- --nur kundenportal`.
 *
 * Das Team gibt am Baustein „Marketing-Thesis“ nur den Bereich „Für den Kunden“ frei, der Kunde sieht auf der
 * Übersicht „Fragen für Sie“, beantwortet die Kernbotschaft (speichert sich von selbst) und schickt sie an das
 * Team. Danach liest er nur; im Team ist der Baustein weiter ein Entwurf, die interne Antwort unverändert, und
 * die Glocke meldet die Antworten. Mit `PORTAL_FOTOS=<ordner>` legt der Test Bildschirmfotos hell/dunkel bei
 * 390 und 1280 px ab (Freigabe im Team, Übersicht, Fragen, gesendet) und prüft, dass nichts quer scrollt.
 */
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { join } from 'node:path';

/** @typedef {{ page: import('playwright-core').Page, context: import('playwright-core').BrowserContext, base: string, api: (method: string, path: string, body?: unknown) => Promise<any>, step: (text: string) => void }} Ctx */

/** Schwere Funde von axe (critical, serious) - wie `npm run a11y`. @param {import('playwright-core').Page} page */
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

/**
 * Je Breite neu geladen, Übergänge aus (`animations: 'disabled'`): ein Bild über die ganze Seite ändert kurz die
 * Größe des Fensters, und der Übergang der Seitenleiste zeigte sonst einen halben Zustand. `before` öffnet danach
 * wieder, was zum Bild gehört (etwa einen Dialog).
 * @param {import('playwright-core').Page} page @param {string} name @param {{ full?: boolean, before?: () => Promise<void> }} [options]
 */
async function photos(page, name, options = {}) {
  const folder = process.env.PORTAL_FOTOS;
  if (!folder) return;
  // Meldungen unten rechts erst abwarten - sie verdeckten sonst das Bild.
  await page.locator('[data-sonner-toast]').first().waitFor({ state: 'detached', timeout: 15_000 }).catch(() => undefined);
  for (const scheme of /** @type {const} */ (['light', 'dark'])) {
    for (const width of [390, 1280]) {
      await page.emulateMedia({ colorScheme: scheme });
      await page.setViewportSize({ width, height: 900 });
      await page.reload({ waitUntil: 'networkidle' });
      await page.waitForTimeout(600);
      if (options.before) await options.before();
      await page.screenshot({ path: join(folder, `fragen-${name}-${width}-${scheme}.png`), fullPage: options.full !== false, animations: 'disabled' });
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth);
      assert.equal(overflow, false, `${name} scrollt quer bei ${width} px`);
    }
  }
  await page.emulateMedia({ colorScheme: 'light' });
  await page.setViewportSize({ width: 1280, height: 900 });
}

export const tests = [
  {
    name: 'Bausteine im Portal: Team gibt einen Bereich frei, Kunde beantwortet und sendet - Team sieht es, fertig bleibt beim Team',
    /** @param {Ctx} ctx */
    async run({ page, context, base, api, step }) {
      const [kind] = await api('POST', '/api/db/projekte_asset_types', {
        name: 'Marketing-Thesis',
        sections: [
          { id: 'kunde', label: 'Für den Kunden', help: 'Was nur Sie wissen.' },
          { id: 'intern', label: 'Intern' }
        ],
        questions: [
          { id: 'kern', label: 'Kernbotschaft', kind: 'long', required: true, section: 'kunde', help: 'Ein Satz, der hängen bleibt.' },
          { id: 'personas', label: 'Personas', kind: 'list', section: 'kunde' },
          { id: 'logo', label: 'Logo', kind: 'file', section: 'kunde' },
          { id: 'budget', label: 'Budget intern', kind: 'text', section: 'intern' }
        ]
      });
      const [org] = await api('POST', '/api/db/crm_organizations', { name: 'Bäckerei Sonne' });
      const [asset] = await api('POST', '/api/db/projekte_assets', {
        asset_type_id: kind.id, organization_id: org.id, answers: { budget: 'Geheim 5000' }
      });

      step('Team: „Im Portal freigeben“ - nur den Bereich „Für den Kunden“');
      await page.goto(`/projekte/bausteine/${asset.id}`, { waitUntil: 'networkidle', timeout: 120_000 });
      const share = page.locator('button:visible', { hasText: 'Im Portal freigeben' }).first();
      await share.waitFor({ timeout: 20_000 });
      const openDialog = async () => {
        await share.click();
        await page.getByRole('radio', { name: 'Nur diese Fragen' }).click();
        await page.getByRole('checkbox', { name: 'Intern', exact: true }).click();
        await page.waitForTimeout(300);
      };
      await openDialog();
      assert.equal(await page.getByRole('checkbox', { name: 'Budget intern' }).getAttribute('aria-checked'), 'false');
      assert.deepEqual(await axe(page), [], 'axe im Dialog');
      if (process.env.PORTAL_FOTOS) {
        await page.keyboard.press('Escape');
        await photos(page, 'team-dialog', { full: false, before: openDialog });
      }
      await page.getByRole('button', { name: 'Freigeben', exact: true }).click();
      await page.getByText('Im Portal: wartet auf Kunde').first().waitFor();
      const { release } = await api('GET', `/api/kundenportal-bausteine/assets/${asset.id}`);
      assert.deepEqual(release.question_ids, ['kern', 'personas', 'logo']);
      await photos(page, 'team');

      step('Kunde: Zugang mit Anmeldelink, Übersicht zeigt „Fragen für Sie“');
      const account = await api('POST', '/api/kundenportal/accounts', {
        organization_id: org.id, username: 'sonne', email: 'sonne@example.org', first_name: 'Sina'
      });
      const secret = String(account.link).split('#')[1];
      const customer = await context.browser()?.newContext({ baseURL: base, viewport: { width: 1280, height: 900 }, locale: 'de-DE' });
      assert.ok(customer);
      await customer.request.get(`${base}/api/auth/config`);
      const csrf = (await customer.storageState()).cookies.find((c) => c.name === 'csrftoken')?.value ?? '';
      const linked = await customer.request.post(`${base}/api/auth/link`, { data: { secret }, headers: { 'X-CSRFToken': csrf, Referer: `${base}/` } });
      assert.ok(linked.ok(), `Anmeldelink: ${linked.status()}`);
      const portal = await customer.newPage();
      await portal.goto('/kundenportal', { waitUntil: 'networkidle', timeout: 120_000 });
      await portal.getByRole('heading', { name: 'Fragen für Sie' }).waitFor({ timeout: 20_000 });
      await portal.getByRole('link', { name: /Fragen für Sie/ }).first().waitFor();
      await photos(portal, 'uebersicht');

      step('Kunde: Fragen öffnen - nur der freigegebene Bereich, nichts Internes');
      await portal.getByRole('link', { name: /Marketing-Thesis/ }).first().click();
      await portal.waitForURL(new RegExp(`/kundenportal/fragen/${asset.id}`));
      await portal.getByLabel('Kernbotschaft').waitFor();
      assert.equal(await portal.getByText('Budget intern').count(), 0);
      assert.equal(await portal.getByText('Geheim').count(), 0);
      await portal.getByText('0 von 1 Pflichtfragen').first().waitFor();

      step('Senden ohne Pflichtfrage - Meldung und Feldfehler');
      await portal.getByRole('button', { name: 'An das Team senden' }).first().click();
      await portal.getByText('Noch 1 Pflichtfragen offen').waitFor();
      await portal.getByText('Pflicht – zum Senden beantworten.').waitFor();

      step('Antworten - speichert sich von selbst');
      await portal.getByLabel('Kernbotschaft').fill('Frisches Brot, das schmeckt wie früher.');
      await portal.getByLabel('Personas – Eintrag 1').fill('Petra, 52, holt jeden Samstag Brötchen');
      await portal.getByText('Gespeichert').first().waitFor({ timeout: 20_000 });
      assert.deepEqual(await axe(portal), [], 'axe auf der Seite mit den Fragen');
      await photos(portal, 'ausfuellen');
      await portal.getByRole('button', { name: 'An das Team senden' }).first().click();
      await portal.getByText('Das Team sieht Ihre Antworten jetzt').waitFor();
      await portal.getByText('Sie haben diese Antworten an das Team gesendet.').waitFor();
      assert.equal(await portal.getByLabel('Kernbotschaft').isDisabled(), true, 'nach dem Senden nur lesen');
      await photos(portal, 'gesendet');
      await customer.close();

      step('Team: Antworten am Baustein, interne bleibt, Entwurf, Glocke');
      const [stored] = await api('GET', `/api/db/projekte_assets?id=eq.${asset.id}`);
      assert.equal(stored.answers.kern, 'Frisches Brot, das schmeckt wie früher.');
      assert.deepEqual(stored.answers.personas, ['Petra, 52, holt jeden Samstag Brötchen']);
      assert.equal(stored.answers.budget, 'Geheim 5000');
      assert.equal(stored.status, 'draft', 'fertig setzt nur das Team');
      const bell = await api('GET', '/api/notifications');
      assert.ok(bell.items.some((/** @type {{ key: string }} */ n) => n.key === 'kundenportal.bausteine.notify.sent'), 'Glocke');
      await page.reload({ waitUntil: 'networkidle' });
      await page.getByText(/Im Portal: vom Kunden gesendet am/).first().waitFor({ timeout: 20_000 });
      await page.getByRole('button', { name: 'Erneut freigeben' }).first().waitFor();
    }
  },
  {
    name: 'Bausteine im Portal: Stand als Punkt in der Liste der Bausteine und an der Organisation im CRM, Schalter für die Mail',
    /** @param {Ctx} ctx */
    async run({ page, context, base, api, step }) {
      const [kind] = await api('POST', '/api/db/projekte_asset_types', {
        name: 'Zielgruppe', questions: [{ id: 'wer', label: 'Wer kauft?', kind: 'text', required: true }]
      });
      const [org] = await api('POST', '/api/db/crm_organizations', { name: 'Gärtnerei Mond' });
      const [asset] = await api('POST', '/api/db/projekte_assets', { asset_type_id: kind.id, organization_id: org.id });
      const [other] = await api('POST', '/api/db/projekte_assets', { asset_type_id: kind.id, organization_id: (await api('POST', '/api/db/crm_organizations', { name: 'Ohne Portal' }))[0].id });
      const saved = await api('PUT', `/api/kundenportal-bausteine/assets/${asset.id}`, { question_ids: null });
      assert.equal(saved.mailed, 0, 'ohne Mailserver keine Mail');

      step('Liste der Bausteine: hohler gelber Punkt „wartet auf Kunde“, beim anderen keiner');
      await page.goto('/projekte/bausteine', { waitUntil: 'networkidle', timeout: 120_000 });
      const waiting = page.getByRole('img', { name: 'Im Portal: wartet auf Kunde' });
      await waiting.first().waitFor({ timeout: 20_000 });
      const row = (/** @type {string} */ name) => page.locator('li', { hasText: name });
      assert.equal(await row('Gärtnerei Mond').locator('[data-portal-state="waiting"]').count(), 1);
      assert.equal(await row('Ohne Portal').locator('[data-portal-state]').count(), 0, `nicht freigegeben (${other.id})`);
      await waiting.first().hover();
      await page.getByText('Im Portal: wartet auf Kunde').first().waitFor();
      assert.deepEqual(await axe(page), [], 'axe in der Liste');
      await page.mouse.move(0, 0);
      await photos(page, 'liste-wartet');

      step('Kunde sendet - Liste und Karte der Organisation zeigen „vom Kunden gesendet“');
      const account = await api('POST', '/api/kundenportal/accounts', {
        organization_id: org.id, username: 'mond', email: 'mond@example.org', first_name: 'Mia'
      });
      const secret = String(account.link).split('#')[1];
      const customer = await context.browser()?.newContext({ baseURL: base, viewport: { width: 1280, height: 900 }, locale: 'de-DE' });
      assert.ok(customer);
      await customer.request.get(`${base}/api/auth/config`);
      const csrf = async () => (await customer.storageState()).cookies.find((c) => c.name === 'csrftoken')?.value ?? '';
      const headers = async () => ({ 'X-CSRFToken': await csrf(), Referer: `${base}/` });
      assert.ok((await customer.request.post(`${base}/api/auth/link`, { data: { secret }, headers: await headers() })).ok());
      assert.ok((await customer.request.put(`${base}/api/portal/bausteine/${asset.id}`, { data: { answers: { wer: 'Familien mit Garten' } }, headers: await headers() })).ok());
      assert.ok((await customer.request.post(`${base}/api/portal/bausteine/${asset.id}/send`, { data: {}, headers: await headers() })).ok());

      step('Kunde: Schalter „Neue Fragen für Sie“ unter Benachrichtigungen');
      const portal = await customer.newPage();
      await portal.goto('/kundenportal/konto', { waitUntil: 'networkidle', timeout: 120_000 });
      const toggle = portal.getByRole('switch', { name: 'Neue Fragen für Sie' });
      await toggle.waitFor({ timeout: 20_000 });
      assert.equal(await toggle.getAttribute('aria-checked'), 'true');
      await toggle.click();
      await portal.getByText('Gespeichert').first().waitFor();
      const profile = await (await customer.request.get(`${base}/api/portal/profile`)).json();
      assert.deepEqual(profile.notifications.more, [{ kind: 'kundenportal.bausteine', on: false }]);
      // Die Meldung blendet ein und aus - axe mäße sonst ihre halbe Deckkraft.
      await portal.locator('[data-sonner-toast]').first().waitFor({ state: 'detached', timeout: 15_000 });
      assert.deepEqual(await axe(portal), [], 'axe auf der Kontoseite');
      await photos(portal, 'konto-schalter');
      await customer.close();

      await page.reload({ waitUntil: 'networkidle' });
      await page.getByRole('img', { name: /Im Portal: vom Kunden gesendet am/ }).first().waitFor({ timeout: 20_000 });
      await photos(page, 'liste-gesendet');
      await page.goto(`/crm/organisation/${org.id}`, { waitUntil: 'networkidle' });
      const sent = page.getByRole('img', { name: /Im Portal: vom Kunden gesendet am/ });
      await sent.first().waitFor({ timeout: 20_000 });
      assert.deepEqual(await axe(page), [], 'axe an der Organisation');
      await photos(page, 'organisation-gesendet');
    }
  }
];
