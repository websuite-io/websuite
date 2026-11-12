import adapter from '@sveltejs/adapter-static';
import { vitePreprocess } from '@sveltejs/vite-plugin-svelte';
import { sveltekit } from '@sveltejs/kit/vite';
import tailwindcss from '@tailwindcss/vite';
import { defineConfig, type Plugin, type ProxyOptions } from 'vite';
import { readFileSync } from 'node:fs';
import { sep } from 'node:path';
import { syncRoutes } from './core/tools/sync-routes.mjs';
import { brandPlugin } from './core/tools/brand.mjs';
import { designPlugin } from './core/tools/design.mjs';

/** Die Version eines installierten Pakets - für die Info-Seite in den Einstellungen. */
function versionOf(pkg: string): string {
  try {
    return JSON.parse(readFileSync(`node_modules/${pkg}/package.json`, 'utf8')).version;
  } catch {
    return '?';
  }
}

/**
 * Die Routen der Module (`modules/<name>/routes/`) nach `src/routes/(module)/`
 * spiegeln - vor SvelteKit, damit es sie beim Start schon findet, und bei jeder
 * Änderung neu. Begründung in `core/tools/sync-routes.mjs`.
 */
function moduleRoutes(): Plugin {
  const isRouteFile = (file: string) =>
    /[\\/]modules[\\/][^\\/]+[\\/](extensions[\\/][^\\/]+[\\/])?routes[\\/]/.test(file);
  return {
    name: 'modulstack-module-routes',
    enforce: 'pre',
    config() {
      syncRoutes();
    },
    configureServer(server) {
      server.watcher.add(`modules${sep}*${sep}routes`);
      server.watcher.add(`modules${sep}*${sep}extensions${sep}*${sep}routes`);
      server.watcher.on('all', (_event, file) => {
        if (!isRouteFile(file)) return;
        try {
          syncRoutes();
        } catch (error) {
          server.config.logger.error((error as Error).message);
        }
      });
    }
  };
}

/**
 * Der Weg zu Django. Läuft es nicht, antwortete Vite mit einem leeren 500 -
 * das sieht aus wie ein Fehler im Server, und das Verbindungs-Banner
 * (`core/frontend/api/http.ts`) schwieg. Caddy meldet im Betrieb 502; hier
 * dasselbe, damit „Server weg“ überall gleich aussieht.
 */
const apiPort = process.env.MODULSTACK_API_PORT || '8000';

const backend: ProxyOptions = {
  target: `http://127.0.0.1:${apiPort}`,
  changeOrigin: false,
  configure(proxy) {
    proxy.on('error', (_error, _req, res) => {
      if (!('writeHead' in res) || res.headersSent) return;
      res.writeHead(502, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify({ detail: `Der Server läuft nicht (127.0.0.1:${apiPort}).` }));
    });
  }
};

