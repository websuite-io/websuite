<!--
  Die Startseite im Steckplatz `home` - Kopfzeile mit Seiten, Suche,
  Bearbeiten, und darunter das Raster.

  Die Navigation zwischen den Apps bleibt beim App-Menü der Hülle; hier gibt
  es keine zweite Seitenleiste. Seiten des Dashboards sind Reiter, wie die
  Unterseiten einer App.
-->
<script lang="ts">
  import { BRAND } from '#core/design/brand/brand.ts';
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { requireUser, currentUser } from '#core/auth/auth.ts';
  import PageShell from '#core/shell/PageShell.svelte';
  import { brand } from '#core/design/brand/brandState.svelte.ts';
  import BackgroundImage from '#core/design/brand/BackgroundImage.svelte';
  import { modules } from '#core/shell/registry.svelte.ts';
  import type { RegisteredWidget } from '#core/shell/widgets.ts';
  import BoardTabs from '../components/BoardTabs.svelte';
  import * as DropdownMenu from '#core/design/ui/dropdown-menu/index.ts';
  import { Alert, AlertDescription } from '#core/design/ui/alert/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
  import { Check, Download, FileCode, FileUp, House, LayoutDashboard, LayoutGrid, LayoutTemplate, Link, Package, Pencil, Plus, Search, Trash2 } from '@lucide/svelte';
  import { goto } from '$app/navigation';
  import { windowManager } from '#core/shell/windowManager.svelte.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import DashboardGrid from '../components/DashboardGrid.svelte';
  import DashboardCommand from '../components/DashboardCommand.svelte';
  import WidgetSettingsDialog from '../components/WidgetSettingsDialog.svelte';
  import YamlImportDialog from '../components/YamlImportDialog.svelte';
  import YamlTextDialog from '../components/YamlTextDialog.svelte';
  import TemplatesDialog from '../components/TemplatesDialog.svelte';
  import { DEFAULT_RIGHT, boardFromTemplate, listTemplates, pickDefault, stateFromDefault, type BoardTemplate } from '../lib/templates';
  import { page } from '$app/state';
  import { applyImport, exportYaml, type ImportContext, type ImportReport } from '../lib/yamlFormat';
  import { dashboard } from '../lib/dashboardStore.svelte';
  import { adoptLinks } from '../lib/links';
  import { createLink, type SystemApp } from '#core/api/apps.ts';
  import { systemApps } from '#core/shell/systemApps.svelte.ts';
  import LinkAppDialog from '#core/platform/looks/LinkAppDialog.svelte';
  import {
    addWidget,
    boardFromPreset,
    configureWidget,
    place,
    PRESETS,
    type Board,
    type Placement
  } from '../lib/layout';

  let ready = $state(false);
  let commandOpen = $state(false);
  let commandMode = $state<'search' | 'add'>('search');
  let configuring = $state<Placement | null>(null);
  let renaming = $state(false);
  let importOpen = $state(false);
  let textOpen = $state(false);
  let templatesOpen = $state(false);
  /** Aus der Suche: `/dashboard?vorlage=<id>` öffnet die Vorlagen mit dieser hervorgehoben. */
  let focusTemplate = $state<string | null>(null);
  /** Die Vorgabe der Gruppen dieses Kontos (Dashboard 0.4) - `null`: keine. */
  let defaultTemplate = $state<BoardTemplate | null>(null);

  const isStaff = $derived(Boolean($currentUser?.is_staff));
  const canSetDefault = $derived(isStaff || Boolean($currentUser?.rights?.includes(DEFAULT_RIGHT)));
  /** Was dieses Konto hinzufügen darf. */
  const catalog = $derived(modules.widgets.filter((w) => !w.requires || (w.requires === 'staff' && isStaff)));
  /** Zum Zeichnen alle angemeldeten - auch was nur ein Administrator hinzufügen darf. */
  const byType = $derived(
    new Map<string, RegisteredWidget>(
      modules.widgets.filter((w) => !w.requires || isStaff).map((w) => [w.type, w])
    )
  );
  const board = $derived(dashboard.board);

  /**
   * Der Store, wenn er da ist - gefunden über die Registry, nicht über einen
   * Import: das Dashboard kennt kein anderes Modul, es fragt nur, ob es eine
   * eingeschaltete App „store“ gibt.
   */
  const store = $derived(modules.all.find((m) => m.id === 'store'));

  let linkOpen = $state(false);

  /**
   * „Link hinzufügen“: der Link kommt in die Datenbank (wie im App-Menü und in den Einstellungen)
   * und als App-Kachel aufs Raster (docs/roadmap/v1-3-1/links.md).
   */
  function addLink() {
    linkOpen = true;
  }

  function linkSaved(apps: SystemApp[], created?: string) {
    systemApps.set(apps);
    const widget = byType.get('dashboard.app');
    if (created && widget) add(widget, { app: created });
  }

  /**
   * Alte Link-Kacheln (eigene Adresse in der Kachel) einmal zu Links in der Datenbank machen - im
   * Hintergrund. Die Links legt der erste Durchgang an; übertragen wird dann auf den Stand, den
   * das Dashboard inzwischen hat, damit eine Änderung in der Zwischenzeit nicht verloren geht.
   */
  async function adoptOldLinks() {
    if (!dashboard.state) return;
    const known = new Map(
      (await systemApps.load()).filter((a) => a.origin === 'link' && !a.shared).map((a) => [a.url, a.id] as const)
    );
    try {
      const first = await adoptLinks(dashboard.state, async (link) => {
        const id = (await createLink(link)).created;
        known.set(link.url, id);
        return id;
      }, known);
      if (!first || !dashboard.state) return;
      const next = await adoptLinks(dashboard.state, async () => {
        throw new Error('schon angelegt');
      }, known);
      if (next) dashboard.set(next);
      await systemApps.reload();
    } catch {
      // Nicht erreichbar: beim nächsten Laden noch einmal - die alten Kacheln gehen bis dahin weiter.
    }
  }

  /** „App installieren“: der Store als Fenster über dem Dashboard - ohne Desktop als Seite. */
  function openStore() {
    if (!store) return;
    if (windowManager.available) windowManager.openPage({ href: store.href, title: store.label, icon: store.icon });
    else void goto(store.href);
  }

  onMount(async () => {
    if (!(await requireUser())) return;
    await dashboard.load(catalog, modules.widgetMoves);
    await loadDefault();
    ready = true;
    void adoptOldLinks();
    const wanted = page.url.searchParams.get('vorlage');
    if (wanted) {
      focusTemplate = wanted;
      templatesOpen = true;
    }
  });

  /**
   * Vorgabe je Gruppe: ein Konto ohne eigene Anordnung sieht die Vorgabe seiner Gruppen - ungespeichert,
   * damit es einer geänderten Vorgabe folgt, bis es selbst etwas ändert. Ohne Verbindung bleibt „Übersicht“.
   */
  async function loadDefault() {
    try {
      defaultTemplate = pickDefault(await listTemplates());
    } catch {
      defaultTemplate = null;
    }
    if (dashboard.fresh && defaultTemplate) dashboard.show(stateFromDefault(defaultTemplate, catalog, modules.widgetMoves));
  }

  async function resetToDefault() {
    if (!defaultTemplate) return;
    const ok = await confirmAction({
      title: t('dashboard.templates.resetTitle'),
      description: t('dashboard.templates.resetText', { name: defaultTemplate.name }),
      confirmLabel: t('dashboard.templates.reset'),
      destructive: true
    });
    if (!ok) return;
    dashboard.set(stateFromDefault(defaultTemplate, catalog, modules.widgetMoves));
    if (await dashboard.flush()) toast.success(t('dashboard.templates.resetDone', { name: defaultTemplate.name }));
  }

  /** Eine Vorlage als neue Seite - die Kopie gehört diesem Konto. */
  function useTemplate(template: BoardTemplate) {
    if (!dashboard.state) return;
    const next = boardFromTemplate(template, catalog, modules.widgetMoves);
    dashboard.set({ ...dashboard.state, active: next.id, boards: [...dashboard.state.boards, next] });
    templatesOpen = false;
    toast.success(t('dashboard.templates.used', { name: template.name }));
  }

  function openCommand(mode: 'search' | 'add') {
    commandMode = mode;
    commandOpen = true;
  }

  function onKeydown(event: KeyboardEvent) {
    if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'k') {
      event.preventDefault();
      openCommand('search');
    }
  }

  function add(widget: RegisteredWidget, config?: Record<string, unknown>) {
    if (!board) return;
    const same = (c?: Record<string, unknown>) => JSON.stringify(c ?? {}) === JSON.stringify(config ?? {});
    const name = (config && widget.label?.(config as never)) || t(widget.title);
    if (
      (widget.multiple === false && board.widgets.some((w) => w.type === widget.type)) ||
      (config && board.widgets.some((w) => w.type === widget.type && same(w.config)))
    ) {
      toast.info(t('dashboard.home.exists', { name }));
      return;
    }
    dashboard.updateBoard(addWidget(board, { ...place(widget), ...(config ? { config: { ...config } } : {}) }));
    toast.success(t('dashboard.home.added', { name }));
  }

  function addBoard(preset: string) {
    if (!dashboard.state) return;
    const found = PRESETS.find((p) => p.id === preset);
    const next = boardFromPreset(preset, catalog, found ? t(found.nameKey) : undefined);
    dashboard.set({ ...dashboard.state, active: next.id, boards: [...dashboard.state.boards, next] });
  }

  function selectBoard(id: string) {
    if (!dashboard.state) return;
    dashboard.set({ ...dashboard.state, active: id });
  }

  function rename(board: Board, name: string) {
    renaming = false;
    const trimmed = name.trim();
    if (trimmed && trimmed !== board.name) dashboard.updateBoard({ ...board, name: trimmed });
  }

  async function deleteBoard(board: Board) {
    const state = dashboard.state;
    if (!state || state.boards.length < 2) return;
    const ok = await confirmAction({
      title: t('dashboard.home.deleteTitle', { name: board.name }),
      description: t('dashboard.home.deleteText'),
      confirmLabel: t('dashboard.home.delete'),
      destructive: true
    });
    if (!ok) return;
    const boards = state.boards.filter((b) => b.id !== board.id);
    dashboard.set({ ...state, boards, active: boards[0].id });
  }

  // --- Dashboard als YAML (Dashboard 0.3) ---------------------------------------

  /** Was ein Import nehmen darf: der Katalog dieses Kontos; Module für „nicht installiert oder aus“. */
  const importContext = $derived<ImportContext>({
    widgets: catalog,
    modules: modules.widgets.map((w) => w.module.split('.')[0]),
    pageName: (i) => t('dashboard.yaml.pageNumber', { number: i + 1 })
  });

  /** Herunterladen als `dashboard.yaml` - ohne Geheimnisse (`exportYaml`). */
  function download(only?: string) {
    if (!dashboard.state) return;
    const file = 'dashboard.yaml';
    const blob = new Blob([exportYaml(dashboard.state, byType, only)], { type: 'application/yaml' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = file;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    toast.success(t('dashboard.yaml.exported', { file }));
  }

  async function importBoards(report: ImportReport, mode: 'replace' | 'append') {
    if (mode === 'replace') {
      const ok = await confirmAction({
        title: t('dashboard.yaml.import.replaceTitle'),
        description: t('dashboard.yaml.import.replaceText', { count: report.boards.length }),
        confirmLabel: t('dashboard.yaml.import.replace'),
        destructive: true
      });
      if (!ok) return;
    }
    dashboard.set(applyImport(dashboard.state, report.boards, mode));
    if (!(await dashboard.flush())) return;
    importOpen = false;
    const params = {
      pages: report.boards.length,
      widgets: report.boards.reduce((sum, b) => sum + b.widgets.length, 0),
      skipped: report.skipped.length
    };
    toast.success(t(report.skipped.length ? 'dashboard.yaml.import.doneSkipped' : 'dashboard.yaml.import.done', params));
  }

  async function saveText(next: typeof dashboard.state) {
    if (!next) return;
    dashboard.set(next);
    if (!(await dashboard.flush())) return;
    textOpen = false;
    toast.success(t('dashboard.yaml.text.saved'));
  }

  async function toggleEditing() {
    dashboard.editing = !dashboard.editing;
    if (!dashboard.editing) await dashboard.flush();
  }
</script>

<svelte:window onkeydown={onKeydown} />

<svelte:head>
  <title>{t('shell.dashboard.pageTitle', { brand: BRAND.name })}</title>
</svelte:head>

{#if !brand.overrides.options.background_everywhere}
  <!-- Das Hintergrundbild aus den Einstellungen (Darstellung), hell und dunkel - gilt es
       für alle Apps, zeichnet es die Shell. -->
  <BackgroundImage light={brand.dashboardBackground} dark={brand.dashboardBackgroundDark} />
{/if}
<PageShell class="relative z-10 space-y-6">
  <!-- Kopfzeile: Seiten links, Werkzeuge rechts - ohne Fläche dahinter, auch auf einem Hintergrundbild. -->
  <div class="flex flex-wrap items-center gap-3">
    <!-- Am Handy eine eigene Zeile: neben den Knöpfen würden die Reiter abgeschnitten. -->
    <div class="min-w-0 basis-full sm:flex-1 sm:basis-auto">
      {#if ready && dashboard.state && board}
        {#if dashboard.state.boards.length > 1 || dashboard.editing}
          <BoardTabs
            boards={dashboard.state.boards}
            active={board.id}
            onselect={selectBoard}
            onImage={!!brand.dashboardBackground}
          />
        {:else}
          <h1 class="truncate text-2xl font-bold tracking-tight">{board.name}</h1>
        {/if}
      {:else}
        <Skeleton class="h-8 w-40" />
      {/if}
    </div>

    <div class="ml-auto flex items-center gap-2">
      {#if ready}
        <!-- Hinzufügen, wie im WebSuite-Desktop: ein Link, eine App aus dem Store
             oder ein Widget. -->
        <DropdownMenu.Root>
          <DropdownMenu.Trigger>
            {#snippet child({ props })}
              <!-- Beim Bearbeiten ist „Fertig“ der primäre Knopf. -->
              <Button {...props} size="sm" variant={dashboard.editing ? 'outline' : 'default'} aria-label={t('dashboard.home.add')} title={t('dashboard.home.add')}>
                <Plus /> <span class="hidden sm:inline">{t('dashboard.home.add')}</span>
              </Button>
            {/snippet}
          </DropdownMenu.Trigger>
          <DropdownMenu.Content align="end" class="w-64">
            <DropdownMenu.Item onSelect={addLink} class="items-start">
              <Link class="mt-0.5" />
              <span class="flex flex-col">
                <span>{t('dashboard.home.addLink')}</span>
                <span class="text-xs text-muted-foreground">{t('dashboard.home.addLink.hint')}</span>
              </span>
            </DropdownMenu.Item>
            {#if store}
              <DropdownMenu.Item onSelect={openStore} class="items-start">
                <Package class="mt-0.5" />
                <span class="flex flex-col">
                  <span>{t('dashboard.home.install')}</span>
                  <span class="text-xs text-muted-foreground">{t('dashboard.home.install.hint')}</span>
                </span>
              </DropdownMenu.Item>
            {/if}
            <DropdownMenu.Item onSelect={() => openCommand('add')} class="items-start">
              <LayoutGrid class="mt-0.5" />
              <span class="flex flex-col">
                <span>{t('dashboard.home.addWidget')}</span>
                <span class="text-xs text-muted-foreground">{t('dashboard.home.addWidget.hint')}</span>
              </span>
            </DropdownMenu.Item>
          </DropdownMenu.Content>
        </DropdownMenu.Root>
      {/if}
      <Button
        variant="outline"
        size="sm"
        class="text-muted-foreground"
        onclick={() => openCommand('search')}
        aria-keyshortcuts="Meta+K Control+K"
      >
        <Search />
        <!-- Der Name ist der sichtbare Text, schmal nur für Bildschirmleser (axe: label-content-name-mismatch). -->
        <span class="sr-only sm:not-sr-only">{t('dashboard.home.search')}</span>
        <kbd aria-hidden="true" class="pointer-events-none hidden rounded border bg-muted px-1 font-mono text-[0.65rem] sm:inline">⌘K</kbd>
      </Button>
      {#if ready}
        {#if dashboard.editing}
          <!-- Am Handy nur einmal „+“: „Widget hinzufügen“ steht dort im Menü „Hinzufügen“. -->
          <Button variant="outline" size="sm" class="max-sm:hidden" onclick={() => openCommand('add')}>
            <Plus /> {t('dashboard.home.widget')}
          </Button>
          <DropdownMenu.Root>
            <DropdownMenu.Trigger>
              {#snippet child({ props })}
                <!-- Der Name ist der sichtbare Text, schmal nur für Bildschirmleser (axe: label-content-name-mismatch). -->
                <Button {...props} variant="outline" size="sm">
                  <LayoutDashboard /> <span class="sr-only sm:not-sr-only">{t('dashboard.home.pages')}</span>
                </Button>
              {/snippet}
            </DropdownMenu.Trigger>
            <DropdownMenu.Content align="end" class="w-60">
              <DropdownMenu.Label class="text-xs text-muted-foreground">{t('dashboard.home.fromPreset')}</DropdownMenu.Label>
              {#each PRESETS as preset (preset.id)}
                <DropdownMenu.Item onSelect={() => addBoard(preset.id)} class="flex-col items-start gap-0">
                  <span>{t(preset.nameKey)}</span>
                  <span class="text-xs text-muted-foreground">{t(preset.descriptionKey)}</span>
                </DropdownMenu.Item>
              {/each}
              <DropdownMenu.Item onSelect={() => (templatesOpen = true)}><LayoutTemplate /> {t('dashboard.templates.menu')}</DropdownMenu.Item>
              {#if defaultTemplate}
                <DropdownMenu.Item onSelect={resetToDefault}><House /> {t('dashboard.templates.reset')}</DropdownMenu.Item>
              {/if}
              {#if board}
                <DropdownMenu.Separator />
                <DropdownMenu.Item onSelect={() => (renaming = true)}><Pencil /> {t('dashboard.home.rename')}</DropdownMenu.Item>
                <DropdownMenu.Item
                  variant="destructive"
                  disabled={(dashboard.state?.boards.length ?? 0) < 2}
                  onSelect={() => board && deleteBoard(board)}
                >
                  <Trash2 /> {t('dashboard.home.deletePage')}
                </DropdownMenu.Item>
              {/if}
              <DropdownMenu.Separator />
              <DropdownMenu.Label class="text-xs text-muted-foreground">{t('dashboard.yaml.menu')}</DropdownMenu.Label>
              {#if board}
                <DropdownMenu.Item onSelect={() => board && download(board.id)}><Download /> {t('dashboard.yaml.exportPage')}</DropdownMenu.Item>
              {/if}
              <DropdownMenu.Item onSelect={() => download()}><Download /> {t('dashboard.yaml.exportAll')}</DropdownMenu.Item>
              <DropdownMenu.Item onSelect={() => (importOpen = true)}><FileUp /> {t('dashboard.yaml.import')}</DropdownMenu.Item>
              <DropdownMenu.Item onSelect={() => (textOpen = true)}><FileCode /> {t('dashboard.yaml.editText')}</DropdownMenu.Item>
            </DropdownMenu.Content>
          </DropdownMenu.Root>
        {/if}
        <Button size="sm" variant={dashboard.editing ? 'default' : 'outline'} onclick={toggleEditing}>
          {#if dashboard.editing}<Check /> {t('dashboard.home.done')}{:else}<Pencil /> {t('dashboard.home.edit')}{/if}
        </Button>
      {/if}
    </div>
  </div>

  {#if renaming && board}
    <form
      class="flex max-w-sm gap-2"
      onsubmit={(e) => {
        e.preventDefault();
        rename(board, String(new FormData(e.currentTarget).get('name') ?? ''));
      }}
    >
      <Input name="name" value={board.name} aria-label={t('dashboard.home.pageName')} autofocus />
      <Button type="submit" size="sm">{t('dashboard.apply')}</Button>
      <Button type="button" size="sm" variant="ghost" onclick={() => (renaming = false)}>{t('common.cancel')}</Button>
    </form>
  {/if}

  {#if dashboard.error}
    <Alert variant="warning"><AlertDescription>{dashboard.error}</AlertDescription></Alert>
  {/if}

  {#if !ready || !board}
    <div class="grid grid-cols-2 gap-4 lg:grid-cols-4">
      {#each Array(4) as _, i (i)}<Skeleton class="h-40 rounded-xl" />{/each}
    </div>
  {:else if board.widgets.length === 0}
    <div class="flex flex-col items-center justify-center gap-3 rounded-xl border border-dashed py-20 text-center">
      <LayoutDashboard class="size-8 text-muted-foreground" />
      <div class="space-y-1">
        <p class="font-medium">{t('dashboard.home.empty')}</p>
        <p class="text-sm text-muted-foreground">{t('dashboard.home.empty.hint')}</p>
      </div>
      <Button size="sm" onclick={() => openCommand('add')}><Plus /> {t('dashboard.home.addWidget')}</Button>
    </div>
  {:else}
    <!-- Beim Wechsel der Seite blendet der Inhalt kurz ein, statt hart umzuspringen. -->
    {#key board.id}
      <div class="animate-page-in motion-reduce:animate-none">
        <DashboardGrid
          {board}
          widgets={byType}
          editing={dashboard.editing}
          onchange={(b) => dashboard.updateBoard(b)}
          onconfigure={(p) => (configuring = p)}
        />
      </div>
    {/key}
  {/if}
</PageShell>

<DashboardCommand
  bind:open={commandOpen}
  mode={commandMode}
  {catalog}
  boards={dashboard.state?.boards ?? []}
  onadd={add}
  onboard={selectBoard}
/>

<WidgetSettingsDialog
  placement={configuring}
  widget={configuring ? byType.get(configuring.type) : undefined}
  onclose={() => (configuring = null)}
  onsave={(config) => {
    if (board && configuring) dashboard.updateBoard(configureWidget(board, configuring.id, config));
    configuring = null;
  }}
/>

<LinkAppDialog bind:open={linkOpen} onsaved={linkSaved} />

<YamlImportDialog bind:open={importOpen} context={importContext} widgets={byType} onimport={importBoards} />

<TemplatesDialog
  bind:open={templatesOpen}
  board={board ?? null}
  {canSetDefault}
  focus={focusTemplate}
  onuse={useTemplate}
/>

<YamlTextDialog bind:open={textOpen} current={dashboard.state} context={importContext} widgets={byType} onsave={saveText} />
