<!--
  Auf der Übersicht des Portals (Platz `kundenportal.portal.top`): die Fragen, die auf den Kunden warten -
  höchstens `limit`, mit „Alle anzeigen“ zur Seite „Fragen für Sie“. Wartet nichts, erscheint nichts.
-->
<script lang="ts">
  import { onMount } from 'svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { PortalSection } from '#modules/kundenportal/public/index.ts';
  import { loadQuestionsList, type QuestionsItem } from './api';
  import QuestionsList from './QuestionsList.svelte';

  let { limit = 3 }: { limit?: number } = $props();

  let items = $state<QuestionsItem[]>([]);

  onMount(async () => {
    items = await loadQuestionsList().catch(() => []);
  });

  const waiting = $derived(items.filter((item) => item.state === 'waiting'));
</script>

{#if waiting.length}
  <PortalSection title={t('kundenportal.bausteine.title')} href={items.length > Math.min(limit, waiting.length) ? '/kundenportal/fragen' : undefined}>
    <QuestionsList items={waiting.slice(0, limit)} />
  </PortalSection>
{/if}
