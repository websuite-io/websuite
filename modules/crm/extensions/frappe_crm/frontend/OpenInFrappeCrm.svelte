<script lang="ts">
  import { onMount } from 'svelte';
  import { ExternalLink, Handshake } from '@lucide/svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { frappeCrmLink } from './api';

  /**
   * „In Frappe CRM öffnen“ an der Organisation (`crm.organization.actions`): die Organisation und ihr
   * Deal (seit CRM 0.9 einer je Organisation). Ist Frappe CRM nicht eingerichtet oder der Satz noch
   * nicht dort, fehlt der Knopf.
   */
  let { organizationId = '' }: { organizationId?: string } = $props();

  let url = $state('');
  let dealUrl = $state('');

  onMount(async () => {
    const [organization, deal] = await Promise.all([
      frappeCrmLink('organization', organizationId).catch(() => null),
      frappeCrmLink('deal', organizationId).catch(() => null)
    ]);
    if (organization?.linked) url = organization.url;
    if (deal?.linked) dealUrl = deal.url;
  });
</script>

{#if url}
  <Hint text={t('crm.frappe_crm.open')}>
    <Button variant="ghost" size="icon" href={url} target="_blank" rel="noopener" aria-label={t('crm.frappe_crm.open')}>
      <ExternalLink size={16} />
    </Button>
  </Hint>
{/if}
{#if dealUrl}
  <Hint text={t('crm.frappe_crm.openDeal')}>
    <Button variant="ghost" size="icon" href={dealUrl} target="_blank" rel="noopener" aria-label={t('crm.frappe_crm.openDeal')}>
      <Handshake size={16} />
    </Button>
  </Hint>
{/if}
