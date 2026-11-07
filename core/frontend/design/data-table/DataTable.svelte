<script lang="ts" generics="T">
  import type { Snippet } from 'svelte';
  import PillButton from '#core/design/PillButton.svelte';
  import SelectionPill from '#core/design/SelectionPill.svelte';
  import { page } from '$app/state';
  import { goto } from '$app/navigation';
  import { toast } from 'svelte-sonner';
  import { ArrowDown, ArrowUp, Bookmark, Check, Columns3, Download, Filter, RotateCcw, Search, Trash2, X } from '@lucide/svelte';
  import InfoHint from '#core/design/InfoHint.svelte';
  import Hint from '#core/design/Hint.svelte';
  import { Label } from '#core/design/ui/label/index.ts';
  import { Switch } from '#core/design/ui/switch/index.ts';
  import { canExport, currentUser } from '#core/auth/auth.ts';
  import { downloadList, type ExportColumn } from '#core/api/imports.ts';
  import * as DropdownMenu from '#core/design/ui/dropdown-menu/index.ts';
  import { LIST_KEY, createView, deleteView, isActive, loadViews, viewQuery, type SavedView } from '#core/api/savedViews.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Checkbox } from '#core/design/ui/checkbox/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import * as Popover from '#core/design/ui/popover/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import * as Table from '#core/design/ui/table/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { companyColor } from '#core/api/companies.ts';
  import { companies } from '#core/shell/companies.svelte.ts';
  import {
    activeChips,
    activeCount,
    fromSearchParams,
    isRange,
    toSearchParams,
    withFilter,
    withoutMenuFilters,
    type FilterDef,
    type FilterValue,
    type TableConfig,
    type TableState
  } from './dataTable';

  /**
   * Eine Liste, wie alle Listen aussehen: Titel mit Anzahl, Leiste mit Suche,
   * „Filter (n)“ und Spaltenwahl, die Tabelle, Blättern. Die Seite liefert die
   * Spalten, die Filter (`config`), das Laden (`load`) und die Zellen (`cell`).
   *
   * Der Zustand steht in der Adresse: jeder Wechsel schreibt sie, jeder
   * Adresswechsel (auch Zurück) lädt neu. Welche Spalten man sieht, merkt sich
   * der Browser je Liste (`storageKey`).
   *
   * Gespeicherte Ansichten (Core 1.3.4): Adresse und ausgeblendete Spalten unter einem Namen, am
   * Server (`/api/views`) - persönlich oder, als Admin, für alle. Sie stehen als Auswahl über der
   * Liste; ein Klick setzt Adresse und Spalten, ein zweiter Klick nimmt die Ansicht zurück.
   *
   * Export (Core 1.3.8): mit `exportTable` ein Knopf „Exportieren“ (CSV, Excel) - die gefilterte Liste
   * ohne Blättern, am Server erzeugt (`/api/export`), nur mit dem Recht „Daten exportieren“.
   */

  interface Column {
    id: string;
    label: string;
    /** Spalte, nach der sortiert wird - fehlt sie, ist der Kopf nicht klickbar. */
    sort?: string;
    class?: string;
  }

  let {
    title,
    hint,
    config,
    columns,
    load,
    key,
    cell,
    onrowclick,
    storageKey,
    defaultHidden = [],
    actions,
    selectable = false,
    bulk,
    searchPlaceholder,
    exportTable,
    exportColumns,
    exportName
  }: {
    title: string;
    hint?: string;
    config: TableConfig;
    columns: Column[];
    load: (view: TableState) => Promise<{ rows: T[]; total: number }>;
    key: (row: T) => string;
    cell: Snippet<[T, string]>;
    onrowclick?: (row: T) => void;
    storageKey: string;
    defaultHidden?: string[];
    actions?: Snippet;
    selectable?: boolean;
    /** Die Leiste über der Tabelle, solange etwas ausgewählt ist: Auswahl und „fertig“ (leert und lädt neu). */
    bulk?: Snippet<[string[], () => Promise<void>]>;
    searchPlaceholder?: string;
    /** Die Tabelle von `/api/db`, aus der exportiert wird - ohne gibt es keinen Export. */
    exportTable?: string;
    /** Spalten und Überschriften der Datei - ohne alle Spalten der Tabelle. */
    exportColumns?: ExportColumn[];
    /** Name der Datei ohne Endung. */
    exportName?: string;
  } = $props();

  let exporting = $state(false);
  async function exportAs(format: 'csv' | 'xlsx') {
    if (!exportTable) return;
    exporting = true;
    try {
      await downloadList(exportTable, view, config, { format, columns: exportColumns, filename: exportName });
    } catch (e) {
      toast.error(t('datatable.export.failed'), { description: (e as Error).message });
    } finally {
      exporting = false;
    }
  }

  const COMPANY_COLUMN = 'company_name';

  let view = $state<TableState>({ q: '', filters: {}, sort: { column: '', ascending: true }, page: 0 });
  /** Die Filter im Menü „Filter“ - die mit `chip` stehen als Chip über der Liste. */
  let menuFilters = $derived(config.filters.filter((def) => !def.chip));
  let chips = $derived(activeChips(view, config));
  let rows = $state<T[]>([]);
  let total = $state(0);
  let loading = $state(true);
  let searchText = $state('');
  let filterOpen = $state(false);
  let selected = $state<Set<string>>(new Set());
  /**
   * Was man selbst aus- oder eingeblendet hat - und welche Spalten es dabei gab. Eine Spalte,
   * die später dazukommt (ein neues Zusatzfeld), folgt `defaultHidden`, statt einfach sichtbar
   * zu sein, nur weil sie in der gemerkten Liste fehlt.
   */
  let stored = $state(readStored());
  let hidden = $derived<Set<string>>(
    stored ? new Set([...stored.hidden, ...defaultHidden.filter((id) => isNew(id))]) : new Set(defaultHidden)
  );

  /** Kam die Spalte nach dem letzten Umschalten dazu? Ohne gemerkte Liste (ältere Fassung) gilt
   *  das für die Zusatzfelder - sie heißen immer `x_…` und kommen nachträglich. */
  function isNew(id: string): boolean {
    if (!stored) return true;
    return stored.known ? !stored.known.has(id) : id.startsWith('x_');
  }

  // --- Gespeicherte Ansichten ---
  let views = $state<SavedView[]>([]);
  let viewsOpen = $state(false);
  let viewName = $state('');
  let viewShared = $state(false);
  let viewSaving = $state(false);
  let viewsEnabled = $derived(LIST_KEY.test(storageKey));
  let currentQuery = $derived(viewQuery(page.url.searchParams));
  let activeView = $derived(views.find((v) => isActive(v, currentQuery, hidden)));

  $effect(() => {
    if (!viewsEnabled) return;
    const key = storageKey;
    void loadViews(key)
      .then((found) => {
        if (key === storageKey) views = found;
      })
      .catch(() => (views = []));
  });

  function rememberHidden(next: Set<string>) {
    const known = new Set([...(stored?.known ?? []), ...allColumns.map((c) => c.id)]);
    stored = { hidden: next, known };
    try {
      localStorage.setItem(`datatable:${storageKey}`, JSON.stringify([...next]));
      localStorage.setItem(`datatable:${storageKey}:known`, JSON.stringify([...known]));
    } catch {
      /* privates Fenster - dann eben nur für diese Sitzung */
    }
  }

  function openView(view: SavedView) {
    if (activeView?.id === view.id) {
      goto(page.url.pathname, { reset: false });
      return;
    }
    rememberHidden(new Set(view.hidden.filter((id) => allColumns.some((c) => c.id === id))));
    goto(view.query ? `?${view.query}` : page.url.pathname, { reset: false });
  }

  async function saveView(event: SubmitEvent) {
    event.preventDefault();
    const name = viewName.trim();
    if (!name) return;
    viewSaving = true;
    try {
      const view = await createView({ list: storageKey, name, query: currentQuery, hidden: [...hidden], shared: viewShared });
      views = [...views.filter((v) => v.shared), ...(view.shared ? [view] : []), ...views.filter((v) => !v.shared), ...(view.shared ? [] : [view])];
      toast.success(t('datatable.views.saved', { name }));
      viewName = '';
      viewShared = false;
      viewsOpen = false;
    } catch (e) {
      toast.error(t('datatable.views.notSaved'), { description: (e as Error).message });
    } finally {
      viewSaving = false;
    }
  }

  async function removeView(view: SavedView) {
    try {
      await deleteView(view.id);
      views = views.filter((v) => v.id !== view.id);
      toast.success(t('datatable.views.deleted', { name: view.name }));
    } catch (e) {
      toast.error(t('datatable.views.notDeleted'), { description: (e as Error).message });
    }
  }

  /**
   * Unter „Alle“ (mehrere Unternehmen, Core 1.3.5) eine Spalte „Unternehmen“ hinter der ersten - von
   * selbst, wenn die Zeilen ein Unternehmen tragen (`company_name` aus `/api/db`, `company_scoped`).
   */
  $effect(() => companies.ensure());
  let withCompany = $derived(
    companies.all &&
      !columns.some((c) => c.id === COMPANY_COLUMN) &&
      rows.some((row) => typeof row === 'object' && row !== null && COMPANY_COLUMN in row)
  );
  let allColumns = $derived<Column[]>(
    withCompany ? [...columns.slice(0, 1), { id: COMPANY_COLUMN, label: t('companies.column') }, ...columns.slice(1)] : columns
  );
  let pages = $derived(Math.max(1, Math.ceil(total / config.pageSize)));
  let visible = $derived(allColumns.filter((c) => !hidden.has(c.id)));
  let filtered = $derived(activeCount(view) > 0 || view.q !== '');
  let allSelected = $derived(rows.length > 0 && rows.every((r) => selected.has(key(r))));
  let someSelected = $derived(rows.some((r) => selected.has(key(r))) && !allSelected);

  function readStored(): { hidden: Set<string>; known: Set<string> | null } | null {
    try {
      const raw = localStorage.getItem(`datatable:${storageKey}`);
      if (!raw) return null;
      const known = localStorage.getItem(`datatable:${storageKey}:known`);
      // Ohne Liste der bekannten Spalten (ältere Fassung): wie bisher, alles Gemerkte gilt.
      return { hidden: new Set(JSON.parse(raw)), known: known ? new Set(JSON.parse(known)) : null };
    } catch {
      return null;
    }
  }

  function toggleColumn(id: string) {
    const next = new Set(hidden);
    if (next.has(id)) next.delete(id);
    else next.add(id);
    rememberHidden(next);
  }

  $effect(() => {
    const next = fromSearchParams(page.url.searchParams, config);
    view = next;
    searchText = next.q;
    void run(next);
  });

  let generation = 0;
  async function run(s: TableState) {
    const mine = ++generation;
    loading = true;
    try {
      const result = await load(s);
      // Eine spätere Anfrage hat diese überholt - ihr Ergebnis gilt.
      if (mine !== generation) return;
      rows = result.rows;
      total = result.total;
      const keys = new Set(result.rows.map(key));
      selected = new Set([...selected].filter((id) => keys.has(id)));
    } catch (e) {
      if (mine === generation) toast.error(t('datatable.loadFailed', { error: (e as Error).message }));
    } finally {
      if (mine === generation) loading = false;
    }
  }

  function apply(next: TableState) {
    const query = toSearchParams(next, config).toString();
    goto(query ? `?${query}` : page.url.pathname, { reset: false });
  }

  function setFilter(def: FilterDef, value: FilterValue | undefined) {
    apply(withFilter(view, def.key, value));
  }

  let searchTimer: ReturnType<typeof setTimeout>;
  function onSearch() {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(() => apply({ ...view, q: searchText, page: 0 }), 300);
  }

  function sortBy(column: string) {
    const ascending = view.sort.column === column ? !view.sort.ascending : true;
    apply({ ...view, sort: { column, ascending }, page: 0 });
  }

  function toggleOption(def: FilterDef, option: string) {
    const current = (view.filters[def.key] as string[] | undefined) ?? [];
    setFilter(def, current.includes(option) ? current.filter((v) => v !== option) : [...current, option]);
  }

  function rangeOf(def: FilterDef) {
    const value = view.filters[def.key];
    return isRange(value) ? value : { from: '', to: '' };
  }

  function single(def: FilterDef) {
    const value = view.filters[def.key];
    return typeof value === 'string' ? value : '';
  }

  function toggleAll() {
    selected = allSelected ? new Set() : new Set(rows.map(key));
  }

  function toggleRow(id: string) {
    const next = new Set(selected);
    if (next.has(id)) next.delete(id);
    else next.add(id);
    selected = next;
  }

  async function done() {
    selected = new Set();
    await run(view);
  }

  const selectClass = 'h-9 w-full rounded-md border border-input bg-background px-3 text-sm';
