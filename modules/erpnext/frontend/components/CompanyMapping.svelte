<!--
  Einstellungen der Buchhaltung → Unternehmen (Core 1.3.5, Stufe 5): je Unternehmen der WebSuite die
  Company in ERPNext - eine vorhandene wählen oder neu anlegen (Währung EUR, Land Deutschland,
  Kontenrahmen wie die vorhandenen). Jede Änderung geht sofort an den Server (`PUT
  /api/erpnext/companies/<id>`), frisch angemeldet - fragt der Server nach, erscheint der Dialog des Core.
-->
<script lang="ts">
  import { onMount } from 'svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import * as Dialog from '#core/design/ui/dialog/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import SettingsSection from '#core/platform/SettingsSection.svelte';
  import { companyColor } from '#core/api/companies.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { toast } from 'svelte-sonner';
  import { Plus } from '@lucide/svelte';
  import { loadErpCompanies, saveErpCompany, type ErpCompanies } from '../lib/api';

  let data = $state<ErpCompanies | null>(null);
  let failed = $state('');
  let busy = $state('');
  /** Das Unternehmen, für das gerade eine Company angelegt wird - mit Entwurf. */
  let creating = $state<{ id: string; name: string; abbr: string } | null>(null);

  onMount(async () => {
    try {
      data = await loadErpCompanies();
    } catch (e) {
      failed = (e as Error).message;
    }
  });

  const chart = $derived(data?.erp_companies.find((c) => c.chart)?.chart || 'SKR03 mit Kontonummern');
  /** Companies, die schon einem anderen Unternehmen gehören, stehen dort nicht zur Wahl. */
  const takenBy = (name: string, id: string) => data?.companies.some((c) => c.id !== id && c.erp_company === name) ?? false;

  async function save(id: string, body: Parameters<typeof saveErpCompany>[1], message: string) {
    busy = id;
    try {
      data = await saveErpCompany(id, body);
      if (data.error) toast.error(data.error);
      else toast.success(message);
      creating = null;
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      busy = '';
    }
  }

  const selectClass = 'h-9 min-w-0 flex-1 rounded-md border border-input bg-background px-3 text-sm sm:w-64 sm:flex-none';
</script>

<SettingsSection title={t('erpnext.companies.title')} description={t(data?.fallback ? 'erpnext.companies.hintFallback' : 'erpnext.companies.hint')}>
  {#if failed}
    <p class="text-sm text-destructive">{failed}</p>
  {:else if !data}
    <Skeleton class="h-24 w-full" />
  {:else if !data.configured}
    <p class="text-sm text-muted-foreground">{t('erpnext.companies.notConfigured')}</p>
  {:else}
    <div class="space-y-4">
      {#if data.error}<p class="text-sm text-destructive">{data.error}</p>{/if}
      <ul class="divide-y">
        {#each data.companies as company (company.id)}
          <li class="flex flex-wrap items-center gap-2 py-2 first:pt-0 last:pb-0">
            <span class="flex min-w-0 flex-1 items-center gap-2 text-sm">
              <span class="size-2 shrink-0 rounded-full" style:background-color={companyColor(company.color)} aria-hidden="true"></span>
              <span class="truncate font-medium">{company.name}</span>
              <span class="text-xs text-muted-foreground">{company.short}</span>
            </span>
            <div class="flex w-full items-center gap-2 sm:w-auto">
              <select
                class={selectClass}
                aria-label={t('erpnext.companies.erpCompany', { name: company.name })}
                value={company.erp_company}
                disabled={busy === company.id}
                onchange={(event) => save(company.id, { erp_company: event.currentTarget.value }, t('erpnext.companies.saved'))}
              >
                <option value="">{t('erpnext.companies.none')}</option>
                {#each data.erp_companies as option (option.name)}
                  <option value={option.name} disabled={takenBy(option.name, company.id)}>{option.name}{option.abbr ? ` (${option.abbr})` : ''}</option>
                {/each}
              </select>
              <Hint text={t('erpnext.companies.create')}>
                <Button
                  variant="ghost"
                  size="icon"
                  disabled={busy === company.id}
                  aria-label={t('erpnext.companies.create')}
                  onclick={() => (creating = { id: company.id, name: company.name, abbr: company.short })}
                >
                  <Plus size={16} />
                </Button>
              </Hint>
            </div>
          </li>
        {/each}
      </ul>
    </div>
  {/if}
</SettingsSection>

<Dialog.Root open={creating !== null} onOpenChange={(open) => !open && (creating = null)}>
  <Dialog.Content class="sm:max-w-md">
    <Dialog.Header>
      <Dialog.Title>{t('erpnext.companies.createTitle')}</Dialog.Title>
      <Dialog.Description>{t('erpnext.companies.createHint', { chart })}</Dialog.Description>
    </Dialog.Header>
    {#if creating}
      <div class="space-y-4">
        <div class="space-y-1.5">
          <Label for="erp-company-name">{t('erpnext.companies.name')}</Label>
          <Input id="erp-company-name" bind:value={creating.name} maxlength={140} />
        </div>
        <div class="space-y-1.5">
          <Label for="erp-company-abbr">{t('erpnext.companies.abbr')}</Label>
          <Input id="erp-company-abbr" bind:value={creating.abbr} maxlength={10} class="uppercase" />
        </div>
      </div>
    {/if}
    <Dialog.Footer>
      <Button variant="outline" onclick={() => (creating = null)}>{t('common.cancel')}</Button>
      <Button
        disabled={!creating?.name.trim() || !creating?.abbr.trim() || busy !== ''}
        onclick={() => creating && save(creating.id, { create: { name: creating.name.trim(), abbr: creating.abbr.trim().toUpperCase() } }, t('erpnext.companies.created'))}
      >
        {t('erpnext.companies.createButton')}
      </Button>
    </Dialog.Footer>
  </Dialog.Content>
</Dialog.Root>
