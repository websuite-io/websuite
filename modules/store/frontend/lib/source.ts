import { goto } from '$app/navigation';
import { uninstallModule } from '#core/api/modules.ts';
import { modules } from '#core/shell/registry.svelte.ts';
import { iconName } from '#core/shell/registry.ts';
import { inLanguage, t } from '#core/i18n/i18n.svelte.ts';
import type { StoreItem, StoreSource } from '#core/shell/store.ts';
import { installFromCatalog, loadCatalog, setupBuiltin } from './api';

/**
 * Die Quelle der Module: die der WebSuite („In WebSuite enthalten“ - kommen mit ihrem Update, hier
 * nur Ein/Aus und Einrichten) und die aus Community-Quellen (Katalog, Git, hochgeladen), dazu alles,
 * was installiert ist. Erweiterungen kommen mit ihrem Modul und stehen in dessen Einstellungen, nicht
 * hier. Installiert und aktualisiert wird über den Installer des Core - am Ende startet die App neu.
 */
export const modulstackSource: StoreSource = {
  id: 'store.modulstack',
  label: 'store.source.modules',
  kinds: ['module'],

  async load(): Promise<StoreItem[]> {
    const catalog = await loadCatalog();
    return catalog.items.map((item) => {
      // Ein installiertes Modul, das nicht im Katalog steht, kennt sein Symbol
      // und seine Beschreibung aus der Registry.
      const registered = modules.find(item.key);
      // Name und Beschreibungen in der Sprache, die gilt (`label_en` … aus dem Katalog, Core 1.3.2).
      const summary = inLanguage(item, 'summary');
      return {
        ...item,
        bundled: Boolean(item.builtin),
        label: inLanguage(item, 'label') || item.label,
        description: inLanguage(item, 'description') || item.description,
        icon: iconName(item.icon ?? registered?.icon ?? 'Package'),
        summary: summary || (registered?.description ? t(registered.description) : '')
      };
    });
  },

  async install(item) {
    const job = item.bundled ? await setupBuiltin(item.key) : await installFromCatalog(item.key, item.origin?.source);
    return { follow: 'restart', jobId: job.id, message: t('store.job.installing', { name: item.label }) };
  },

  async update(item) {
    const job = await installFromCatalog(item.key, item.origin?.source);
    return { follow: 'restart', jobId: job.id, message: t('store.job.updating', { name: item.label }) };
  },

  async uninstall(item) {
    const job = await uninstallModule(item.key, { dropTables: false });
    return { follow: 'restart', jobId: job.id, message: t('store.job.removing', { name: item.label }) };
  },

  /**
   * Ein nicht signierter Katalog des Betreibers (installieren geht, nachts von selbst nicht) und
   * Quellen, die sich nicht laden ließen - je ein Satz.
   */
  async notice() {
    const catalog = await loadCatalog();
    const lines = [...(catalog.operator && !catalog.signed ? [t('store.catalog.unsigned')] : []), ...(catalog.problems ?? [])];
    return lines.length ? lines.join('\n') : null;
  },

  open(item) {
    const entry = modules.find(item.key);
    if (entry?.href) void goto(entry.href);
  }
};
