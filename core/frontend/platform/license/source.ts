import { BRAND } from '#core/design/brand/brand.ts';

/**
 * Wo der Quellcode steht - verlinkt im Fuss jeder Seite und unter Einstellungen →
 * Lizenzen. Die AGPL (§ 13) verlangt, dass Nutzer über das Netz an den Quellcode
 * kommen; der Link ist der Weg dorthin.
 *
 * Aus dem Produkt (`legal.source_url` in `product.json`, WebSuite: die Organisation auf GitHub),
 * sonst die Webseite des Core. Geplant (Core 1.1, „Offener Quellcode, sicher betrieben“): auf die
 * laufende Fassung zeigen und vom Betreiber änderbar.
 */
export const SOURCE_URL = BRAND.source;
