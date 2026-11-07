import { modules } from '#core/shell/registry.svelte.ts';
import { de, en } from './messages';

/**
 * Produkte an Projekten - eine Erweiterung der Projekte: beim Anlegen eines Projekts ein Produkt
 * aus den Leistungen wählen (Platz `projekte.project.product`). Seine Nummer steht dann in der
 * Projektnummer; an einer Vorlage (`projekte.template.product`) macht es die Vorlage zum Vorschlag für
 * dieses Produkt. Braucht das Modul Leistungen (`depends_on` in `extension.json`).
 */
export function register(): void {
  modules.register({
    id: 'projekte.leistungen',
    label: 'Produkte an Projekten',
    description: 'projekte.leistungen.description',
    icon: 'Package',
    href: '',
    order: 101,
    kind: 'system',
    extends: 'projekte',
    builtin: true,
    contributions: {
      'projekte.project.product': () => import('./ProjectProduct.svelte'),
      // Das Produkt unter „Verbindungen“ auf der Projektseite.
      'projekte.project.links': () => import('./ProjectProductLink.svelte'),
      // Projekt 0.9: das Produkt einer Vorlage - für den Vorschlag beim Anlegen eines Projekts.
      'projekte.template.product': () => import('./ProjectProduct.svelte')
    },
    messages: { de, en }
  });
}
