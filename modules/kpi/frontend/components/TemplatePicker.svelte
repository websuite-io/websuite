<script lang="ts">
  import { onMount } from 'svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { loadTemplates, type Template } from '../api';

  /** Die Vorlagen als Reihe von Knöpfen - `onpick` bekommt die gewählte. Ohne Vorlagen nichts. */
  let { onpick }: { onpick: (template: Template) => void } = $props();

  let templates = $state<Template[]>([]);
  onMount(async () => (templates = await loadTemplates().catch(() => [])));
</script>

{#if templates.length}
  <div class="space-y-2">
    <div class="flex items-center gap-1.5">
      <span class="text-sm font-medium">{t('kpi.templates.title')}</span>
      <InfoHint text={t('kpi.templates.hint')} />
    </div>
    <div class="flex flex-wrap gap-2">
      {#each templates as template (template.id)}
        <Button variant="outline" size="sm" onclick={() => onpick(template)}>{t(template.name_key)}</Button>
      {/each}
    </div>
  </div>
{/if}
