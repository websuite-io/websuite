import { defineEnvVars } from '@sveltejs/kit/env';

/**
 * Die Umgebung, die `src/app.html` liest (`%sveltekit.env.…%`). Seit SvelteKit 3 setzt die Vorlage nur
 * ein, was hier angemeldet ist - vorher blieben Titel und Markenfarbe leer.
 *
 * Gesetzt werden die Werte beim Bauen von `core/tools/brand.mjs` aus dem Produkt; `static`: sie stehen
 * fest in der gebauten Oberfläche, der Server liest zur Laufzeit nichts davon.
 */
const brand = (description: string) => ({
  public: true,
  static: true,
  description,
  schema: (value: string | undefined) => value ?? ''
});

export const variables = defineEnvVars({
  PUBLIC_BRAND_NAME: brand('Name der Marke - Titel der Seite und der installierten App'),
  PUBLIC_BRAND_VERSION: brand('Prüfsumme der Symbole, hängt als ?v= an ihren Adressen'),
  PUBLIC_BRAND_STYLE: brand('Markenfarbe als --brand/--brand-dark für <html style="…">')
});
