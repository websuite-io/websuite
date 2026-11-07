import { BadgeEuro, Briefcase, FileCode, Pencil, Scale, ShieldOff, Signature } from '@lucide/svelte';

/**
 * Die Kurzfassung der Lizenz - welche Punkte, in welcher Reihenfolge, mit
 * welchem Symbol. Überschrift und Text kommen aus `license.points.<id>.*` in
 * `core/frontend/i18n/messages/license.ts`.
 */
export const LICENSE_POINTS = [
  { id: 'license', icon: Scale },
  { id: 'modify', icon: Pencil },
  { id: 'commercial', icon: Briefcase },
  { id: 'hosting', icon: FileCode },
  { id: 'brand', icon: BadgeEuro },
  { id: 'notices', icon: Signature },
  { id: 'warranty', icon: ShieldOff }
] as const;

/** Die Volltexte - aus dem Repository (`LICENSE`, `COPYRIGHT.md`, `licenses/`), keine zweite Kopie. */
export const LICENSE_TEXTS = ['agpl', 'terms', 'trademarks', 'commercial', 'copyright'] as const;

/** Die Beschriftung je Volltext - ein Schlüssel für `t()`. */
export const LICENSE_TEXT_LABELS: Record<(typeof LICENSE_TEXTS)[number], string> = {
  agpl: 'license.full.agpl',
  terms: 'license.full.terms',
  trademarks: 'license.full.trademarks',
  commercial: 'license.full.commercial',
  copyright: 'license.full.copyright'
};
export type LicenseText = (typeof LICENSE_TEXTS)[number];
