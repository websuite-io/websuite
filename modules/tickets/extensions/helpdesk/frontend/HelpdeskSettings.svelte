<script lang="ts">
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { RefreshCw } from '@lucide/svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import ConnectionPicker from '#core/platform/connections/ConnectionPicker.svelte';
  import SettingsSection from '#core/platform/SettingsSection.svelte';
  import { t, language } from '#core/i18n/i18n.svelte.ts';
  import PillButton from '#core/design/PillButton.svelte';
  import SelectionPill from '#core/design/SelectionPill.svelte';
  import { companies } from '#core/shell/companies.svelte.ts';
  import {
    loadCustomers,
    loadHelpdeskSettings,
    loadOrganizations,
    saveHelpdeskSettings,
    syncNow,
    type CompanyState,
    type HelpdeskSettings
  } from './api';

  /**
   * Frappe Helpdesk einrichten (Platz `tickets.settings`): Verbindung, welcher Kunde im Helpdesk
   * welche Organisation ist, wie oft abgeglichen wird. Gespeichert wird mit einem Knopf; die
   * Kunden kommen live aus dem Helpdesk. Bei mehreren Unternehmen (Core 1.3.5, Stufe 6) hat jedes
   * seine eigene Konfiguration: oben der Umschalter (mit Stand als Punkt), darunter die des gewählten -
   * Tickets aus seinem Helpdesk landen dort, nur seine Tickets gehen hinüber.
   */

  const INTERVALS = [1, 2, 5, 10, 15, 30, 60];

  let settings = $state<HelpdeskSettings | null>(null);
  let customers = $state<{ customer: string; suggested: string | null }[] | null>(null);
  let customersError = $state('');
  let organizations = $state<{ id: string; name: string }[]>([]);
  let saving = $state(false);
  let syncing = $state(false);
  let switching = $state(false);

  /** Der Entwurf - erst „Speichern“ schreibt ihn. */
  let draft = $state({ connection_id: '', interval_minutes: 2, customers: {} as Record<string, string> });
  $effect(() => companies.ensure());

  onMount(async () => {
    try {
      [settings, organizations] = await Promise.all([loadHelpdeskSettings(), loadOrganizations().catch(() => [])]);
      reset(settings);
    } catch (e) {
      toast.error((e as Error).message);
    }
  });

  function reset(from: HelpdeskSettings) {
    draft = {
      connection_id: from.connection_id,
      interval_minutes: from.interval_minutes,
      customers: Object.fromEntries(from.customers.map((c) => [c.customer, c.organization_id ?? '']))
    };
  }

  /** Ein anderes Unternehmen: dessen Konfiguration laden (der Entwurf des bisherigen verfällt). */
  async function choose(companyId: string) {
    if (!settings || companyId === settings.company_id) return;
    switching = true;
    try {
      settings = await loadHelpdeskSettings(companyId);
      reset(settings);
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      switching = false;
    }
  }

  /** Der Stand eines Unternehmens als Punkt - Wort und letzter Abgleich im Tooltip. */
  function stateColor(state: CompanyState): string {
    if (state.last_error) return 'bg-destructive';
    return state.ready ? 'bg-success' : 'bg-muted-foreground/40';
  }
  function stateText(state: CompanyState): string {
    const word = state.last_error
      ? t('tickets.helpdesk.state.error', { error: state.last_error })
      : t(state.ready ? 'tickets.helpdesk.state.ready' : 'tickets.helpdesk.state.off');
    const when = state.last_sync_at
      ? t('tickets.helpdesk.state.last', { time: new Date(state.last_sync_at).toLocaleString(language.locale) })
      : '';
    return [state.company_name, word, when].filter(Boolean).join(' · ');
  }

  /** Mit Verbindung: die Kunden aus dem Helpdesk, ohne Zuordnung mit dem Vorschlag nach Namen. */
  $effect(() => {
    const connection = draft.connection_id;
    customers = null;
    customersError = '';
    if (!connection) return;
    loadCustomers(connection)
      .then((result) => {
        if (connection !== draft.connection_id) return;
        customers = result.customers;
        for (const row of result.customers) {
          if (draft.customers[row.customer] === undefined) draft.customers[row.customer] = row.suggested ?? '';
        }
      })
      .catch((e) => (customersError = (e as Error).message));
  });

  async function save() {
    saving = true;
    try {
      settings = await saveHelpdeskSettings({
        connection_id: draft.connection_id,
        interval_minutes: draft.interval_minutes,
        company_id: settings?.company_id,
        customers: (customers ?? []).map((c) => ({ customer: c.customer, organization_id: draft.customers[c.customer] || null }))
      });
      reset(settings);
      toast.success(t('tickets.helpdesk.saved'));
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      saving = false;
    }
  }

  async function sync() {
    syncing = true;
    try {
      const result = await syncNow(settings?.company_id);
      settings = result;
      if (result.run.state === 'done') toast.success(t('tickets.helpdesk.synced', { result: result.run.result ?? '' }));
      else toast.error(result.run.error || t('tickets.helpdesk.syncFailed'));
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      syncing = false;
    }
  }

  const selectClass = 'h-9 w-full rounded-md border border-input bg-background px-3 text-sm';
  let ready = $derived(Boolean(settings?.connection_id));
