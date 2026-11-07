import { modules } from '#core/shell/registry.svelte.ts';
import { restoreAvailable } from '#core/shell/moduleAvailability.ts';
import { findProduct, productExtensions, type ProductJson } from '#core/shell/product.ts';

/**
 * Die Module des Produkts anmelden - die Frontend-Hälfte von `activation.py`.
 *
 * Mit welchen Modulen das Produkt ausgeliefert wird, steht in
 * `products/<name>/product.json`; was danach installiert oder abgeschaltet wurde,
 * weiss der Server. Jedes Modul hat eine `frontend/module.ts` mit `register()`;
 * gefunden wird sie über ihren Ordner, nicht über eine Liste. Ein neues Modul
 * braucht damit keine Zeile in dieser Datei.
 *
 * Das Produkt wählt `VITE_MODULSTACK_PRODUCT`, dieselbe Wahl wie
 * `MODULSTACK_PRODUCT` im Backend (`resolve_product`); ohne Angabe das einzige unter
 * `products/`, ein früherer Name gilt über `aliases` in `product.json`.
 *
 * `eager`, weil die Kopfzeile mit dem ersten Zeichnen steht und die Module
 * bis dahin angemeldet sein müssen. Angemeldet wird jedes Modul im Ordner
 * `modules/`; ausgeblendet, was der Server als nicht installiert oder
 * abgeschaltet meldet (`modules.setAvailable` in der Registry).
 */


interface ModuleFrontend {
  register: () => void;
}

const PRODUCTS = import.meta.glob<ProductJson>('/products/*/product.json', {
  eager: true,
  import: 'default'
});
const FRONTENDS = import.meta.glob<ModuleFrontend>('/modules/*/frontend/module.ts', {
  eager: true
});
/**
 * Erweiterungen liegen im Ordner ihres Moduls und melden sich ebenso an - mit
 * `extension.ts` statt `module.ts`, als Eintrag `<modul>.<name>`, der nicht im
 * App-Menü erscheint. Was sie beitragen (Widgets, Fenster, Steckplätze), gilt
 * nur, solange sie und ihr Modul eingeschaltet sind.
 */
const EXTENSIONS = import.meta.glob<ModuleFrontend>('/modules/*/extensions/*/frontend/extension.ts', {
  eager: true
});
/**
 * Erweiterungen des Core (`core/extensions/<name>/`, Kennung `core.<name>`, etwa MCP) - wie die der
 * Module, nur mit dem Core als „Modul“. Sie kommen mit dem Core und sind von Haus aus an.
 */
const CORE_EXTENSIONS = import.meta.glob<ModuleFrontend>('/core/extensions/*/frontend/extension.ts', {
  eager: true
});
/**
 * Erweiterungen des Produkts (`products/<produkt>/extensions/<name>/`, Kennung `<produkt>.<name>`) -
 * Pflicht, immer an. Geladen werden nur die des laufenden Produkts.
 */
const PRODUCT_EXTENSIONS = import.meta.glob<ModuleFrontend>('/products/*/extensions/*/frontend/extension.ts', {
  eager: true
});

const PRODUCT = import.meta.env.VITE_MODULSTACK_PRODUCT || '';

/**
 * Einmal, nicht einmal pro Seitenaufruf.
 *
 * Die Anmeldung weist Doppelnamen laut ab, und beim Entwickeln läuft diese
 * Funktion durch die heisse Ersetzung mehrfach. Der Riegel dagegen steht
 * absichtlich **nicht** hier, sondern in der Registry: ein `let` in dieser Datei
 * verschwindet mit ihr, die Liste in `registry.svelte.ts` aber nicht - und dann
 * meldete der zweite Lauf einen Fehler über einen Zustand, den niemand
 * herbeigeführt hat. Die Begründung steht dort ausführlich.
 */
export function registerModules(): void {
  if (modules.builtinsRegistered) return;
  modules.markBuiltinsRegistered();

  const product = findProduct(PRODUCTS, PRODUCT);
  if (!product) {
    throw new Error(`Das Produkt ${PRODUCT || '(ohne Angabe)'} fehlt unter products/ - mit mehreren Produkten VITE_MODULSTACK_PRODUCT setzen.`);
  }

  // Alles, was im Bündel liegt - auch ein nachträglich installiertes Modul, das
  // das Produkt nicht nennt. Was davon eingeschaltet ist, sagt der Server
  // (`/api/modules`); bis er antwortet, gilt das Produkt.
  // Ein Modul, das beim Anmelden scheitert, fehlt - die App startet trotzdem. Sonst bliebe die
  // ganze Seite leer (so geschehen mit einem falschen Textschluessel einer Erweiterung).
  // Nur seine Erweiterungen dürfen Texte ersetzen (`overrides`) - sie melden sich zuletzt an.
  modules.setProduct(product.name);
  const fromProduct = productExtensions(PRODUCT_EXTENSIONS, product);
  for (const [path, frontend] of [
    ...Object.entries(CORE_EXTENSIONS),
    ...Object.entries(FRONTENDS),
    ...Object.entries(EXTENSIONS),
    ...fromProduct
  ]) {
    try {
      frontend.register();
    } catch (error) {
      console.error(`[Modul ${path}] nicht angemeldet:`, error);
    }
  }
  // Bis der Server antwortet: das Produkt, dazu die Erweiterungen des Core (von Haus aus an).
  const own = Object.keys(CORE_EXTENSIONS).map((path) => `core.${path.split('/')[3]}`);
  restoreAvailable([...own, ...product.modules, ...(product.extensions ?? []), ...fromProduct.map(([id]) => id)]);
}
