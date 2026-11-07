<script lang="ts">
  import { Phone } from '@lucide/svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { dialLink, displayPhone } from '../lib/phone';
  import type { PhoneParts } from '../types';

  /**
   * Eine Nummer zum Anklicken. Ohne gültigen `tel:`-Link steht sie nur da -
   * eine falsch zusammengesetzte Nummer wählt man nicht aus Versehen.
   */
  let { phone, big = false }: { phone: Partial<PhoneParts>; big?: boolean } = $props();

  let href = $derived(dialLink(phone));
  let text = $derived(displayPhone(phone));
</script>

{#if text}
  {#if href}
    <a
      {href}
      class={big
        ? 'inline-flex min-h-12 items-center gap-2 rounded-lg bg-primary px-4 text-base font-semibold text-primary-foreground'
        : 'inline-flex items-center gap-1 text-primary underline-offset-2 hover:underline'}
      onclick={(event) => event.stopPropagation()}
    >
      <Phone size={big ? 20 : 14} />{text}
    </a>
  {:else}
    <span class="text-muted-foreground" title={t('crm.phone.invalid')}>{text}</span>
  {/if}
{/if}
