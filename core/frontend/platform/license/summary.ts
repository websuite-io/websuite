import { BadgeEuro, Briefcase, FileCode, Pencil, Scale, ShieldOff, Signature } from '@lucide/svelte';
import { BRAND } from '#core/design/brand/brand.ts';

/** Was das Produkt an Rechtstexten mitbringt (`legal` in `product.json`) - ohne Markenrichtlinie kein Punkt zur Marke. */
const offered = (text: string, legal: readonly string[]) => !['terms', 'trademarks', 'commercial'].includes(text) || legal.includes(text);

/**
 * Die Kurzfassung der Lizenz - welche Punkte, in welcher Reihenfolge, mit
 * welchem Symbol. Überschrift und Text kommen aus `license.points.<id>.*` in
 * `core/frontend/i18n/messages/license.ts`. Den Punkt „Marke“ gibt es nur, wenn das Produkt eine
 * Markenrichtlinie nennt (WebSuite ja, der Starter in der Kopie des Core nicht).
 */
export function licensePoints(legal: readonly string[] = BRAND.legal) {
  return ALL_POINTS.filter((point) => point.id !== 'brand' || legal.includes('trademarks'));
}

const ALL_POINTS = [
  { id: 'license', icon: Scale },
  { id: 'modify', icon: Pencil },
  { id: 'commercial', icon: Briefcase },
  { id: 'hosting', icon: FileCode },
  { id: 'brand', icon: BadgeEuro },
  { id: 'notices', icon: Signature },
  { id: 'warranty', icon: ShieldOff }
] as const;

export const LICENSE_POINTS = licensePoints();

const ALL_TEXTS = ['agpl', 'terms', 'trademarks', 'commercial', 'copyright'] as const;

/**
 * Die Volltexte - aus dem Repository (`LICENSE`, `COPYRIGHT.md`, die Dateien unter `legal` des Produkts), keine
 * zweite Kopie. Nur, was das Produkt nennt; `/api/license/text/<name>` liefert auch nur diese aus.
 */
export function licenseTexts(legal: readonly string[] = BRAND.legal): LicenseText[] {
  return ALL_TEXTS.filter((text) => offered(text, legal));
}

/** Die Beschriftung je Volltext - ein Schlüssel für `t()`. */
export const LICENSE_TEXT_LABELS: Record<LicenseText, string> = {
  agpl: 'license.full.agpl',
  terms: 'license.full.terms',
  trademarks: 'license.full.trademarks',
  commercial: 'license.full.commercial',
  copyright: 'license.full.copyright'
};
export type LicenseText = (typeof ALL_TEXTS)[number];

export const LICENSE_TEXTS = licenseTexts();
