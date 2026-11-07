<!-- Wie viele Anliegen Neues haben - neben der Überschrift. Ohne Ungelesene nichts. -->
<script lang="ts">
  import Hint from '#core/design/Hint.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';

  let { count }: { count: number } = $props();
</script>

{#if count}
  <Hint text={t('kundenportal.portal.unreadCount', { count })}>
    <span class="inline-flex min-w-5 items-center justify-center rounded-full bg-primary px-1.5 text-xs font-medium text-primary-foreground">{count}</span>
  </Hint>
{/if}
