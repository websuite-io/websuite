import { defineConfig } from 'vitest/config';
import { fileURLToPath } from 'node:url';
import { svelte } from '@sveltejs/vite-plugin-svelte';
import { brandPlugin } from './core/tools/brand.mjs';
import { designPlugin } from './core/tools/design.mjs';

/**
 * Deliberately without the SvelteKit plugin: what is tested here are the plain
 * functions behind the learning method - the interval ladder, the cue levels,
 * the scoring - which need neither a DOM nor a build. `#core/…` and `#modules/…`
 * come from `imports` in package.json, as in the app.
 */
export default defineConfig({
  // `virtual:brand` - Name und Logo aus dem Produkt, wie beim Bauen.
  // `svelte()` übersetzt Komponenten und `.svelte.ts`, damit Tests sie mit `svelte/server`
  // zeichnen können (etwa, dass Markdown der KI nie ein Bild lädt).
  // `#design/…` immer aus `standard`: die Tests des Core prüfen den Core, die Designs prüft `designContract.test.ts`.
  plugins: [brandPlugin(), designPlugin({ design: 'standard' }), svelte({ compilerOptions: { runes: true } })],
  resolve: {
    alias: {
      // SvelteKit erzeugt dieses Modul beim Bauen; ohne das Plugin muss es
      // gestellt werden. Stores wie `theme.ts` fragen nach `browser`, bevor sie
      // ans DOM gehen - und unter `node` gibt es keines.
      '$app/env': fileURLToPath(
        new URL('./core/frontend/api/testing/appEnvironment.ts', import.meta.url)
      )
    }
  },
  test: {
    include: ['src/**/*.test.ts', 'core/**/*.test.ts', 'modules/**/*.test.ts'],
    environment: 'node'
  }
});
