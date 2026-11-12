/**
 * Die Marke aus dem Produkt - Name, Logo, Symbole, App-Manifest.
 *
 * Derselbe Code ergibt die offene Ausgabe und den Marken-Build: was die App „ist“,
 * steht nicht im Core, sondern im Produkt (`products/<name>/product.json`, Abschnitt
 * `brand`, die Dateien daneben). Ohne `brand` gilt die neutrale Vorgabe „modulstack.app“
 * aus `core/frontend/design/brand/default/`.
 *
 *     "brand": {
 *       "name": "WebSuite",
 *       "description": "…",
 *       "icon": "brand/icon.svg",
 *       "icon_dark": "brand/icon-dark.svg",
 *       "logo_light": "brand/logo-light.svg",
 *       "logo_dark": "brand/logo-dark.svg",
 *       "favicon": "brand/favicon.png",
 *       "apple_touch_icon": "brand/apple-touch-icon.png",
 *       "icon_192": "brand/icon-192.png",
 *       "icon_512": "brand/icon-512.png",
 *       "color": "#0077ED",
 *       "color_dark": "#4AA0FF"
 *     }
 *
 * Was hier entsteht:
 * - das Modul `virtual:brand` (`{ name, oidc, source, legal, icon, iconDark, logoLight, logoDark }`) für die Oberfläche,
 *   gelesen über `core/frontend/design/brand/brand.ts`;
 * - `PUBLIC_BRAND_NAME` für `src/app.html`;
 * - `PUBLIC_BRAND_STYLE` für `src/app.html`: die Markenfarbe als `--brand`/`--brand-dark` - sie ist
 *   die Vorgabe der Akzentfarbe („Blau“); ohne `color` bleibt das Blau aus `app.css`;
 * - `/favicon.png`, `/apple-touch-icon.png`, `/icon-192.png`, `/icon-512.png` und
 *   `/manifest.webmanifest` - beim Entwickeln ausgeliefert, beim Bauen geschrieben.
 *
 * Das Produkt wählt `MODULSTACK_PRODUCT` wie am Server (`registry/activation.py`).
 */

import { createHash } from 'node:crypto';
import { existsSync, readdirSync, readFileSync } from 'node:fs';
import { join, resolve } from 'node:path';

/**
 * Der Ordner des Produkts - wie `resolve_product` in `registry/activation.py`: ohne Angabe das einzige
 * unter `products/`, ein früherer Name über `aliases` in `product.json`.
 *
 * @param {string} root
 * @param {string} [wanted]
 */
export function productFolder(root, wanted = process.env.MODULSTACK_PRODUCT || '') {
  const dir = resolve(root, 'products');
  const found = existsSync(dir) ? readdirSync(dir).filter((n) => existsSync(join(dir, n, 'product.json'))).sort() : [];
  if (!wanted) return found.length === 1 ? found[0] : '';
  if (found.includes(wanted)) return wanted;
  for (const name of found) {
    try {
      if ((JSON.parse(readFileSync(join(dir, name, 'product.json'), 'utf8')).aliases || []).includes(wanted)) return name;
    } catch {
      /* kaputtes Produkt - übergehen */
    }
  }
  return wanted;
}
/** @type {Record<string, string>} */
const DEFAULTS = {
  name: 'modulstack.app',
  description: 'modulstack.app - Module für Vertrieb, Schulung und Betrieb.',
  icon: 'icon.png',
  icon_dark: 'icon.png',
  logo_light: 'logo-light.png',
  logo_dark: 'logo-dark.png',
  favicon: 'favicon.png',
  apple_touch_icon: 'apple-touch-icon.png',
  icon_192: 'icon-192.png',
  icon_512: 'icon-512.png'
};
const FILES = ['icon', 'icon_dark', 'logo_light', 'logo_dark', 'favicon', 'apple_touch_icon', 'icon_192', 'icon_512'];
/** Was die Seite unter festen Adressen erwartet (`src/app.html`, Manifest). */
/** @type {Record<string, string>} */
const SERVED = { favicon: 'favicon.png', apple_touch_icon: 'apple-touch-icon.png', icon_192: 'icon-192.png', icon_512: 'icon-512.png' };

/** Die Rechtstexte, die ein Produkt unter `legal` nennen kann - wie `LEGAL_TEXTS` in `registry/activation.py`. */
export const LEGAL_TEXTS = ['terms', 'trademarks', 'commercial'];

/**
 * @param {string} [root]
 * @returns {Record<string, string>}
 */
