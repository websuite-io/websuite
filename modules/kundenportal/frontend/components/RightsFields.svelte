<!--
  Die Rechte eines Portal-Zugangs als Felder (Kunden-Portal 0.5) - im Portal (Seite „Zugänge“) und im
  CRM an der Organisation (`PortalAccounts`). Was ein Verwalter ohne Admin nicht vergeben kann
  (`limit`), ist ausgegraut; abgelehnt wird es ohnehin am Server.
-->
<script lang="ts">
  import { formatNumber } from '#core/design/numbers.ts';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { Checkbox } from '#core/design/ui/checkbox/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { Switch } from '#core/design/ui/switch/index.ts';
  import { ToggleGroup, type ToggleOption } from '#core/design/ui/toggle-group/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { grantable, INVOICE_LEVELS } from '../lib/rights';
  import type { InvoiceLevel, PortalProjectChoice, PortalRights } from '../types';

  interface Props {
    rights: PortalRights;
    projects: PortalProjectChoice[];
    /** Die Rechte dessen, der vergibt - ohne Angabe (Team) alles. */
    limit?: PortalRights | null;
    /** Der Schalter „Portal-Admin“ - nur, wer selbst Admin ist (oder das Team). */
    showAdmin?: boolean;
    disabled?: boolean;
    /** Eindeutige Kennungen der Felder, wenn mehrere Formulare auf einer Seite stehen. */
    idPrefix?: string;
  }

  let { rights = $bindable(), projects, limit = null, showAdmin = true, disabled = false, idPrefix = 'rights' }: Props = $props();

  const can = $derived(limit ? grantable(limit) : null);
  const selection = $derived(rights.projects === 'all' ? [] : rights.projects);

  const projectOptions: ToggleOption<'all' | 'some'>[] = $derived([
    { value: 'all', label: t('kundenportal.rights.allProjects'), disabled: can ? !can.allProjects : false },
    { value: 'some', label: t('kundenportal.rights.someProjects') }
  ]);
  const invoiceOptions: ToggleOption<InvoiceLevel>[] = $derived(
    INVOICE_LEVELS.map((level) => ({
      value: level,
      label: t(`kundenportal.rights.invoice.${level}`),
      disabled: can ? !can.invoices(level) : false
    }))
  );

  function setProjects(mode: 'all' | 'some') {
    rights.projects = mode === 'all' ? 'all' : selection.filter((id) => !can || can.projects(id));
  }

  function toggleProject(id: string, on: boolean) {
    const current = rights.projects === 'all' ? [] : rights.projects;
    rights.projects = on ? [...new Set([...current, id])] : current.filter((other) => other !== id);
  }
</script>

<div class="space-y-4">
  {#if showAdmin}
    <div class="flex items-center gap-2">
      <Switch id="{idPrefix}-admin" checked={rights.admin} {disabled} onCheckedChange={(on) => (rights.admin = on)} />
      <Label for="{idPrefix}-admin" class="font-normal">{t('kundenportal.rights.admin')}</Label>
      <InfoHint text={t('kundenportal.rights.adminHint')} />
    </div>
  {/if}

  {#if !rights.admin}
    <div class="space-y-1.5">
      <div class="flex items-center gap-1.5">
        <Label>{t('kundenportal.rights.projects')}</Label>
        <InfoHint text={t('kundenportal.rights.projectsHint')} />
      </div>
      <ToggleGroup
        label={t('kundenportal.rights.projects')}
        options={projectOptions}
        value={rights.projects === 'all' ? 'all' : 'some'}
        onchange={setProjects}
        {disabled}
      />
      {#if rights.projects !== 'all'}
        {#if projects.length === 0}
          <p class="text-sm text-muted-foreground">{t('kundenportal.rights.noProjects')}</p>
        {:else}
          <div class="space-y-2 rounded-md border bg-muted/40 p-3">
            {#each projects as project (project.id)}
              <label class="flex items-center gap-2 text-sm">
                <Checkbox
                  checked={selection.includes(project.id)}
                  disabled={disabled || (can ? !can.projects(project.id) : false)}
                  onCheckedChange={(on) => toggleProject(project.id, on === true)}
                />
                <span class="min-w-0 truncate">{project.name}</span>
                <span class="ml-auto hidden shrink-0 text-xs sm:inline">{formatNumber(project.number)}</span>
              </label>
            {/each}
          </div>
        {/if}
      {/if}
    </div>

    <div class="space-y-1.5">
      <div class="flex items-center gap-1.5">
        <Label>{t('kundenportal.rights.invoices')}</Label>
        <InfoHint text={t('kundenportal.rights.invoicesHint')} />
      </div>
      <ToggleGroup
        label={t('kundenportal.rights.invoices')}
        options={invoiceOptions}
        value={rights.invoices}
        onchange={(level) => (rights.invoices = level)}
        {disabled}
      />
    </div>

    <div class="flex items-center gap-2">
      <Switch
        id="{idPrefix}-read-only"
        checked={rights.read_only}
        disabled={disabled || (can ? !can.write : false)}
        onCheckedChange={(on) => (rights.read_only = on)}
      />
      <Label for="{idPrefix}-read-only" class="font-normal">{t('kundenportal.rights.readOnly')}</Label>
      <InfoHint text={t('kundenportal.rights.readOnlyHint')} />
    </div>

    <div class="flex items-center gap-2">
      <Switch
        id="{idPrefix}-manage"
        checked={rights.manage_accounts}
        disabled={disabled || (can ? !can.manage : false)}
        onCheckedChange={(on) => (rights.manage_accounts = on)}
      />
      <Label for="{idPrefix}-manage" class="font-normal">{t('kundenportal.rights.manage')}</Label>
      <InfoHint text={t('kundenportal.rights.manageHint')} />
    </div>
  {/if}
</div>
