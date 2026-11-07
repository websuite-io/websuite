import { modules } from '#core/shell/registry.svelte.ts';
import { de, en } from './messages';
import { assetGroups } from './nav';

/**
 * Bausteine - eine Erweiterung der Projekte (Projekt 1.0): was zum Kunden gehört und worauf Projekte
 * aufbauen. Sie trägt bei: die Seite „Bausteine“ (`/projekte/bausteine`, in der Seitenleiste über
 * `sideGroups`), die Karte an der Organisation (`crm.organization`), den Baustein an jedem Meilenstein als
 * Knopf „… ausfüllen“/„… vorhanden“ (`projekte.milestone`), die Bausteine des Projekts unter „Verbindungen“
 * (`projekte.project.links`), „+ Baustein“ im Projekt (`projekte.milestones.add`)
 * und in der Vorlage (`projekte.template.items`) und das Feld „Baustein“ an Meilensteinen einer Vorlage
 * (`projekte.template.milestone`). Sie bietet selbst den Platz `projekte.bausteine.asset` auf der Seite eines
 * Bausteins an (Props `assetId`, `questions`, `sections`) - etwa für „Im Portal freigeben“ (`kundenportal.bausteine`).
 * Ist sie aus, zeigt die Registry nichts davon.
 */
export function register(): void {
  modules.register({
    id: 'projekte.bausteine',
    label: 'projekte.bausteine.title',
    description: 'projekte.bausteine.description',
    icon: 'Box',
    href: '',
    order: 103,
    kind: 'system',
    extends: 'projekte',
    builtin: true,
    pages: ['/projekte/bausteine'],
    sideGroups: { projekte: assetGroups },
    help: { '/projekte/bausteine': 'module/projekte/hilfe/#bausteine' },
    contributions: {
      'crm.organization': () => import('./OrganizationAssets.svelte'),
      'projekte.milestone': () => import('./MilestoneAssets.svelte'),
      'projekte.project.links': () => import('./ProjectAssetLinks.svelte'),
      'projekte.milestones.add': () => import('./ProjectAddAsset.svelte'),
      'projekte.template.milestone': () => import('./TemplateMilestoneAssets.svelte'),
      'projekte.template.items': () => import('./TemplateAddAsset.svelte')
    },
    backupLabels: {
      projekte_asset_types: 'projekte.bausteine.backup.types',
      projekte_assets: 'projekte.bausteine.backup.assets',
      projekte_asset_files: 'projekte.bausteine.backup.files',
      projekte_milestone_assets: 'projekte.bausteine.backup.links'
    },
    messages: { de, en }
  });
}