export default defineConfig({
  /*
   * Ein zweiter Entwicklungsserver neben `npm start` (etwa `npm run test:browser`) nimmt einen eigenen
   * Zwischenspeicher - zwei Server in `node_modules/.vite` stören einander beim Vorbündeln.
   */
  cacheDir: process.env.MODULSTACK_VITE_CACHE || undefined,
  plugins: [
    moduleRoutes(),
    brandPlugin(),
    // `#design/…` - die Gestaltung, die das Produkt gewählt hat (`core/tools/design.mjs`, Core 1.3.12).
    designPlugin(),
    tailwindcss(),
    /**
     * modulstack.app wird als Einzelseiten-Anwendung ausgeliefert.
     *
     * Drei Gründe fallen hier zusammen:
     *
     * 1. **Plugins.** Ein zur Laufzeit nachgeladenes Modul kann der Server nicht
     *    vorrendern - er hat den Code nicht, wenn die Seite entsteht.
     * 2. **Die App verhält sich längst so.** Jede Seite lädt ihre Daten in
     *    `onMount` hinter `requireUser()`; der SSR-Durchgang lieferte nur einen
     *    Ladering. Es ging nichts verloren, was vorher da war.
     * 3. **Die Auslieferung war ohnehin ungeklärt.** `adapter-auto` erkannte keine
     *    Zielumgebung und erzeugte gar kein `build/`.
     *
     * `fallback: 'index.html'` ist der Core: jede Adresse, für die es keine Datei
     * gibt - `/scripts/<id>/practice`, `/m/crm/lead/7` -, bekommt die Hülle, und
     * der Router im Browser entscheidet, was darin erscheint. Ohne das antwortete
     * ein Neuladen auf einer Unterseite mit 404.
     *
     * Darum auch kein `strict`: der Prüfer verlangt, dass jede Route vorrendert
     * werden kann, und das ist bei einer Anwendung hinter einer Anmeldung gerade
     * nicht der Fall.
     *
     * Bis SvelteKit 2 stand das in `svelte.config.js`; seit SvelteKit 3 nimmt es das Plugin.
     */
    sveltekit({
      preprocess: vitePreprocess(),
      /*
       * Der Code liegt nach dem White Paper: der Core in `core/frontend`, jedes Modul in
       * `modules/<name>/frontend`; `src/` ist nur die Hülle des Produkts. Importiert wird über
       * `#core/…` und `#modules/…` - Subpath-Imports in `package.json` (`imports`), die Node,
       * Vite, vitest und TypeScript gleich verstehen. Die Aliase `$core`/`$modules` hat
       * SvelteKit 3 abgekündigt.
       */

      adapter: adapter({
        // build/app und nicht build/: der Adapter leert seinen Zielordner vor jedem
        // Lauf, und daneben liegt die Doku in build/docs.
        // `MODULSTACK_BUILD_DIR`: der Installer baut daneben (`build/app-next`)
        // und schiebt das Ergebnis erst ein, wenn alles andere geklappt hat.
        pages: process.env.MODULSTACK_BUILD_DIR || 'build/app',
        assets: process.env.MODULSTACK_BUILD_DIR || 'build/app',
        fallback: 'index.html',
        precompress: false,
        strict: false
      }),

      /**
       * Merken, wenn eine neue Fassung ausgeliefert wird - etwa nach dem
       * Installieren eines Moduls. Die Shell fragt jede Minute `_app/version.json`
       * und bietet dann „Neu laden“ an; ein Tab mit der alten Fassung fände deren
       * Dateien sonst erst beim nächsten Seitenwechsel nicht mehr.
       */
      version: { pollInterval: 60_000 }
    })
  ],
  /*
   * Was das Frontend gebaut hat. Der Server kennt nur seine eigene Seite
   * (Django, Python); Svelte und SvelteKit stehen nur hier beim Bauen fest.
   * Gelesen in `core/frontend/api/info.ts`.
   */
  define: {
    __MODULSTACK_FRONTEND__: JSON.stringify({
      svelte: versionOf('svelte'),
      kit: versionOf('@sveltejs/kit'),
      vite: versionOf('vite'),
      // Mit welchem Node gebaut wurde - die Info-Seite zeigt es, wenn es vom Node des Servers abweicht.
      node: process.versions.node
    })
  },
  server: {
    // In production Caddy puts the API and the app on one origin. The proxy
    // reproduces that here, so the session cookie behaves the same in
    // development as it will in the end - no CORS, no special cases.
    proxy: {
      '/api': backend,
      '/admin': backend,
      // MCP und die OAuth-Anmeldung dafür - die Adressen der Metadaten stehen
      // an der Wurzel (RFC 8414, RFC 9728), nicht unter /api.
      '/mcp': backend,
      '/oauth': backend,
      '/.well-known': backend,
      // Die gebaute Doku - Django liefert sie nur an Angemeldete aus (App „Doku“).
      '/docs': backend
    },
    fs: {
      /*
       * SvelteKit erlaubt dem Entwicklungsserver nur `src/`, `.svelte-kit/` und
       * `node_modules/`. Seit dem Umbau nach dem White Paper liegt der Code in
       * `core/` und `modules/`, das Produkt in `products/` - ohne diese Zeile
       * antwortet der Entwicklungsserver dort mit 403, und die Seite bleibt
       * leer. Der Build liest die Dateien direkt und merkt davon nichts.
       */
      allow: ['core', 'modules', 'products']
    }
  },
  /*
   * Monacos Arbeiter werden als ES-Module gebaut. Das ist eine globale
   * Umstellung - der einzige andere Arbeiter im Projekt
   * (`lib/audioMetrics.worker.ts` im Modul „Skript üben") wird in `speechAnalysis.ts` ohnehin schon
   * mit `{ type: 'module' }` erzeugt, hier bricht also nichts.
   */
  worker: {
    format: 'es'
  },

  optimizeDeps: {
    // Sonst bündelt der Entwicklungsserver Monaco vor und man bekommt zwei
    // Instanzen desselben Moduls - Editor und Arbeiter finden sich dann nicht.
    exclude: ['monaco-editor']
  },

  build: {
    sourcemap: false
  },
  ssr: {
    noExternal: []
  }
});
