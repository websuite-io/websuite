<!--
  Beitrag zum Formular einer Leistung (Platz `leistungen.service.project`): das Projekt der Leistung
  aus den Projekten der Organisation, oder keines. Die Wahl geht nach `values.project_id`; das
  Formular speichert sie. Die Projekte kennen nur den Platz und seine Props, nicht das Modul
  Leistungen. Hat die Organisation keine Projekte (und ist keines gewählt), erscheint nichts.
  Mit `mode="card"` (die Seite einer Leistung) nur zum Lesen: eine Karte mit dem Projekt als Link,
  ohne Projekt nichts.
-->
<script lang="ts">
  import { formatNumber } from '#core/design/numbers.ts';
  import RecordNumber from '#core/design/RecordNumber.svelte';
  import { Label } from '#core/design/ui/label/index.ts';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import StatusBadge from './StatusBadge.svelte';
  import { loadOrganizationProjects } from '../lib/api';
  import type { Project } from '../types';

  let {
    organizationId,
    values,
    mode = 'form'
  }: { organizationId: string; values: { project_id: string }; mode?: 'form' | 'card' } = $props();

  let projects = $state<Project[] | null>(null);

  $effect(() => {
    const id = organizationId;
    if (!id) return;
    loadOrganizationProjects(id)
      .then((rows) => {
        if (id === organizationId) projects = rows;
      })
      .catch(() => (projects = null));
  });

  /** Eine Kennung, die unter den Projekten der Organisation nicht (mehr) steht - sie bleibt wählbar. */
  const unknown = $derived(!!values.project_id && !!projects && !projects.some((p) => p.id === values.project_id));
  const chosen = $derived(projects?.find((p) => p.id === values.project_id) ?? null);
</script>

{#if mode === 'card'}
  {#if projects && values.project_id}
    <section class="space-y-4 rounded-lg border bg-card p-4 sm:p-5">
      <h3 class="inline-flex items-center gap-1.5 text-sm font-medium">{t('projekte.service.project')}<InfoHint text={t('projekte.service.projectHint')} /></h3>
      {#if chosen}
        <div class="flex items-center justify-between gap-2 text-sm">
          <div class="min-w-0">
            <a href="/projekte/projekt/{chosen.id}" class="block truncate font-medium hover:underline">{chosen.name}</a>
            <div class="text-xs"><RecordNumber value={chosen.display_id} /></div>
          </div>
          <StatusBadge status={chosen.status} />
        </div>
      {:else}
        <p class="text-sm text-muted-foreground">{t('projekte.service.unknown')}</p>
      {/if}
    </section>
  {/if}
{:else if projects && (projects.length || values.project_id)}
  <div class="space-y-1.5">
    <Label for="service-project" class="flex items-center gap-1">{t('projekte.service.project')}<InfoHint text={t('projekte.service.projectHint')} /></Label>
    <select
      id="service-project"
      class="h-9 w-full rounded-md border border-input bg-background px-3 text-sm"
      value={values.project_id}
      onchange={(event) => (values.project_id = event.currentTarget.value)}
    >
      <option value="">{t('projekte.service.none')}</option>
      {#if unknown}<option value={values.project_id}>{t('projekte.service.unknown')}</option>{/if}
      {#each projects as project (project.id)}
        <!-- Die Kennung hinten, klein geht in einer Auswahl nicht. -->
        <option value={project.id}>{project.name} · {formatNumber(project.display_id)}</option>
      {/each}
    </select>
  </div>
{/if}
