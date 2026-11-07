<!--
  Die Wahl des Projekts bei einem neuen Anliegen (Platz `kundenportal.portal.newRequest`). Sie
  schreibt in `values.project_id`; das Portal schickt `values` mit, und der Server hängt das
  Anliegen an das Projekt (`on_customer_ticket_created`). Gibt es genau ein laufendes Projekt, ist
  es vorgewählt.
-->
<script lang="ts">
  import { onMount } from 'svelte';
  import { Label } from '#core/design/ui/label/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { isOpen, loadProjects, type PortalProject } from './projects';

  let { values }: { values: Record<string, string> } = $props();

  let open = $state<PortalProject[]>([]);

  onMount(async () => {
    open = (await loadProjects().catch(() => [])).filter(isOpen);
    if (open.length === 1 && !values.project_id) values.project_id = open[0].id;
  });
</script>

{#if open.length}
  <div class="space-y-1.5">
    <Label for="portal-project">{t('kundenportal.project.choose')}</Label>
    <select
      id="portal-project"
      class="h-9 w-full rounded-md border border-input bg-background px-3 text-sm"
      value={values.project_id ?? ''}
      onchange={(event) => (values.project_id = event.currentTarget.value)}
    >
      <option value="">{t('kundenportal.project.noneChosen')}</option>
      {#each open as project (project.id)}
        <option value={project.id}>{project.name}</option>
      {/each}
    </select>
  </div>
{/if}
