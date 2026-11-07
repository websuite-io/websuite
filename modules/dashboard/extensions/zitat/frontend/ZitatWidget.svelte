<!-- Zitat des Tages - von der Erweiterung `dashboard.zitat`, echte Daten aus ihrem Endpunkt. -->
<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { onMount } from 'svelte';
  import type { WidgetProps } from '#core/shell/widgets.ts';
  import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';

  let { size }: WidgetProps = $props();
  let zitat = $state<{ text: string; author: string } | null>(null);
  let error = $state('');

  onMount(async () => {
    const response = await apiFetch('/api/dashboard/zitat/heute');
    const parsed = await readJson<{ text: string; author: string }>(response);
    if (response.ok && parsed) zitat = parsed;
    else error = failureMessage(response, parsed);
  });
</script>

{#if error}
  <p class="text-sm text-muted-foreground">{error}</p>
{:else if zitat}
  <figure class="flex h-full flex-col justify-center gap-2">
    <blockquote class="font-serif leading-snug {size.w >= 6 ? 'text-lg' : 'text-base'}">„{zitat.text}“</blockquote>
    <figcaption class="text-xs text-muted-foreground">— {zitat.author}</figcaption>
  </figure>
{:else}
  <p class="text-sm text-muted-foreground">{t('dashboard.zitat.loading')}</p>
{/if}
