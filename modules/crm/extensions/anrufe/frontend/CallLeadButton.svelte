<script lang="ts">
  import { FileText } from '@lucide/svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';

  /**
   * „Mit Skript anrufen“ an der Organisation (`crm.organization.actions`, seit CRM 0.7) - die
   * Anrufansicht mit genau dieser einen.
   */
  let { organizationId = '' }: { organizationId?: string } = $props();

  let href = $derived(organizationId ? `/crm/anrufen?organisation=${encodeURIComponent(organizationId)}` : '');
</script>

{#if href}
  <Button variant="outline" {href}><FileText size={16} class="mr-1" />{t('crm.anrufe.lead.callWithScript')}</Button>
{/if}