export function readBrand(root = process.cwd()) {
  const product = productFolder(root);
  const productDir = resolve(root, 'products', product);
  const defaultsDir = resolve(root, 'core', 'frontend', 'design', 'brand', 'default');
  /** @type {Record<string, string>} */
  let declared = {};
  /** @type {Record<string, unknown>} */
  let oidc = {};
  /** @type {Record<string, unknown>} */
  let legal = {};
  try {
    const product = JSON.parse(readFileSync(join(productDir, 'product.json'), 'utf8'));
    declared = product.brand || {};
    oidc = product.oidc || {};
    legal = product.legal || {};
  } catch {
    declared = {};
  }
  /** @type {Record<string, string>} */
  const brand = { name: declared.name || DEFAULTS.name, description: declared.description || DEFAULTS.description };
  // Der Name des Anmeldedienstes (`oidc.name`, etwa „Libre Workspace“) - `{oidc}` in den Texten.
  if (oidc.name !== undefined && (typeof oidc.name !== 'string' || oidc.name.length > 40)) {
    throw new Error('Produkt: oidc.name muss ein Name mit höchstens 40 Zeichen sein');
  }
  brand.oidc = typeof oidc.name === 'string' ? oidc.name : '';
  // Wo der Quellcode steht (AGPL § 13): `legal.source_url` des Produkts, sonst die Webseite des Core.
  if (legal.source_url !== undefined && !(typeof legal.source_url === 'string' && legal.source_url.startsWith('https://'))) {
    throw new Error('Produkt: legal.source_url muss mit https:// beginnen');
  }
  let coreHome = 'https://modulstack.app';
  try {
    coreHome = JSON.parse(readFileSync(resolve(root, 'core', 'core.json'), 'utf8')).homepage || coreHome;
  } catch {
    /* Vorgabe bleibt */
  }
  brand.source = typeof legal.source_url === 'string' ? legal.source_url : coreHome;
  // Welche Rechtstexte das Produkt mitbringt (`legal.terms`, `.trademarks`, `.commercial`) - die Lizenzseite
  // zeigt nur diese; ohne Markenrichtlinie (Starter, die Kopie des Core) auch keinen Punkt zur Marke.
  brand.legal = LEGAL_TEXTS.filter((key) => typeof legal[key] === 'string').join(',');
  for (const key of ['color', 'color_dark']) {
    if (declared[key] === undefined) continue;
    // Landet in einem style-Attribut von `app.html` - nur eine Hex-Farbe, nichts sonst.
    if (!/^#[0-9a-fA-F]{6}$/.test(declared[key])) throw new Error(`Marke: ${key} muss eine Farbe wie #0077ED sein`);
    brand[key] = declared[key];
  }
  for (const key of FILES) {
    const own = declared[key] ? resolve(productDir, declared[key]) : null;
    // Eine Datei, die das Produkt nennt, aber fehlt, ist ein Fehler - lieber laut als ein falsches Logo.
    if (own && !existsSync(own)) throw new Error(`Marke: ${declared[key]} fehlt in products/${product}/`);
    brand[key] = own || join(defaultsDir, DEFAULTS[key]);
  }
  return brand;
}

/**
 * Die Markenfarbe fuer `<html style="…">`. Ohne Farbe leer - dann gelten die Werte aus `app.css`.
 * Ohne eigene dunkle Farbe wird die helle fuer den dunklen Modus aufgehellt.
 *
 * @param {Record<string, string>} brand
 */
export function brandStyle(brand) {
  if (!brand.color) return '';
  const dark = brand.color_dark || `color-mix(in oklch, ${brand.color} 70%, white)`;
  return `--brand: ${readableBrand(brand.color)}; --brand-dark: ${dark}`;
}

/** Relative Helligkeit nach WCAG 2.x einer Farbe `#rrggbb`. */
export function luminance(/** @type {string} */ hex) {
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255).map((c) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

/** Kontrast zwischen zwei Farben `#rrggbb` (1 bis 21). */
export function contrast(/** @type {string} */ a, /** @type {string} */ b) {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
}

/**
 * Die Markenfarbe so, dass weiße Schrift darauf und sie als Schrift auf Karten lesbar ist (WCAG AA,
 * 4.5 : 1, mit etwas Luft für fast weiße Flächen). Eine hellere Farbe wird schrittweise abgedunkelt,
 * der Farbton bleibt; eine helle Marke, die ohnehin dunkle Schrift bekäme, bleibt, wie sie ist
 * (Barrierefreiheit, Core 1.3.8 - `#0077ED` hatte mit Weiß 4.3).
 */
export function readableBrand(/** @type {string} */ hex, target = 4.75) {
  if (!/^#[0-9a-fA-F]{6}$/.test(hex) || contrast(hex, '#ffffff') >= target || luminance(hex) > 0.4) return hex;
  const channels = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16));
  for (let factor = 0.98; factor > 0.3; factor -= 0.02) {
    const out = '#' + channels.map((c) => Math.round(c * factor).toString(16).padStart(2, '0')).join('');
    if (contrast(out, '#ffffff') >= target) return out;
  }
  return hex;
}

/** @param {Record<string, string>} brand */
export function manifest(brand) {
  return JSON.stringify(
    {
      name: brand.name,
      short_name: brand.name,
      description: brand.description,
      lang: 'de',
      start_url: '/dashboard',
      scope: '/',
      display: 'standalone',
      background_color: '#f4f4f4',
      theme_color: '#f4f4f4',
      icons: [
        { src: `/icon-192.png?v=${process.env.PUBLIC_BRAND_VERSION || ''}`, sizes: '192x192', type: 'image/png', purpose: 'any' },
        { src: `/icon-512.png?v=${process.env.PUBLIC_BRAND_VERSION || ''}`, sizes: '512x512', type: 'image/png', purpose: 'any' }
      ]
    },
    null,
    2
  );
}

const VIRTUAL = 'virtual:brand';

/** @returns {import('vite').Plugin} */
export function brandPlugin() {
  const brand = readBrand();
  // Fuer `%sveltekit.env.PUBLIC_BRAND_NAME%` in `src/app.html` - vor SvelteKit gesetzt.
  process.env.PUBLIC_BRAND_NAME = brand.name;
  process.env.PUBLIC_BRAND_STYLE = brandStyle(brand);
  // Browser halten Favicons hartnaeckig fest. Die Pruefsumme der Symbole haengt als
  // `?v=` an ihren Adressen: neues Bild, neue Adresse (`%sveltekit.env.PUBLIC_BRAND_VERSION%`).
  const hash = createHash('sha256');
  for (const key of Object.keys(SERVED)) hash.update(readFileSync(brand[key]));
  hash.update(brand.name);
  hash.update(brand.oidc);
  hash.update(brand.source);
  hash.update(brand.legal);
  process.env.PUBLIC_BRAND_VERSION = hash.digest('hex').slice(0, 10);

  return {
    name: 'modulstack-brand',
    resolveId(id) {
      return id === VIRTUAL ? '\0' + VIRTUAL : null;
    },
    load(id) {
      if (id !== '\0' + VIRTUAL) return null;
      return [
        `import icon from ${JSON.stringify(brand.icon)};`,
        `import iconDark from ${JSON.stringify(brand.icon_dark)};`,
        `import logoLight from ${JSON.stringify(brand.logo_light)};`,
        `import logoDark from ${JSON.stringify(brand.logo_dark)};`,
        `export default { name: ${JSON.stringify(brand.name)}, oidc: ${JSON.stringify(brand.oidc)}, source: ${JSON.stringify(brand.source)}, legal: ${JSON.stringify(brand.legal ? brand.legal.split(',') : [])}, icon, iconDark, logoLight, logoDark };`
      ].join('\n');
    },
    configureServer(server) {
      // Name und Logo stehen im Produkt - aendert es sich, faengt der Server neu an. Die Designs darin
      // (`designs/`) nicht: dort laedt Vite neu, `design.mjs` startet nur bei `design.json` neu.
      const product = resolve(process.cwd(), 'products', productFolder(process.cwd()));
      const designs = join(product, 'designs');
      server.watcher.add(product);
      server.watcher.on('change', (file) => {
        if (file.startsWith(product) && !file.startsWith(designs)) void server.restart();
      });
      server.middlewares.use((req, res, next) => {
        const path = (req.url || '').split('?')[0];
        if (path === '/manifest.webmanifest') {
          res.setHeader('Content-Type', 'application/manifest+json');
          res.setHeader('Cache-Control', 'no-cache');
          res.end(manifest(brand));
          return;
        }
        const key = Object.keys(SERVED).find((k) => `/${SERVED[k]}` === path);
        if (!key) return next();
        res.setHeader('Content-Type', 'image/png');
        res.setHeader('Cache-Control', 'no-cache');
        res.end(readFileSync(brand[key]));
      });
    },
    generateBundle() {
      // Nur in den Bau fuer den Browser, nicht in den des Servers.
      if (this.environment && this.environment.config.consumer !== 'client') return;
      this.emitFile({ type: 'asset', fileName: 'manifest.webmanifest', source: manifest(brand) });
      for (const [key, fileName] of Object.entries(SERVED)) {
        this.emitFile({ type: 'asset', fileName, source: readFileSync(brand[key]) });
      }
    }
  };
}
