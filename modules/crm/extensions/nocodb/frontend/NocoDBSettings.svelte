<script lang="ts">
  import { onDestroy, onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { LoaderCircle, RefreshCw } from '@lucide/svelte';
  import { Badge } from '#core/design/ui/badge/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Switch } from '#core/design/ui/switch/index.ts';
  import SettingsSection from '#core/platform/SettingsSection.svelte';
  import InfoHint from '#core/design/InfoHint.svelte';
  import ConnectionPicker from '#core/platform/connections/ConnectionPicker.svelte';
  import { testConnection } from '#core/api/connections.ts';
  import { t, language } from '#core/i18n/i18n.svelte.ts';
  import { LEAD_STATUSES } from '#modules/crm/public/index.ts';
  import {
    discoverTables,
    loadNocoSettings,
    loadSync,
    saveNocoSettings,
    startSync,
    type NocoChange,
    type NocoSettings,
    type NocoTable,
    type SyncState
  } from './nocodbSettings';
  import { reloadNocodbGroups } from './nocodbNav.svelte';

  /**
   * NocoDB im CRM - nur für Admins: welche Verbindung (aus dem Core), welche
   * Base, welche Tabellen übernommen werden und wie sie heißen, welche die
   * Personen sind; dazu der Abgleich auf Knopfdruck. Alles wirkt sofort.
   */

  let settings = $state<NocoSettings | null>(null);
  let bases = $state<{ id: string; title: string }[]>([]);
  let busy = $state('');
  let poll: ReturnType<typeof setTimeout> | undefined;

  onMount(async () => {
    try {
      settings = await loadNocoSettings();
      if (settings.connection_id) void loadBases(settings.connection_id);
      if (settings.sync.state === 'running') watch();
    } catch (e) {
      toast.error((e as Error).message);
    }
  });

  onDestroy(() => clearTimeout(poll));

  async function loadBases(connectionId: string) {
    bases = [];
    if (!connectionId) return;
    try {
      const result = await testConnection(connectionId);
      if (result.ok) bases = (result.extra.bases as { id: string; title: string }[]) ?? [];
      else toast.error(t('connections.testFailed', { detail: result.detail }));
    } catch (e) {
      toast.error((e as Error).message);
    }
  }

  async function change(next: NocoChange) {
    try {
      settings = await saveNocoSettings(next);
      reloadNocodbGroups(); // Namen und „in der Seitenleiste“ gleich dort zeigen
    } catch (e) {
      toast.error((e as Error).message);
    }
  }

  async function chooseConnection(id: string) {
    await change({ connection_id: id });
    await loadBases(id);
  }

  async function chooseBase(id: string) {
    await change({ base_id: id });
    if (id) await refresh();
  }

  async function refresh() {
    busy = 'discover';
    try {
      settings = await discoverTables();
      toast.success(t('crm.nocodb.settings.discovered', { count: settings.tables.filter((x) => !x.gone).length }));
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      busy = '';
    }
  }

  function setTable(table: NocoTable, patch: Partial<Pick<NocoTable, 'enabled' | 'label' | 'in_sidebar'>>) {
    void change({ tables: { [table.id]: patch } });
  }

  async function sync() {
    busy = 'sync';
    try {
      const state = await startSync();
      if (settings) settings = { ...settings, sync: state };
      watch();
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      busy = '';
    }
  }

  /** Alle zwei Sekunden nachsehen, solange der Abgleich läuft - wie die Modul-Installation. */
  function watch() {
    clearTimeout(poll);
    poll = setTimeout(async () => {
      const state: SyncState | null = await loadSync().catch(() => null);
      if (!state || !settings) return watch();
      settings = { ...settings, sync: state };
      if (state.state === 'running') return watch();
      if (state.state === 'done') {
        reloadNocodbGroups(); // neue Tabellen und Zeilen in der Seitenleiste
        toast.success(t('crm.nocodb.settings.syncDone'));
      }
      else if (state.state === 'failed') toast.error(t('crm.nocodb.settings.syncFailed', { error: state.error ?? '' }));
    }, 2000);
  }

  function when(iso?: string) {
    return iso ? new Date(iso).toLocaleString(language.locale) : '–';
  }

  /** Die Felder des CRM in drei Gruppen - Schlüssel wie in `nocodb.DEFAULT_FIELDS`. */
  const GROUPS = [
    { label: 'crm.field.organization', fields: [
      ['organization.name', 'crm.field.name'], ['organization.industry', 'crm.field.industry'],
      ['organization.city', 'crm.field.city'], ['organization.website', 'crm.field.website'],
      ['organization.email', 'crm.field.email'], ['organization.street', 'crm.field.street'],
      ['organization.postal_code', 'crm.field.postalCode']
    ] },
    { label: 'crm.field.contact', fields: [
      ['contact.full_name', 'crm.nocodb.map.fullName'], ['contact.first_name', 'crm.field.firstName'],
      ['contact.last_name', 'crm.field.lastName'], ['contact.role', 'crm.field.role'],
      ['contact.email', 'crm.field.email'], ['contact.phone', 'crm.field.phone'],
      ['contact.linkedin_url', 'crm.field.linkedin']
    ] },
    { label: 'crm.leads.column.lead', fields: [
      ['lead.status', 'crm.field.status'], ['lead.source', 'crm.field.source'], ['lead.notes', 'crm.field.notes']
    ] }
  ] as const;

  let people = $derived(settings?.tables.find((x) => x.people));
  let statusColumn = $derived(people?.columns.find((c) => c.title === settings?.mapping.fields['lead.status']));

  function mapField(field: string, column: string) {
    if (!settings) return;
    void change({ mapping: { ...settings.mapping, fields: { ...settings.mapping.fields, [field]: column } } });
  }

  function mapStatus(option: string, status: string) {
    if (!settings) return;
    void change({ mapping: { ...settings.mapping, status: { ...settings.mapping.status, [option]: status } } });
  }

  function statusLabel(value: string) {
    const known = LEAD_STATUSES.find((s) => s.value === value);
    return known ? t(known.labelKey) : value;
  }

  const INTERVALS = [0, 15, 30, 60, 240, 1440];
  function intervalLabel(minutes: number) {
    if (!minutes) return t('crm.nocodb.settings.intervalOff');
    if (minutes === 1440) return t('crm.nocodb.settings.intervalDay');
    if (minutes >= 60) return t('crm.nocodb.settings.intervalHours', { hours: minutes / 60 });
    return t('crm.nocodb.settings.intervalMinutes', { minutes });
  }
  let webhookUrl = $derived(typeof location === 'undefined' ? '' : `${location.origin}/api/crm/nocodb/webhook`);

  let tables = $derived(settings?.tables ?? []);
  let report = $derived(settings?.sync.report);
</script>

{#if settings}
  <div class="space-y-8">
    <SettingsSection title={t('crm.nocodb.settings.connection')} description={t('crm.nocodb.settings.connectionHint')}>
      <div class="space-y-4">
        <ConnectionPicker kind="nocodb" value={settings.connection_id} onchange={chooseConnection} />
        {#if settings.connection_id}
          <div class="space-y-1.5">
            <label class="text-sm font-medium" for="nocodb-base">{t('crm.nocodb.settings.base')}</label>
            <select
              id="nocodb-base"
              class="h-9 w-full rounded-md border border-input bg-background px-3 text-sm"
              value={settings.base_id}
              onchange={(e) => chooseBase(e.currentTarget.value)}
            >
              <option value="">{t('connections.none')}</option>
              {#each bases as base (base.id)}<option value={base.id}>{base.title}</option>{/each}
              {#if settings.base_id && !bases.some((b) => b.id === settings?.base_id)}
                <option value={settings.base_id}>{settings.base_id}</option>
              {/if}
            </select>
          </div>
        {:else if settings.from_environment}
          <p class="rounded-md border bg-muted/40 p-3 text-sm">{t('crm.nocodb.settings.fromEnvironment')}</p>
        {/if}
      </div>
    </SettingsSection>

    {#if settings.connection_id && settings.base_id}
      <SettingsSection title={t('crm.nocodb.settings.tables')} description={t('crm.nocodb.settings.tablesHint')}>
        <div class="space-y-4">
          <Button variant="outline" disabled={busy === 'discover'} onclick={refresh}>
            {#if busy === 'discover'}<LoaderCircle size={16} class="mr-1 animate-spin" />{:else}<RefreshCw size={16} class="mr-1" />{/if}
            {t('crm.nocodb.settings.discover')}
          </Button>
          {#if tables.length}
            <div class="overflow-x-auto rounded-md border">
              <table class="w-full text-sm">
                <thead class="text-left text-xs text-muted-foreground">
                  <tr class="border-b">
                    <th class="p-2 font-medium">{t('crm.nocodb.settings.table')}</th>
                    <th class="p-2 font-medium">{t('crm.nocodb.settings.enabled')}</th>
                    <th class="p-2 font-medium">{t('crm.nocodb.settings.label')}</th>
                    <th class="p-2 font-medium">{t('crm.nocodb.settings.sidebar')}</th>
                    <th class="p-2 font-medium">{t('crm.nocodb.settings.people')}</th>
                  </tr>
                </thead>
                <tbody class="divide-y">
                  {#each tables as table (table.id)}
                    <tr class={table.gone ? 'opacity-60' : ''}>
                      <td class="p-2">
                        <div class="flex flex-wrap items-center gap-1.5">
                          <span class="font-medium">{table.title}</span>
                          {#if table.new}<Badge variant="secondary">{t('crm.nocodb.settings.new')}</Badge>{/if}
                          {#if table.gone}<Badge variant="outline">{t('crm.nocodb.settings.gone')}</Badge>{/if}
                        </div>
                        <div class="text-xs text-muted-foreground">{t('crm.nocodb.rows', { count: table.rows })}</div>
                      </td>
                      <td class="p-2">
                        <Switch checked={table.enabled || table.people} disabled={table.people} onCheckedChange={(v) => setTable(table, { enabled: v })} />
                      </td>
                      <td class="p-2">
                        <Input
                          class="h-8 min-w-36"
                          value={table.label}
                          placeholder={table.title}
                          disabled={table.people}
                          onchange={(e) => setTable(table, { label: e.currentTarget.value })}
                        />
                      </td>
                      <td class="p-2">
                        <Switch checked={table.in_sidebar && !table.people} disabled={table.people || !table.enabled} onCheckedChange={(v) => setTable(table, { in_sidebar: v })} />
                      </td>
                      <td class="p-2">
                        <input
                          type="radio"
                          name="people-table"
                          class="size-4 accent-primary"
                          checked={table.people}
                          disabled={table.gone}
                          onchange={() => change({ people_table: table.id })}
                          aria-label={t('crm.nocodb.settings.people')}
                        />
                      </td>
                    </tr>
                  {/each}
                </tbody>
              </table>
            </div>
          {/if}
        </div>
      </SettingsSection>

      {#if people}
        <SettingsSection title={t('crm.nocodb.map.title')} description={t('crm.nocodb.map.hint', { table: people.title })}>
          <div class="space-y-8">
            {#each GROUPS as group (group.label)}
              <div class="space-y-4">
                <h3 class="text-sm font-medium">{t(group.label)}</h3>
                <div class="grid gap-4 sm:grid-cols-2">
                  {#each group.fields as [field, label] (field)}
                    <div class="space-y-1.5">
                      <label class="text-sm" for="map-{field}">{t(label)}</label>
                      <select
                        id="map-{field}"
                        class="h-9 w-full rounded-md border border-input bg-background px-3 text-sm"
                        value={settings.mapping.fields[field] ?? ''}
                        onchange={(e) => mapField(field, e.currentTarget.value)}
                      >
                        <option value="">{t('crm.nocodb.map.none')}</option>
                        {#each people.columns as column (column.title)}<option value={column.title}>{column.title}</option>{/each}
                      </select>
                    </div>
                  {/each}
                </div>
              </div>
            {/each}

            {#if statusColumn?.options?.length}
              <div class="space-y-4">
                <h3 class="text-sm font-medium">{t('crm.nocodb.map.status', { column: statusColumn.title })}</h3>
                <div class="grid gap-4 sm:grid-cols-2">
                  {#each statusColumn.options as option (option)}
                    <div class="space-y-1.5">
                      <label class="text-sm" for="status-{option}">{option}</label>
                      <select
                        id="status-{option}"
                        class="h-9 w-full rounded-md border border-input bg-background px-3 text-sm"
                        value={settings.mapping.status[option] ?? 'lead'}
                        onchange={(e) => mapStatus(option, e.currentTarget.value)}
                      >
                        {#each settings.statuses as status (status)}<option value={status}>{statusLabel(status)}</option>{/each}
                      </select>
                    </div>
                  {/each}
                </div>
              </div>
            {/if}
          </div>
        </SettingsSection>
      {/if}

      <SettingsSection title={t('crm.nocodb.settings.sync')} description={t('crm.nocodb.settings.syncHint')}>
        <div class="space-y-4">
          <div class="flex flex-wrap items-center gap-2">
            <Button disabled={busy === 'sync' || settings.sync.state === 'running' || !settings.people_table} onclick={sync}>
              {#if settings.sync.state === 'running'}<LoaderCircle size={16} class="mr-1 animate-spin" />{/if}
              {settings.sync.state === 'running' ? t('crm.nocodb.settings.syncRunning') : t('crm.nocodb.settings.syncNow')}
            </Button>
            {#if !settings.people_table}<span class="text-sm text-muted-foreground">{t('crm.nocodb.settings.needPeople')}</span>{/if}
          </div>
          <div class="grid gap-4 sm:grid-cols-2">
            <div class="space-y-1.5">
              <label class="flex items-center gap-1 text-sm font-medium" for="nocodb-interval">
                {t('crm.nocodb.settings.interval')}<InfoHint text={t('crm.nocodb.settings.intervalHint')} />
              </label>
              <select
                id="nocodb-interval"
                class="h-9 w-full rounded-md border border-input bg-background px-3 text-sm"
                value={String(settings.interval_minutes)}
                onchange={(e) => change({ interval_minutes: Number(e.currentTarget.value) })}
              >
                {#each INTERVALS as minutes (minutes)}<option value={String(minutes)}>{intervalLabel(minutes)}</option>{/each}
              </select>
            </div>
            <div class="space-y-1.5">
              <span class="flex items-center gap-1 text-sm font-medium">
                {t('crm.nocodb.settings.writeBack')}<InfoHint text={t('crm.nocodb.settings.writeBackHint')} />
              </span>
              <Switch checked={settings.write_back} onCheckedChange={(v) => change({ write_back: v })} aria-label={t('crm.nocodb.settings.writeBack')} />
            </div>
          </div>
          <div class="space-y-1.5">
            <span class="flex items-center gap-1 text-sm font-medium">
              {t('crm.nocodb.settings.webhook')}<InfoHint text={t('crm.nocodb.settings.webhookHint')} />
            </span>
            <Input readonly value={webhookUrl} onfocus={(e) => e.currentTarget.select()} />
          </div>
          {#if settings.sync.state === 'failed'}
            <p class="text-sm text-destructive">{t('crm.nocodb.settings.syncFailed', { error: settings.sync.error ?? '' })}</p>
          {/if}
          {#if report && settings.sync.state !== 'running'}
            <div class="space-y-2 rounded-md border bg-muted/40 p-3 text-sm">
              <p class="font-medium">{t('crm.nocodb.settings.lastRun', { date: when(settings.sync.finished_at) })}</p>
              <p>
                {t('crm.nocodb.settings.reportPeople', {
                  rows: report.rows,
                  created: report.created.rows ?? 0,
                  updated: report.updated,
                  unchanged: report.unchanged
                })}
              </p>
              {#each Object.entries(report.linked) as [name, [count, linked]] (name)}
                <p class="text-muted-foreground">{t('crm.nocodb.settings.reportTable', { name, count, linked })}</p>
              {/each}
              {#each Object.entries(report.status_unmapped ?? {}) as [status, count] (status)}
                <p class="text-warning-foreground">{t('crm.nocodb.map.unmapped', { status, count })}</p>
              {/each}
              {#each report.numbers_taken ?? [] as taken (taken.name)}
                <p class="text-warning-foreground">{t('crm.nocodb.settings.numberTaken', taken)}</p>
              {/each}
              {#if report.conflicts.length}
                <p class="text-warning-foreground">{t('crm.nocodb.settings.conflicts', { count: report.conflicts.length })}</p>
              {/if}
              {#each report.errors as line (line)}<p class="text-destructive">{line}</p>{/each}
            </div>
          {/if}
        </div>
      </SettingsSection>
    {/if}
  </div>
{/if}
