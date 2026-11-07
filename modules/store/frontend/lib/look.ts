import type { StoreItem, StoreKind } from '#core/shell/store.ts';
import { t } from '#core/i18n/i18n.svelte.ts';
import { BRAND } from '#core/design/brand/brand.ts';
import { safeHref } from '#core/design/safeHref.ts';

/**
 * Wie eine Art aussieht - eine Diagrammfarbe des Designs je Art. So bleibt der
 * Store in Hell und Dunkel und bei jeder Akzentfarbe stimmig.
 */
export const TONE: Record<StoreKind, string> = {
  module: 'var(--chart-1)',
  extension: 'var(--chart-5)',
  'server-app': 'var(--chart-2)'
};

/** Was der Knopf einer Karte sagt. */
export function actionLabel(item: StoreItem): string {
  switch (item.state) {
    case 'available':
      return item.bundled ? t('store.action.setup') : t('store.action.install');
    case 'update':
      return t('store.action.update');
    case 'busy':
      return t('store.action.busy');
    case 'blocked':
      return t('store.action.blocked');
    default:
      return t('store.action.installed');
  }
}

/** Woher ein Eintrag kommt, in einem Satz: „In WebSuite enthalten“, „Community · github.com/…“. */
export function originLabel(item: StoreItem): string {
  if (item.bundled) return t('store.origin.bundled', { brand: BRAND.name });
  const origin = item.origin;
  if (!origin) return '';
  switch (origin.kind) {
    case 'upload':
      return t('store.origin.upload');
    case 'env':
      return t('store.origin.operator');
    case 'catalog':
    case 'git':
      return t('store.origin.source', { source: origin.label || origin.url || '' });
    default:
      return t('store.origin.unknown');
  }
}

/**
 * Die Links eines Eintrags - aus fremden Daten (Katalog, Repository), also nur über `safeHref`:
 * `javascript:` und Co. werden zu keinem Link.
 */
export function itemLinks(item: StoreItem): { homepage?: string; origin?: string } {
  return { homepage: safeHref(item.homepage), origin: item.bundled ? undefined : safeHref(item.origin?.url) };
}
