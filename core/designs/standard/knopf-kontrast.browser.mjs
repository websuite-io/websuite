/**
 * Browser-Test „Kontrast der Knöpfe“ (Core 1.3.8) - `npm run test:browser -- --nur core`.
 *
 * Jede Variante von `ui/button` (primär, sekundär, rot, Rahmen, Geist) in Ruhe und beim Darüberfahren, hell
 * und dunkel, für jeden Akzent: axe prüft den Kontrast der Schrift (`color-contrast`, Ziel 4,5:1). Der primäre
 * Knopf färbt sich beim Darüberfahren über das Token `--color-primary-hover` (`app.css`) - vorher war er
 * durchscheinend (`bg-primary/80`) und fiel auf 3,57:1. Die Knöpfe stehen auf einer Karte (`bg-card`), wie auf
 * den meisten Seiten; die Klassen kommen aus `buttonVariants`, nicht abgeschrieben.
 */
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createRequire } from 'node:module';

/** @typedef {{ page: import('playwright-core').Page, step: (text: string) => void }} Ctx */

const VARIANTS = ['default', 'secondary', 'destructive', 'outline', 'ghost'];
const ACCENTS = ['blau', 'orange', 'gruen', 'violett', 'rose', 'neutral'];

/** Kontrast der Schrift eines Elements nach axe - `null`, wenn axe ihn nicht bestimmen kann. @param {import('playwright-core').Page} page @param {string} selector */
async function contrast(page, selector) {
  return page.evaluate(async (sel) => {
    // @ts-expect-error - axe kommt aus dem Skript
    const result = await window.axe.run({ include: [[sel]] }, { runOnly: ['color-contrast'] });
    const node = [...result.violations, ...result.passes].flatMap((/** @type {any} */ r) => r.nodes)[0];
    const data = node?.any?.[0]?.data;
    return data?.contrastRatio ? Number(data.contrastRatio) : null;
  }, selector);
}

export const tests = [
  {
    name: 'Knöpfe: Kontrast der Schrift in Ruhe und beim Darüberfahren, hell und dunkel, jeder Akzent',
    /** @param {Ctx} ctx */
    async run({ page, step }) {
      await page.goto('/dashboard', { waitUntil: 'networkidle' });
      await page.addScriptTag({ content: readFileSync(createRequire(import.meta.url).resolve('axe-core/axe.min.js'), 'utf8') });
      await page.evaluate(async (variants) => {
        const { buttonVariants } = await import(new URL('/core/designs/standard/ui/button/button.svelte', location.href).href);
        const box = document.createElement('div');
        box.id = 'knopf-kontrast';
        box.className = 'fixed inset-0 z-[9999] flex flex-col items-start gap-2 bg-card p-6 text-card-foreground';
        for (const variant of variants) {
          const button = document.createElement('button');
          button.type = 'button';
          button.id = `knopf-${variant}`;
          button.className = buttonVariants({ variant });
          button.textContent = `Knopf ${variant}`;
          box.append(button);
        }
        document.body.append(box);
      }, VARIANTS);

      /** @type {string[]} */
      const failures = [];
      for (const dark of [false, true]) {
        for (const accent of ACCENTS) {
          step(`${dark ? 'dunkel' : 'hell'}, ${accent}`);
          await page.evaluate(([d, a]) => {
            document.documentElement.classList.toggle('dark', Boolean(d));
            document.documentElement.dataset.accent = String(a);
          }, [dark, accent]);
          for (const variant of VARIANTS) {
            const selector = `#knopf-${variant}`;
            await page.mouse.move(1000, 700);
            await page.waitForTimeout(220);
            const rest = await contrast(page, selector);
            await page.hover(selector);
            await page.waitForTimeout(220);
            const hover = await contrast(page, selector);
            const label = `${dark ? 'dunkel' : 'hell'} ${accent} ${variant}: Ruhe ${rest}, Hover ${hover}`;
            console.log(`    ${label}`);
            assert.ok(rest !== null && hover !== null, `axe misst nichts: ${label}`);
            if (hover < 4.5 || rest < 4.5) failures.push(label);
          }
        }
      }
      assert.deepEqual(failures, [], 'Kontrast unter 4,5:1');
    }
  }
];
