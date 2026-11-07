<script lang="ts">
  import { onMount } from 'svelte';
  import PageShell from '#core/shell/PageShell.svelte';
  import Contributions from '#core/shell/Contributions.svelte';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import ServiceList from './ServiceList.svelte';
  import type { ServiceProject } from './groups';
  import { assignedInvoices, loadPortalServices, type PortalService } from './services';

  /**
   * Alle Leistungen nach Projekten, auch Projekte ohne Leistung - die Übersicht zeigt nur, was gerade
   * zählt. Darunter der Platz für Rechnungen, die zu keiner Leistung gehören
   * (`kundenportal.leistungen.unassigned`, Props `assigned`), damit keine verschwindet.
   */
  let data = $state<{ services: PortalService[]; projects: ServiceProject[] } | null>(null);

  onMount(async () => {
    data = await loadPortalServices().catch(() => ({ services: [], projects: [] }));
  });
</script>

<PageShell>
  <div class="space-y-8">
    <h1 class="text-2xl font-bold tracking-tight">{t('kundenportal.leistungen.title')}</h1>
    {#if data === null}
      <Skeleton class="h-16 w-full" />
    {:else}
      <ServiceList services={data.services} projects={data.projects} />
      <Contributions name="kundenportal.leistungen.unassigned" props={{ assigned: assignedInvoices(data.services) }} />
    {/if}
  </div>
</PageShell>
