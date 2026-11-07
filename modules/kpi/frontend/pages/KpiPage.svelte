<script lang="ts">
  import { onMount } from 'svelte';
  import { goto } from '$app/navigation';
  import { ChartColumn, Plus } from '@lucide/svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import PageShell from '#core/shell/PageShell.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { insights } from '../insights.svelte';
  import TemplatePicker from '../components/TemplatePicker.svelte';

  /** Der Einstieg: die erste gespeicherte Auswertung - oder, ohne eine, der Weg zur ersten. */
  onMount(async () => {
    await insights.refresh();
    if (insights.all.length) void goto(`/kpi/${insights.all[0].id}`, { replace: true });
  });
</script>

<PageShell>
  {#if !insights.loaded}
    <Skeleton class="h-40 w-full" />
  {:else if !insights.all.length}
    <div class="flex flex-col items-start gap-4 rounded-lg border border-dashed bg-card p-4 sm:p-5">
      <ChartColumn class="size-6 text-muted-foreground" />
      <div class="space-y-1">
        <h1 class="text-lg font-semibold tracking-tight">{t('kpi.empty.title')}</h1>
        <p class="text-sm text-muted-foreground">{t('kpi.empty.text')}</p>
      </div>
      <Button href="/kpi/neu"><Plus size={16} class="mr-1" />{t('kpi.nav.new')}</Button>
      <TemplatePicker onpick={(template) => goto(`/kpi/neu?vorlage=${encodeURIComponent(template.id)}`)} />
    </div>
  {/if}
</PageShell>
