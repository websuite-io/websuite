<!--
  Was die eigene Organisation gekauft hat (Erweiterung `kundenportal.leistungen`), nach Projekten
  (gewünscht am 25.10.2026) - zwei Arten:

  - mit `limit` auf der Übersicht (Platz `kundenportal.portal.top`): nur laufende Leistungen und nur
    Gruppen, die gerade zählen, höchstens `limit`, mit „Alle anzeigen“ zur Seite
    `/kundenportal/leistungen`; ohne solche erscheint nichts
  - ohne `limit` auf der Seite „Leistungen“: alle - die Seite reicht sie herein (`services`,
    `projects`), weil sie sie auch für die Rechnungen ohne Leistung braucht

  Je Projekt eine Gruppe: oben der Kopf (Name, Nummer, Stand, Fortschritt), der zur Projektseite
  `/kundenportal/projekt/<id>` führt - die gehört der Erweiterung `kundenportal.projekte`; ist die aus,
  ist der Kopf kein Link. Darunter die Leistungen als Kacheln, jede zu ihrer Seite
  (`/kundenportal/leistungen/<id>`). Leistungen ohne Projekt zuletzt unter „Ohne Projekt“. Die Gruppe
  selbst ist keine Karte - nur Kopf und Kacheln.
-->
<script lang="ts">
  import RecordNumber from '#core/design/RecordNumber.svelte';
  import { onMount } from 'svelte';
  import { Badge } from '#core/design/ui/badge/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { language, t } from '#core/i18n/i18n.svelte.ts';
  import { modules } from '#core/shell/registry.svelte.ts';
  import { ChevronRight } from '@lucide/svelte';
  import { PortalSection } from '#modules/kundenportal/public/index.ts';
  import { groupByProject, overviewGroups, progress, type ServiceGroup, type ServiceProject } from './groups';
  import { billingKey, loadPortalServices, money, projectStatus, serviceStatus, type PortalService } from './services';

  let {
    limit,
    services: given,
    projects: givenProjects
  }: { limit?: number; services?: PortalService[]; projects?: ServiceProject[] } = $props();

  let fetched = $state<{ services: PortalService[]; projects: ServiceProject[] }>({ services: [], projects: [] });
  let loaded = $state(false);

  onMount(async () => {
    if (given === undefined) fetched = await loadPortalServices().catch(() => ({ services: [], projects: [] }));
    loaded = true;
  });

  const services = $derived(given ?? fetched.services);
  const projects = $derived(givenProjects ?? fetched.projects);

  const all = $derived(groupByProject(services, projects));
  const overview = $derived(limit === undefined ? null : overviewGroups(services, projects, limit));
  const shown = $derived(overview?.groups ?? all);

  /** Ohne die Erweiterung „Projekte im Portal“ gibt es die Projektseite nicht. */
  const projectPages = $derived(modules.isAvailable('kundenportal.projekte'));
  /** Auf der Seite sind die Gruppen Abschnitte, auf der Übersicht stehen sie in einem. */
  const headClass = $derived(limit === undefined ? 'text-lg font-semibold tracking-tight' : 'text-sm font-medium');
</script>

{#snippet head(project: ServiceProject)}
  {@const status = projectStatus(project.status)}
  {@const share = progress(project)}
  <span class="min-w-0 flex-1">
    <span class="flex flex-wrap items-baseline gap-x-2">
      <svelte:element this={limit === undefined ? 'h2' : 'h3'} class="min-w-0 {headClass}">{project.name}</svelte:element>
      <RecordNumber value={project.number} copy={false} class="text-xs" />
    </span>
    <span class="mt-1 flex flex-wrap items-center gap-2">
      <Badge variant={status.variant}>{t(status.key)}</Badge>
      {#if share !== null}
        <span class="h-1.5 w-24 overflow-hidden rounded-full bg-muted">
          <span class="block h-full rounded-full bg-primary" style="width: {share}%"></span>
        </span>
        <span class="text-xs text-muted-foreground tabular-nums">{share} %</span>
      {/if}
    </span>
  </span>
{/snippet}

{#snippet group(entry: ServiceGroup<PortalService>)}
  <section class="space-y-3">
    {#if entry.project && projectPages}
      <a
        href="/kundenportal/projekt/{entry.project.id}"
        class="flex items-center gap-3 rounded-md transition-colors hover:text-primary focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
      >
        {@render head(entry.project)}
        <ChevronRight size={16} class="shrink-0 text-muted-foreground" />
      </a>
    {:else if entry.project}
      <div class="flex items-center gap-3">{@render head(entry.project)}</div>
    {:else}
      <svelte:element this={limit === undefined ? 'h2' : 'h3'} class={headClass}>{t('kundenportal.leistungen.noProject')}</svelte:element>
    {/if}
    {#if entry.services.length}
      <ul class="grid gap-3 sm:grid-cols-2">
        {#each entry.services as service (service.id)}
          {@const status = serviceStatus(service.status)}
          <li>
            <a
              href="/kundenportal/leistungen/{service.id}"
              class="flex h-full flex-col gap-2 rounded-lg border bg-card p-4 transition-colors hover:bg-muted/40 sm:p-5"
            >
              <span class="flex items-start justify-between gap-2">
                <span class="line-clamp-2 text-sm font-medium">{service.title}</span>
                <Badge variant={status.variant}>{t(status.key)}</Badge>
              </span>
              <span class="text-sm text-muted-foreground tabular-nums">
                {t(billingKey(service), { amount: money(service.price_net, language.locale), count: service.installments ?? 0 })}
              </span>
            </a>
          </li>
        {/each}
      </ul>
    {/if}
  </section>
{/snippet}

{#if limit === undefined}
  {#if !loaded}
    <Skeleton class="h-16 w-full" />
  {:else if shown.length}
    <div class="space-y-8">
      {#each shown as entry (entry.project?.id ?? '')}{@render group(entry)}{/each}
    </div>
  {:else}
    <div class="rounded-lg border border-dashed bg-card p-4 text-sm text-muted-foreground sm:p-5">{t('kundenportal.leistungen.empty')}</div>
  {/if}
{:else if shown.length}
  <PortalSection title={t('kundenportal.leistungen.title')} href={overview?.more ? '/kundenportal/leistungen' : undefined}>
    <div class="space-y-4">
      {#each shown as entry (entry.project?.id ?? '')}{@render group(entry)}{/each}
    </div>
  </PortalSection>
{/if}
