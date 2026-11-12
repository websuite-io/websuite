import brand from 'virtual:brand';

/**
 * Die Marke, wie das Produkt sie festlegt - Name und Logos (`core/tools/brand.mjs`).
 *
 * Die Oberfläche nennt nie „modulstack.app“ oder „WebSuite“ fest, sondern `BRAND.name`;
 * in Texten steht `{brand}`, das `t()` von selbst einsetzt. „modulstack.app“ bleibt nur,
 * wo der Core gemeint ist (Einstellungen → Über, „Core: modulstack.app 1.0.2“) und im
 * geschützten Lizenzhinweis.
 */
/**
 * `oidc`: der Name des Anmeldedienstes aus `product.json` (`oidc.name`), leer ohne Angabe.
 * `source`: wo der Quellcode steht (`legal.source_url`, sonst die Webseite des Core).
 * `legal`: welche Rechtstexte das Produkt nennt (`terms`, `trademarks`, `commercial`), leer ohne Angabe.
 */
export const BRAND: { name: string; oidc: string; source: string; legal: string[]; icon: string; iconDark: string; logoLight: string; logoDark: string } = brand;

/** Der Name des Core - bleibt, egal wie das Produkt heisst. */
export const CORE_NAME = 'modulstack.app';
