<script lang="ts">
  import { onMount } from 'svelte';
  import { page } from '$app/state';
  import { toast } from 'svelte-sonner';
  import { ArrowUpRight, ChevronRight, Download, EyeOff, Pencil, Plus, Trash2, Upload } from '@lucide/svelte';
  import { Alert, AlertDescription } from '#core/design/ui/alert/index.ts';
  import { Badge } from '#core/design/ui/badge/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
  import { t, language } from '#core/i18n/i18n.svelte.ts';
  import { icon } from '#core/shell/icons.ts';
  import { modules } from '#core/shell/registry.svelte.ts';
  import { loadGroups } from '#core/api/groups.ts';
  import { loadSharedViews } from '#core/api/savedViews.ts';
  import {
    deleteCustomField,
    fieldLabel,
    importCustomFields,
    loadCustomFieldTables,
    loadRestingCustomFields,
    type CustomField,
    type CustomFieldTable,
    type RestingCustomFields
  } from '#core/api/customFields.ts';
  import {
    accessModeOf,
    deleteCustomTable,
    importCustomTables,
    loadCustomTables,
    tableHref,
    type CustomTableInfo
  } from '#core/api/customTables.ts';
  import SettingsSection from '../SettingsSection.svelte';
  import CustomFieldsSettings from '../custom-fields/CustomFieldsSettings.svelte';
  import { parseYaml, toYaml } from '../custom-fields/customFieldsYaml';
  import { settingsHref } from '../settingsNav.ts';
  import { settingsDetail } from '../settingsDetail.svelte.ts';
  import CustomTableSheet from './CustomTableSheet.svelte';
  import DeleteTableDialog from './DeleteTableDialog.svelte';
  import { customTables } from './customTablesState.svelte.ts';
  import { parseTablesYaml, toTablesYaml } from './customTablesYaml';

  /**
   * Einstellungen → Anpassen → Felder und Tabellen (Core 1.3.4, nur Administratoren) - Zusatzfelder
   * und eigene Tabellen auf einer Seite (26.10.2026; vorher zwei Reiter).
   *
   * Die Liste: oben ruhende Felder (ein Hinweis nach einem Update), dann die Tabellen, die Module
   * für eigene Felder freigeben, dann die eigenen Tabellen mit „Neue Tabelle“, unten das
   * Anpassungspaket (YAML) für beide. Ein Klick auf eine Tabelle (`?tabelle=…`) zeigt ihre Felder,
   * Regeln und Prüfungen (`CustomFieldsSettings`); bei einer eigenen Tabelle davor Name und Rechte.
   */

  let tables = $state<CustomTableInfo[] | null>(null);
  let fieldTables = $state<CustomFieldTable[]>([]);
  let resting = $state<RestingCustomFields[]>([]);
  let groups = $state<string[]>([]);
  let error = $state('');
  let sheetOpen = $state(false);
  let editing = $state<CustomTableInfo | null>(null);
  let deleting = $state<CustomTableInfo | null>(null);
  let busy = $state(false);
  let fieldsInput = $state<HTMLInputElement | null>(null);
  let tablesInput = $state<HTMLInputElement | null>(null);

  /** `?tabelle=…`: die Felder dieser Tabelle statt der Liste. */
  let only = $derived(page.url.searchParams.get('tabelle') ?? '');
  let onlyTable = $derived(tables?.find((table) => table.name === only) ?? null);
  let onlyFieldTable = $derived(fieldTables.find((table) => table.name === only) ?? null);
  /** Die Tabellen der Module - eigene Tabellen sind auch Ziele für Zusatzfelder, stehen aber unten. */
  let moduleTables = $derived(fieldTables.filter((table) => !table.custom));

  // Der Titel der Seite: der Name der Tabelle, solange sie offen ist.
  $effect(() => {
    settingsDetail.title = only ? (onlyTable?.plural ?? (onlyFieldTable ? t(onlyFieldTable.label) : '')) : '';
    return () => {
      settingsDetail.title = '';
    };
  });

  onMount(async () => {
    await reload();
    groups = await loadGroups()
      .then((overview) => overview.groups.map((g) => g.name))
      .catch(() => []);
  });

  async function reload() {
    try {
      [tables, fieldTables, resting] = await Promise.all([loadCustomTables(), loadCustomFieldTables(true), loadRestingCustomFields()]);
      error = '';
      void customTables.reload();
    } catch (e) {
      error = (e as Error).message;
    }
  }

  const fieldsOf = (name: string | undefined) => fieldTables.find((entry) => entry.name === name)?.fields ?? [];
  const href = (name: string) => settingsHref('anpassen', 'tabellen', { tabelle: name });
  const moduleLabel = (id: string) => {
    const entry = modules.all.find((m) => m.id === id);
    return entry ? t(entry.label) : id;
  };

  function open(table: CustomTableInfo | null) {
    editing = table;
    sheetOpen = true;
  }

  async function remove(confirm: string) {
    if (!deleting) return;
    busy = true;
    const name = deleting.plural;
    try {
      await deleteCustomTable(deleting.id, confirm);
      toast.success(t('customTables.deleted', { name }));
      deleting = null;
      await reload();
    } catch (e) {
      toast.error(t('customTables.notDeleted'), { description: (e as Error).message });
    } finally {
      busy = false;
    }
  }

  async function removeField(field: CustomField) {
    const ok = await confirmAction({
      title: t('customFields.delete.title', { name: fieldLabel(field, language.locale) }),
      description: t('customFields.delete.text'),
      confirmLabel: t('common.delete'),
      destructive: true
    });
    if (!ok) return;
    try {
      const { values } = await deleteCustomField(field.id);
      toast.success(t('customFields.deleted', { name: fieldLabel(field, language.locale), count: values }));
      await reload();
    } catch (e) {
      toast.error(t('customFields.notDeleted'), { description: (e as Error).message });
    }
  }

  function download(text: string, name: string) {
    const blob = new Blob([text], { type: 'application/yaml' });
    const link = document.createElement('a');
    link.href = URL.createObjectURL(blob);
    link.download = `${name}-${new Date().toISOString().slice(0, 10)}.yaml`;
    link.click();
    URL.revokeObjectURL(link.href);
  }

  /** Paket der Tabellen der Module: Felder, Regeln, Prüfungen, Ansichten - ohne Werte. */
  async function exportFields() {
    const fields = moduleTables.flatMap((table) => table.fields);
    const checks = moduleTables.flatMap((table) => (table.checks ?? []).map((check) => ({ ...check, table: table.name })));
    const custom = new Set(fieldTables.filter((table) => table.custom).map((table) => table.name));
    const views = (await loadSharedViews().catch(() => [])).filter((view) => !custom.has(view.list));
    download(toYaml(fields, checks, views), 'zusatzfelder');
  }

  async function importFields(event: Event) {
    const input = event.currentTarget as HTMLInputElement;
    const file = input.files?.[0];
    input.value = '';
    if (!file) return;
    const result = parseYaml(await file.text());
    if (!result.ok) {
      toast.error(t('customFields.yaml.failed'), { description: t(result.key, result.params) });
      return;
    }
    try {
      const { created, updated, checks, views } = await importCustomFields(result.fields, result.checks, result.views);
      toast.success(t('customFields.yaml.done', { created, updated }), {
        description: checks || views ? t('customFields.yaml.doneMore', { checks, views }) : undefined
      });
      await reload();
    } catch (e) {
      toast.error(t('customFields.yaml.failed'), { description: (e as Error).message });
    }
  }

  /** Paket der eigenen Tabellen: Tabellen samt Feldern, Regeln, Prüfungen und Ansichten. */
  async function exportTables() {
    const names = new Set((tables ?? []).map((table) => table.name));
    const own = fieldTables.filter((entry) => names.has(entry.name));
    const fields = own.flatMap((entry) => entry.fields);
    const checks = own.flatMap((entry) => (entry.checks ?? []).map((check) => ({ ...check, table: entry.name })));
    const views = (await loadSharedViews().catch(() => [])).filter((view) => names.has(view.list));
    download(toTablesYaml(tables ?? [], fields, checks, views), 'eigene-tabellen');
  }

  async function importTables(event: Event) {
    const input = event.currentTarget as HTMLInputElement;
    const file = input.files?.[0];
    input.value = '';
    if (!file) return;
    const result = parseTablesYaml(await file.text());
    if (!result.ok) {
      toast.error(t('customTables.yaml.failed'), { description: t(result.key, result.params) });
      return;
    }
    try {
      const done = await importCustomTables(result.tables, result.fields, result.checks, result.views);
      toast.success(t('customTables.yaml.done', { tables: done.tables_created + done.tables_updated, fields: done.created + done.updated }));
      await reload();
    } catch (e) {
      toast.error(t('customTables.yaml.failed'), { description: (e as Error).message });
    }
  }

  function fieldCount(count: number): string {
    return count ? t('customTables.fieldCount', { count }) : t('customTables.noFields');
  }

  function moduleMeta(table: CustomFieldTable): string {
    const parts = [moduleLabel(table.module), fieldCount(table.fields.length)];
    if (table.checks?.length) parts.push(t('customTables.checkCount', { count: table.checks.length }));
    return parts.join(' · ');
  }

  function meta(table: CustomTableInfo): string {
    return [t('customTables.records', { count: table.records ?? 0 }), fieldCount(fieldsOf(table.name).length)].join(' · ');
  }

  function access(groups: string[] | undefined): string {
    const mode = accessModeOf(groups);
    return mode === 'groups' ? (groups ?? []).join(', ') : t(`customTables.access.${mode}`);
  }

  const kindLabel = (field: CustomField) => t(`customFields.kind.${field.kind}`);