</script>

{#if !settings}
  <Skeleton class="h-48 w-full" />
{:else}
  <div class="space-y-8">
    <div class="flex flex-wrap items-center justify-between gap-3">
      <h2 class="text-lg font-semibold tracking-tight">{t('tickets.helpdesk.title')}</h2>
      <div class="flex gap-2">
        <Hint text={t('tickets.helpdesk.syncNow')}>
          <Button variant="ghost" size="icon" onclick={sync} disabled={!ready || syncing} aria-label={t('tickets.helpdesk.syncNow')}>
            <RefreshCw size={16} class={syncing ? 'animate-spin' : ''} />
          </Button>
        </Hint>
        <Button onclick={save} disabled={saving}>{t('common.save')}</Button>
      </div>
    </div>

    {#if companies.several && settings.companies.length > 1}
      <div class="relative flex flex-wrap gap-1" role="group" aria-label={t('tickets.helpdesk.companies')}>
        <SelectionPill />
        {#each settings.companies as company (company.company_id)}
          <Hint text={stateText(company)}>
            <PillButton pressed={company.company_id === settings.company_id} disabled={switching} onclick={() => choose(company.company_id)}>
              <span class="inline-block size-2 shrink-0 rounded-full {stateColor(company)}" aria-hidden="true"></span>
              {company.company_name}
            </PillButton>
          </Hint>
        {/each}
      </div>
    {/if}

    <SettingsSection title={t('tickets.helpdesk.connection.title')} description={t('tickets.helpdesk.connection.hint')}>
      <div class="space-y-4">
        <ConnectionPicker kind="frappe" label={t('tickets.helpdesk.connection.frappe')} bind:value={draft.connection_id} />
        {#if customersError}<p class="text-sm text-destructive">{customersError}</p>{/if}
      </div>
    </SettingsSection>

    {#if customers?.length}
      <SettingsSection title={t('tickets.helpdesk.customers.title')} description={t('tickets.helpdesk.customers.hint')}>
        <div class="space-y-3">
          {#each customers as row (row.customer)}
            <div class="grid grid-cols-[minmax(0,1fr)_minmax(0,1.4fr)] items-center gap-3 text-sm">
              <span class="truncate">{row.customer}</span>
              <select class={selectClass} bind:value={draft.customers[row.customer]} aria-label={row.customer}>
                <option value="">{t('tickets.helpdesk.customers.none')}</option>
                {#each organizations as org (org.id)}<option value={org.id}>{org.name}</option>{/each}
              </select>
            </div>
          {/each}
        </div>
      </SettingsSection>
    {/if}

    <SettingsSection title={t('tickets.helpdesk.sync.title')} description={t('tickets.helpdesk.sync.hint')}>
      <div class="space-y-4">
        <div class="space-y-1.5">
          <Label for="helpdesk-interval">{t('tickets.helpdesk.interval')}</Label>
          <select id="helpdesk-interval" class={selectClass} bind:value={draft.interval_minutes}>
            {#each INTERVALS as minutes (minutes)}<option value={minutes}>{t('tickets.helpdesk.minutes', { count: minutes })}</option>{/each}
          </select>
        </div>
        <dl class="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-sm">
          <dt class="text-muted-foreground">{t('tickets.helpdesk.lastSync')}</dt>
          <dd>{settings.last_sync_at ? new Date(settings.last_sync_at).toLocaleString(language.locale) : '–'}</dd>
          {#if settings.last_report.tickets !== undefined}
            <dt class="text-muted-foreground">{t('tickets.helpdesk.report')}</dt>
            <dd>{t('tickets.helpdesk.reportValue', {
              tickets: settings.last_report.tickets ?? 0,
              created: settings.last_report.created ?? 0,
              comments: settings.last_report.comments ?? 0
            })}</dd>
          {/if}
          {#if settings.pending}
            <dt class="text-muted-foreground">{t('tickets.helpdesk.pending')}</dt><dd>{settings.pending}</dd>
          {/if}
        </dl>
        {#if settings.last_error}<p class="text-sm text-destructive">{settings.last_error}</p>{/if}
      </div>
    </SettingsSection>
  </div>
{/if}
