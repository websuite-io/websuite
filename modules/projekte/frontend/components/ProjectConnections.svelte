<!--
  „Verbindungen“ in der Seitenleiste eines Projekts: alles, was zum Projekt gehört, direkt anklickbar. Selbst
  bringt das Modul den Kunden (Organisation im CRM) und seinen Nextcloud-Ordner (über `crm.nextcloud`, sonst
  nichts); den Rest tragen Erweiterungen über den Platz `projekte.project.links` bei - Tickets, Bausteine,
  Produkt, Deck-Board … - je als `LinkSection` (`public/index.ts`). Aus heißt aus: eine abgeschaltete
  Erweiterung fehlt hier. Gibt es gar nichts, bleibt die Karte weg (`has-[[data-link]]`).
-->
<script lang="ts">
  import { Building2, ExternalLink, FolderOpen } from '@lucide/svelte';
  import { safeHref } from '#core/design/safeHref.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import Contributions from '#core/shell/Contributions.svelte';
  import LinkSection from './LinkSection.svelte';
  import { loadProjectFolder } from '../lib/api';
  import type { Project } from '../types';

  let { project, onchange }: { project: Project; onchange: () => void } = $props();

  let folder = $state<{ path: string; url: string } | null>(null);

  $effect(() => {
    const id = project.id;
    const organization = project.organization_id;
    folder = null;
    if (!organization) return;
    loadProjectFolder(id)
      .then((found) => {
        if (id === project.id) folder = found.folder;
      })
      .catch(() => (folder = null));
  });

  let folderUrl = $derived(safeHref(folder?.url));
  const linkClass = 'min-w-0 truncate hover:underline';
</script>

<div class="hidden space-y-4 rounded-lg border bg-card p-4 sm:p-5 has-[[data-link]]:block" data-connections>
  <h2 class="text-sm font-medium">{t('projekte.links.title')}</h2>
  {#if project.organization_id}
    <LinkSection title={t('projekte.links.customer')} icon={Building2}>
      <a href="/crm/organisation/{project.organization_id}" class="{linkClass} block text-sm">{project.organization_name}</a>
    </LinkSection>
  {/if}
  {#if folder && folderUrl}
    <LinkSection title={t('projekte.links.folder')} icon={FolderOpen}>
      <a href={folderUrl} target="_blank" rel="noopener noreferrer" class="flex min-w-0 items-center gap-1 text-sm hover:underline" title={folder.path}>
        <span class="truncate">{folder.path}</span><ExternalLink size={14} class="shrink-0 text-muted-foreground" />
      </a>
    </LinkSection>
  {/if}
  <Contributions name="projekte.project.links" props={{ projectId: project.id, organizationId: project.organization_id, project, onchange }} />
</div>