</script>

<div class="space-y-4">
  <div class="flex flex-wrap items-center justify-between gap-2">
    <div class="space-y-1">
      <h1 class="flex items-center gap-1 text-2xl font-bold tracking-tight">
        {title}{#if hint}<InfoHint text={hint} />{/if}
      </h1>
      <p class="text-sm text-muted-foreground">
        {t(total === 1 ? 'datatable.count.one' : 'datatable.count.other', { count: total })}
      </p>
    </div>
    {#if actions}<div class="flex flex-wrap gap-2">{@render actions()}</div>{/if}
  </div>

  <div class="flex flex-wrap items-center gap-2">
    <div class="relative min-w-56 flex-1">
      <Search size={16} class="pointer-events-none absolute left-2.5 top-2.5 text-muted-foreground" />
      <Input class="pl-8" placeholder={searchPlaceholder ?? t('datatable.search')} bind:value={searchText} oninput={onSearch} />
    </div>

    {#if menuFilters.length}
      <Popover.Root bind:open={filterOpen}>
        <Popover.Trigger>
          {#snippet child({ props })}
            <Button {...props} variant="outline">
              <Filter size={16} class="mr-1" />{t('datatable.filter')}{#if activeCount(view, config)}&nbsp;({activeCount(view, config)}){/if}
            </Button>
          {/snippet}
        </Popover.Trigger>
        <Popover.Content class="max-h-[70vh] w-80 space-y-4 overflow-y-auto">
          {#each menuFilters as def (def.key)}
            <div class="space-y-1.5">
              <p class="text-sm font-medium">{def.label}</p>
              {#if def.kind === 'choice'}
                <div class="max-h-40 space-y-1 overflow-y-auto">
                  {#each def.options as option (option.value)}
                    <label class="flex items-center gap-2 text-sm">
                      <Checkbox
                        checked={((view.filters[def.key] as string[] | undefined) ?? []).includes(option.value)}
                        onCheckedChange={() => toggleOption(def, option.value)}
                      />
                      {option.label}
                    </label>
                  {/each}
                </div>
              {:else if def.kind === 'select'}
                <select class={selectClass} value={single(def)} onchange={(e) => setFilter(def, e.currentTarget.value)}>
                  <option value="">{t('datatable.any')}</option>
                  {#each def.options as option (option.value)}<option value={option.value}>{option.label}</option>{/each}
                </select>
              {:else if def.kind === 'boolean' || def.kind === 'empty'}
                <select class={selectClass} value={single(def)} onchange={(e) => setFilter(def, e.currentTarget.value)}>
                  <option value="">{t('datatable.any')}</option>
                  {#if def.kind === 'boolean'}
                    <option value="true">{t('datatable.yes')}</option>
                    <option value="false">{t('datatable.no')}</option>
                  {:else}
                    <option value="filled">{def.labels?.filled ?? t('datatable.filled')}</option>
                    <option value="empty">{def.labels?.empty ?? t('datatable.empty')}</option>
                  {/if}
                </select>
              {:else if def.kind === 'text'}
                <Input value={single(def)} onchange={(e) => setFilter(def, e.currentTarget.value)} />
              {:else}
                <div class="grid grid-cols-2 gap-2">
                  {#each ['from', 'to'] as const as end (end)}
                    <label class="space-y-1 text-xs text-muted-foreground">
                      {t(`datatable.${end}`)}
                      <Input
                        type={def.kind === 'date' ? 'date' : 'number'}
                        value={rangeOf(def)[end]}
                        onchange={(e) => setFilter(def, { ...rangeOf(def), [end]: e.currentTarget.value })}
                      />
                    </label>
                  {/each}
                </div>
              {/if}
            </div>
          {/each}
          <Button
            size="sm"
            variant="ghost"
            onclick={() => {
              filterOpen = false;
              apply(withoutMenuFilters(view, config));
            }}
          >
            <RotateCcw size={14} class="mr-1" />{t('datatable.reset')}
          </Button>
        </Popover.Content>
      </Popover.Root>
    {/if}

    <Popover.Root>
      <Popover.Trigger>
        {#snippet child({ props })}
          <Button {...props} variant="outline"><Columns3 size={16} class="mr-1" />{t('datatable.columns')}</Button>
        {/snippet}
      </Popover.Trigger>
      <Popover.Content class="max-h-[70vh] w-56 space-y-1.5 overflow-y-auto">
        {#each allColumns as column (column.id)}
          <label class="flex items-center gap-2 text-sm">
            <Checkbox checked={!hidden.has(column.id)} onCheckedChange={() => toggleColumn(column.id)} />
            {column.label}
          </label>
        {/each}
      </Popover.Content>
    </Popover.Root>

    {#if exportTable && $canExport}
      <DropdownMenu.Root>
        <DropdownMenu.Trigger>
          {#snippet child({ props })}
            <Button {...props} variant="outline" disabled={exporting}><Download size={16} class="mr-1" />{t('datatable.export')}</Button>
          {/snippet}
        </DropdownMenu.Trigger>
        <DropdownMenu.Content align="end" class="w-48">
          <DropdownMenu.Item onclick={() => exportAs('xlsx')}>{t('datatable.export.xlsx')}</DropdownMenu.Item>
          <DropdownMenu.Item onclick={() => exportAs('csv')}>{t('datatable.export.csv')}</DropdownMenu.Item>
        </DropdownMenu.Content>
      </DropdownMenu.Root>
    {/if}

    {#if viewsEnabled}
      <Popover.Root bind:open={viewsOpen}>
        <Popover.Trigger>
          {#snippet child({ props })}
            <Button {...props} variant="outline"><Bookmark size={16} class="mr-1" />{t('datatable.views')}</Button>
          {/snippet}
        </Popover.Trigger>
        <Popover.Content class="max-h-[70vh] w-72 space-y-4 overflow-y-auto">
          {#if views.length}
            <ul class="space-y-1">
              {#each views as view (view.id)}
                <li class="flex items-center gap-1">
                  <button type="button" class="flex min-w-0 flex-1 items-center gap-2 rounded-md px-2 py-1.5 text-left text-sm hover:bg-muted"
                          onclick={() => { viewsOpen = false; openView(view); }}>
                    <Check size={14} class="shrink-0 {activeView?.id === view.id ? '' : 'invisible'}" aria-hidden="true" />
                    <span class="truncate">{view.name}</span>
                    {#if view.shared}<span class="shrink-0 text-xs text-muted-foreground">{t('datatable.views.shared')}</span>{/if}
                  </button>
                  {#if view.can_edit}
                    <Hint text={t('datatable.views.delete')}>
                      <Button size="icon-sm" variant="ghost" class="text-destructive" onclick={() => removeView(view)} aria-label={t('datatable.views.delete')}><Trash2 /></Button>
                    </Hint>
                  {/if}
                </li>
              {/each}
            </ul>
          {/if}
          <form class="space-y-2" onsubmit={saveView}>
            <Label for="view-name-{storageKey}" class="inline-flex items-center gap-1.5">{t('datatable.views.name')}<InfoHint text={t('datatable.views.hint')} /></Label>
            <Input id="view-name-{storageKey}" bind:value={viewName} maxlength={80} placeholder={t('datatable.views.placeholder')} />
            {#if $currentUser?.is_staff}
              <div class="flex items-center justify-between gap-2">
                <Label for="view-shared-{storageKey}" class="text-sm font-normal">{t('datatable.views.forAll')}</Label>
                <Switch id="view-shared-{storageKey}" checked={viewShared} onCheckedChange={(v: boolean) => (viewShared = v)} />
              </div>
            {/if}
            <Button type="submit" size="sm" variant="outline" disabled={viewSaving || !viewName.trim()}>{t('datatable.views.save')}</Button>
          </form>
        </Popover.Content>
      </Popover.Root>
    {/if}
  </div>

  {#if chips.length}
    <ul class="flex flex-wrap gap-2" aria-label={t('datatable.chips')}>
      {#each chips as chip (chip.def.key)}
        <li class="inline-flex max-w-full items-center gap-1 rounded-full border bg-muted/40 py-0.5 pr-0.5 pl-3 text-sm" data-filter-chip={chip.def.key}>
          <span class="truncate"><span class="text-muted-foreground">{chip.def.label}:</span> {chip.label}</span>
          <Hint text={t('datatable.chip.remove')}>
            <Button size="icon-xs" variant="ghost" class="size-6 rounded-full" aria-label={t('datatable.chip.removeNamed', { name: chip.def.label })} onclick={() => setFilter(chip.def, undefined)}>
              <X />
            </Button>
          </Hint>
        </li>
      {/each}
    </ul>
  {/if}

  {#if views.length}
    <div class="relative flex flex-wrap gap-2" role="group" aria-label={t('datatable.views')}>
      <SelectionPill />
      {#each views as view (view.id)}
        <PillButton pressed={activeView?.id === view.id} onclick={() => openView(view)}>{view.name}</PillButton>
      {/each}
    </div>
  {/if}

  {#if selectable && selected.size && bulk}
    <div class="flex flex-wrap items-center gap-2 rounded-md border bg-muted/40 p-2 text-sm">
      <span class="font-medium">{t('datatable.selected', { count: selected.size })}</span>
      {@render bulk([...selected], done)}
      <Button size="sm" variant="ghost" onclick={() => (selected = new Set())}>{t('datatable.clearSelection')}</Button>
    </div>
  {/if}

  <div class="overflow-x-auto rounded-lg border bg-card">
    <Table.Root>
      <Table.Header>
        <Table.Row>
          {#if selectable}
            <Table.Head class="w-8">
              <Checkbox checked={allSelected} indeterminate={someSelected} onCheckedChange={toggleAll} aria-label={t('datatable.selectAll')} />
            </Table.Head>
          {/if}
          {#each visible as column (column.id)}
            <Table.Head class="whitespace-nowrap">
              {#if column.sort}
                <button class="inline-flex items-center gap-1" onclick={() => sortBy(column.sort!)}>
                  {column.label}
                  {#if view.sort.column === column.sort}
                    {#if view.sort.ascending}<ArrowUp size={12} />{:else}<ArrowDown size={12} />{/if}
                  {/if}
                </button>
              {:else}
                {column.label}
              {/if}
            </Table.Head>
          {/each}
        </Table.Row>
      </Table.Header>
      <Table.Body>
        {#if loading && rows.length === 0}
          {#each [1, 2, 3, 4, 5] as i (i)}
            <Table.Row>
              <Table.Cell colspan={visible.length + (selectable ? 1 : 0)}><Skeleton class="h-5 w-full" /></Table.Cell>
            </Table.Row>
          {/each}
        {:else if rows.length === 0}
          <Table.Row>
            <Table.Cell colspan={visible.length + (selectable ? 1 : 0)} class="py-8 text-center text-muted-foreground">
              {filtered ? t('datatable.nothingFiltered') : t('datatable.nothing')}
            </Table.Cell>
          </Table.Row>
        {:else}
          {#each rows as row (key(row))}
            <Table.Row
              class="transition-opacity duration-150 {onrowclick ? 'cursor-pointer' : ''} {loading ? 'opacity-60' : ''}"
              data-view={selected.has(key(row)) ? 'selected' : undefined}
              onclick={() => onrowclick?.(row)}
            >
              {#if selectable}
                <Table.Cell onclick={(e: MouseEvent) => e.stopPropagation()}>
                  <Checkbox checked={selected.has(key(row))} onCheckedChange={() => toggleRow(key(row))} aria-label={t('datatable.select')} />
                </Table.Cell>
              {/if}
              {#each visible as column (column.id)}
                <Table.Cell class={column.class}>
                  {#if withCompany && column.id === COMPANY_COLUMN}
                    {@const company = companies.byId((row as Record<string, unknown>).company_id)}
                    <span class="inline-flex items-center gap-1.5 whitespace-nowrap">
                      <span class="size-2 shrink-0 rounded-full" style:background-color={companyColor(company?.color)} aria-hidden="true"></span>
                      {String((row as Record<string, unknown>)[COMPANY_COLUMN] ?? '')}
                    </span>
                  {:else}
                    {@render cell(row, column.id)}
                  {/if}
                </Table.Cell>
              {/each}
            </Table.Row>
          {/each}
        {/if}
      </Table.Body>
    </Table.Root>
  </div>

  {#if pages > 1}
    <div class="flex items-center justify-between text-sm text-muted-foreground">
      <span>{t('datatable.page', { page: view.page + 1, pages })}</span>
      <div class="flex gap-2">
        <Button size="sm" variant="outline" disabled={view.page === 0} onclick={() => apply({ ...view, page: view.page - 1 })}>
          {t('common.back')}
        </Button>
        <Button size="sm" variant="outline" disabled={view.page + 1 >= pages} onclick={() => apply({ ...view, page: view.page + 1 })}>
          {t('common.next')}
        </Button>
      </div>
    </div>
  {/if}
</div>
