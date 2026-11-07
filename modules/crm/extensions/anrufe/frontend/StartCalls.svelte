<script lang="ts">
  import { PhoneCall } from '@lucide/svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';

  /** „Anrufe starten“ über der Lead-Liste - telefoniert wird genau diese Liste, Filter und Suche gehen mit. */
  let { search = '' }: { search?: string } = $props();
</script>

<Button href="/crm/anrufen{search}"><PhoneCall size={16} class="mr-1" />{t('crm.anrufe.queue.start')}</Button>
