<script lang="ts">
  import { Button } from '#core/design/ui/button/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import { t, language } from '#core/i18n/i18n.svelte.ts';
  import { Plus } from '@lucide/svelte';
  import { loadOrganization, loadOrganizationServices } from '../lib/api';
  import { CURRENT_STATUSES, billingLabelKey, formatMoney, servicePath } from '../lib/billing';
  import ServiceSheet from './ServiceSheet.svelte';
  import StatusBadge from './StatusBadge.svelte';
  import type { Service } from '../types';

  /**
   * Die Leistungen einer Organisation - ein Beitrag zur Seite der Organisation im CRM
   * (`contributions['crm.organization']` in `module.ts`). Das CRM reicht `organizationId` herein;
   * angelegt wird mit dieser Organisation im Sheet; eine Leistung öffnet ihre Seite.
   */
  let { organizationId }: { organizationId: string } = $props();

  let services = $state<Service[]>([]);
  let sheetOpen = $state(false);
  let showEnded = $state(false);
  let reload = $state(0);

  $effect(() => {
    const id = organizationId;
    void reload;
    loadOrganizationServices(id)
      .then((rows) => (services = rows))
      .catch(() => (services = []));
  });

  let current = $derived(services.filter((s) => CURRENT_STATUSES.includes(s.status)));
  let ended = $derived(services.filter((s) => !CURRENT_STATUSES.includes(s.status)));
  let shown = $derived(showEnded ? services : current);
  let running = $derived(services.filter((s) => s.status === 'active').length);
  let organizationName = $state('');
  /** Die Organisation steht im Sheet fest, mit Namen. */
  let organization = $derived({ id: organizationId, name: organizationName });

  $effect(() => {
    const id = organizationId;
    loadOrganization(id)
      .then((org) => {
        if (id === organizationId) organizationName = org?.name ?? '';
      })
      .catch(() => (organizationName = ''));
  });

  function create() {
    sheetOpen = true;
  }

</script>

<section class="space-y-4 rounded-lg border bg-card p-4 sm:p-5">
  <div class="flex items-center justify-between gap-2">
    <h2 class="text-sm font-medium">{t('leistungen.org.title', { count: running })}</h2>
    <Hint text={t('leistungen.create')}>
      <Button size="icon-sm" variant="ghost" onclick={create} aria-label={t('leistungen.create')}><Plus /></Button>
    </Hint>
  </div>
  {#if shown.length === 0}
    <p class="text-sm text-muted-foreground">{t('leistungen.org.none')}</p>
  {:else}
    <ul class="divide-y text-sm">
      {#each shown as service (service.id)}
        <li>
          <a href={servicePath(service.id)} class="flex w-full items-center justify-between gap-2 py-2 hover:underline">
            <span class="min-w-0 truncate font-medium">{service.title}</span>
            <span class="flex shrink-0 items-center gap-3">
              <span class="text-muted-foreground">{formatMoney(service.price_net, language.locale)} · {t(billingLabelKey(service.billing))}</span>
              <StatusBadge status={service.status} />
            </span>
          </a>
        </li>
      {/each}
    </ul>
  {/if}
  {#if ended.length}
    <Button size="sm" variant="link" class="h-auto px-0" onclick={() => (showEnded = !showEnded)}>
      {showEnded ? t('leistungen.org.hideEnded') : t('leistungen.org.showEnded', { count: ended.length })}
    </Button>
  {/if}
</section>

<ServiceSheet bind:open={sheetOpen} {organization} onsaved={() => reload++} />
