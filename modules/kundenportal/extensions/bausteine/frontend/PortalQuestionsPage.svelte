<script lang="ts">
  import { onMount } from 'svelte';
  import PageShell from '#core/shell/PageShell.svelte';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { loadQuestionsList, type QuestionsItem } from './api';
  import QuestionsList from './QuestionsList.svelte';

  /** „Fragen für Sie“: alle freigegebenen Bausteine der Organisation - wartende zuerst. */
  let items = $state<QuestionsItem[] | null>(null);
  let failed = $state('');

  onMount(async () => {
    try {
      items = await loadQuestionsList();
    } catch (e) {
      failed = (e as Error).message;
      items = [];
    }
  });
</script>

<PageShell>
  <div class="space-y-8">
    <h1 class="text-2xl font-bold tracking-tight">{t('kundenportal.bausteine.title')}</h1>
    {#if items === null}
      <Skeleton class="h-16 w-full" />
    {:else if failed}
      <p class="text-sm text-destructive">{t('kundenportal.bausteine.notLoaded')}</p>
    {:else}
      <QuestionsList {items} />
    {/if}
  </div>
</PageShell>