</script>

{#if error}
  <Alert variant="destructive"><AlertDescription>{t('customTables.loadFailed', { error })}</AlertDescription></Alert>
{:else if !tables}
  <div class="space-y-3"><Skeleton class="h-24 w-full" /><Skeleton class="h-40 w-full" /></div>
{:else if only}
  <!-- Eine Tabelle: bei einer eigenen zuerst Name und Rechte, dann Felder, Regeln, Prüfungen. -->
  <div class="space-y-8">
    {#if onlyTable}
      {@const table = onlyTable}
      <SettingsSection title={t('customTables.detail.title')} description={t('customTables.detail.description')}>
        <dl class="grid gap-x-6 gap-y-3 text-sm sm:grid-cols-3">
          <div class="space-y-1.5">
            <dt class="text-muted-foreground">{t('customTables.name')}</dt>
            <dd class="flex items-center gap-1.5 font-mono">
              {table.name}
              {#if !table.in_menu}
                <Hint text={t('customTables.hiddenInMenu')}><EyeOff size={14} class="shrink-0 text-muted-foreground" aria-label={t('customTables.hiddenInMenu')} /></Hint>
              {/if}
            </dd>
          </div>
          <div class="space-y-1.5">
            <dt class="text-muted-foreground">{t('customTables.read')}</dt>
            <dd>{access(table.read_groups)}</dd>
          </div>
          <div class="space-y-1.5">
            <dt class="text-muted-foreground">{t('customTables.write')}</dt>
            <dd>{access(table.write_groups)}</dd>
          </div>
        </dl>
        <div class="flex flex-wrap gap-2">
          <Button size="sm" variant="outline" onclick={() => open(table)}><Pencil />{t('customTables.edit')}</Button>
          <Button size="sm" variant="outline" href={tableHref(table)}><ArrowUpRight />{t('customTables.open')}</Button>
          <Button size="sm" variant="ghost" class="text-destructive" onclick={() => (deleting = table)}><Trash2 />{t('customTables.delete')}</Button>
        </div>
      </SettingsSection>
    {/if}
    {#if onlyTable || onlyFieldTable}
      <CustomFieldsSettings only={only} onchange={reload} />
    {:else}
      <p class="text-sm text-muted-foreground">{t('data.notFound')}</p>
    {/if}
  </div>
{:else}
  <div class="space-y-8">
    <!-- Zuerst: ruhende Felder sind ein Hinweis, den man nach einem Update sehen soll. -->
    {#if resting.length}
      <SettingsSection title={t('customFields.resting.title')} description={t('customFields.resting.description')}>
        {#each resting as entry (entry.table)}
          <div class="space-y-1.5">
            <p class="flex flex-wrap items-center gap-2 text-sm">
              <span class="font-mono">{entry.table}</span>
              <Badge variant="outline">
                {entry.reason === 'disabled' ? t('customFields.resting.disabled', { module: entry.module }) : t('customFields.resting.removed')}
              </Badge>
            </p>
            <ul class="divide-y rounded-md border bg-muted/40">
              {#each entry.fields as field (field.id)}
                <li class="flex items-center gap-2 px-3 py-2">
                  <div class="min-w-0 flex-1">
                    <span class="block truncate text-sm font-medium">{fieldLabel(field, language.locale)}</span>
                    <span class="block truncate text-xs text-muted-foreground">
                      <span class="font-mono">{field.name}</span> · {kindLabel(field)} · {t('customFields.resting.values', { count: field.values })}
                    </span>
                  </div>
                  <Hint text={t('common.delete')}>
                    <Button size="icon-sm" variant="ghost" class="text-destructive" onclick={() => removeField(field)} aria-label={t('common.delete')}><Trash2 /></Button>
                  </Hint>
                </li>
              {/each}
            </ul>
          </div>
        {/each}
      </SettingsSection>
    {/if}

    <SettingsSection title={t('customTables.moduleTables')} description={t('customTables.moduleTables.description')}>
      {#if moduleTables.length === 0}
        <p class="text-sm text-muted-foreground">{t('customFields.noTables')}</p>
      {:else}
        <ul class="divide-y rounded-md border bg-muted/40">
          {#each moduleTables as table (table.name)}
            <li>
              <a href={href(table.name)} class="flex items-center gap-2 px-3 py-2 transition-colors hover:bg-accent/60">
                <span class="min-w-0 flex-1">
                  <span class="block truncate text-sm font-medium">{t(table.label)}</span>
                  <span class="block truncate text-xs text-muted-foreground">{moduleMeta(table)}</span>
                </span>
                <ChevronRight size={16} class="shrink-0 text-muted-foreground" aria-hidden="true" />
              </a>
            </li>
          {/each}
        </ul>
      {/if}
    </SettingsSection>

    <SettingsSection title={t('customTables.own')} description={t('customTables.description')}>
      {#if tables.length === 0}
        <p class="text-sm text-muted-foreground">{t('customTables.empty')}</p>
      {:else}
        <ul class="divide-y rounded-md border bg-muted/40">
          {#each tables as table (table.id)}
            {@const Icon = icon(table.icon)}
            <li class="flex items-center gap-1 pr-1 transition-colors hover:bg-accent/60">
              <a href={href(table.name)} class="flex min-w-0 flex-1 items-center gap-2 py-2 pl-3">
                <Icon size={16} class="shrink-0 text-muted-foreground max-sm:hidden" aria-hidden="true" />
                <span class="min-w-0 flex-1">
                  <span class="flex items-center gap-2 text-sm font-medium">
                    <span class="truncate">{table.plural}</span>
                    {#if !table.in_menu}
                      <Hint text={t('customTables.hiddenInMenu')}><EyeOff size={14} class="shrink-0 text-muted-foreground" aria-label={t('customTables.hiddenInMenu')} /></Hint>
                    {/if}
                  </span>
                  <span class="block truncate text-xs text-muted-foreground"><span class="font-mono">{table.name}</span> · {meta(table)}</span>
                </span>
              </a>
              <Hint text={t('customTables.open')}>
                <Button size="icon-sm" variant="ghost" href={tableHref(table)} aria-label={t('customTables.open')}><ArrowUpRight /></Button>
              </Hint>
              <ChevronRight size={16} class="mx-1.5 shrink-0 text-muted-foreground" aria-hidden="true" />
            </li>
          {/each}
        </ul>
      {/if}
      <div class="flex flex-wrap gap-2">
        <Button size="sm" onclick={() => open(null)}><Plus />{t('customTables.create')}</Button>
      </div>
    </SettingsSection>

    <!-- Ein Paket je Art: die Felder an den Tabellen der Module, die eigenen Tabellen samt Feldern. -->
    <SettingsSection title={t('customTables.yaml.title')}>
      <div class="space-y-4">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <p class="flex items-center gap-1 text-sm font-medium">{t('customTables.moduleTables')}<InfoHint text={t('customFields.yaml.description')} /></p>
          <div class="flex flex-wrap gap-2">
            <Button size="sm" variant="outline" onclick={exportFields} disabled={!moduleTables.some((table) => table.fields.length)}>
              <Download />{t('customFields.yaml.export')}
            </Button>
            <Button size="sm" variant="outline" onclick={() => fieldsInput?.click()}><Upload />{t('customFields.yaml.import')}</Button>
            <input bind:this={fieldsInput} type="file" accept=".yaml,.yml,application/yaml,text/yaml" class="hidden" onchange={importFields} />
          </div>
        </div>
        <div class="flex flex-wrap items-center justify-between gap-2">
          <p class="flex items-center gap-1 text-sm font-medium">{t('customTables.own')}<InfoHint text={t('customTables.yaml.description')} /></p>
          <div class="flex flex-wrap gap-2">
            <Button size="sm" variant="outline" onclick={exportTables} disabled={!tables.length}><Download />{t('customTables.yaml.export')}</Button>
            <Button size="sm" variant="outline" onclick={() => tablesInput?.click()}><Upload />{t('customTables.yaml.import')}</Button>
            <input bind:this={tablesInput} type="file" accept=".yaml,.yml,application/yaml,text/yaml" class="hidden" onchange={importTables} />
          </div>
        </div>
      </div>
    </SettingsSection>
  </div>
{/if}

<CustomTableSheet bind:open={sheetOpen} table={editing} fields={fieldsOf(editing?.name)} {groups} onsaved={() => reload()} />
{#if deleting}
  <DeleteTableDialog table={deleting} {busy} onconfirm={remove} oncancel={() => (deleting = null)} />
{/if}
