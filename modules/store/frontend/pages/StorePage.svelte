<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
  import SelectionPill from '#core/design/SelectionPill.svelte';
  import { BRAND } from '#core/design/brand/brand.ts';
  import { onDestroy, onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import PageShell from '#core/shell/PageShell.svelte';
  import { RefreshCw, Search, Upload, X } from '@lucide/svelte';
  import { requireUser } from '#core/auth/auth.ts';
  import { apiFetch, readJson } from '#core/api/http.ts';
  import { enabledIds, installModule, loadJob, setModuleEnabled, type ModuleJob } from '#core/api/modules.ts';
  import { rememberAvailable } from '#core/shell/moduleAvailability.ts';
  import { page } from '$app/state';
  import { setModuleChannel } from '../lib/api';
  import { Alert, AlertDescription } from '#core/design/ui/alert/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import ModuleJobProgress from '#core/platform/ModuleJobProgress.svelte';
  import { connection } from '#core/shell/connection.svelte.ts';
  import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
  import { modules } from '#core/shell/registry.svelte.ts';
  import {
    STORE_KINDS,
    StoreConfirmError,
    categoriesOf,
    filterItems,
    type RegisteredStoreSource,
    type SourcedItem,
    type StoreActionResult,
    type StoreFilter,
    type StoreKind,
    type StoreTaskState
  } from '#core/shell/store.ts';
  import StoreCard from '../components/StoreCard.svelte';
  import InstallProgress from '../components/InstallProgress.svelte';
  import StoreDetail from '../components/StoreDetail.svelte';
  import StoreStage from '../components/StoreStage.svelte';
  import { TONE } from '../lib/look';

  /**
   * Der Store: alles, was sich installieren lässt, aus allen Quellen in einem
   * Katalog. Welche Quellen es gibt, sagt die Registry (`storeSources`) - die
   * Server-Apps erscheinen nur, wenn libreworkspace eingeschaltet ist.
   */

  let items = $state<SourcedItem[]>([]);
  let loading = $state(true);
  let problems = $state<string[]>([]);
  let staff = $state(false);
  let refreshing = $state(false);

  let filter = $state<StoreFilter>({ kind: 'all', query: '', category: null, view: 'discover' });
  let detail = $state<SourcedItem | null>(null);

  // Ein Auftrag des Installers - am Ende startet der Server neu.
  let job = $state<ModuleJob | null>(null);
  let polling: ReturnType<typeof setTimeout> | undefined;
  let restartAnnounced = false;
  let fileInput = $state<HTMLInputElement | null>(null);

  /**
   * Was gerade auf dem Server installiert oder entfernt wird (`follow: 'task'`)
   * - sichtbar oben im Store und auf der Karte, auch nach dem Neuladen.
   */
  interface Running {
    key: string;
    item: SourcedItem;
    action: 'install' | 'uninstall';
    taskId: string;
    state: StoreTaskState;
  }
  let running = $state<Running[]>([]);
  let watching: ReturnType<typeof setTimeout> | undefined;
  /** Hinweise der Quellen für den Kopf, etwa „Aufgaben werden nicht ausgeführt“. */
  let notices = $state<string[]>([]);
  /** Nach `present()`: eine Weile nachsehen, ob im Fenster etwas gestartet wurde. */
  let handoff: ReturnType<typeof setTimeout> | undefined;
  const progressOf = (item: SourcedItem) => running.find((r) => r.key === `${item.source}:${item.key}`)?.state;

  const sources = $derived(modules.storeSources);
  const kinds = $derived([...new Set(sources.flatMap((s) => s.kinds))] as StoreKind[]);
  const shown = $derived(filterItems(items, filter));
  // Auf die Bühne: zuerst, was der Katalog von modulstack.app empfiehlt, dann die Server-Apps.
  const featured = $derived(
    items
      .filter((i) => i.featured && i.state !== 'blocked')
      .sort((a, b) => Number(a.kind === 'server-app') - Number(b.kind === 'server-app'))
      .slice(0, 6)
  );
  const categories = $derived(categoriesOf(items.filter((i) => filter.kind === 'all' || i.kind === filter.kind)));
  const updates = $derived(items.filter((i) => i.state === 'update').length);
  const jobActive = $derived(job !== null && ['queued', 'running', 'restarting'].includes(job.status));

  function sourceOf(item: SourcedItem): RegisteredStoreSource | undefined {
    return sources.find((s) => s.id === item.source);
  }

  async function load() {
    const list = sources;
    const results = await Promise.allSettled(list.map((s) => s.load()));
    const next: SourcedItem[] = [];
    const errs: string[] = [];
    results.forEach((result, i) => {
      if (result.status === 'fulfilled') next.push(...result.value.map((item) => ({ ...item, source: list[i].id })));
      else errs.push(`${t(list[i].label)}: ${t(result.reason instanceof Error ? result.reason.message : String(result.reason))}`);
    });
    items = next;
    problems = errs;
    loading = false;
    void pickUpBusy();
    const said = await Promise.all(list.map((s) => s.notice?.().catch(() => null) ?? Promise.resolve(null)));
    notices = said.filter((n): n is string => Boolean(n));
  }

  /**
   * Die Quelle zeigt ihre eigene Oberfläche (das App-Fenster). Was dort
   * gestartet wird, holt der Store über `taskFor` herein - alle fünf Sekunden,
   * höchstens zwei Minuten, oder bis es in „Läuft gerade“ steht.
   */
  function handOff(item: SourcedItem, action: 'install' | 'uninstall') {
    const source = sourceOf(item);
    if (!source?.present) return false;
    detail = null;
    source.present(item, action);
    const key = `${item.source}:${item.key}`;
    const until = Date.now() + 120_000;
    clearTimeout(handoff);
    const look = async () => {
      await load();
      if (running.some((r) => r.key === key) || Date.now() > until) return;
      handoff = setTimeout(look, 5000);
    };
    handoff = setTimeout(look, 5000);
    return true;
  }

  /** Was schon läuft (etwa nach dem Neuladen) - die Quelle kennt die Aufgabe. */
  async function pickUpBusy() {
    for (const item of items.filter((i) => i.state === 'busy')) {
      const source = sourceOf(item);
      const key = `${item.source}:${item.key}`;
      if (!source?.taskFor || !source.watch || running.some((r) => r.key === key)) continue;
      const taskId = await source.taskFor(item).catch(() => null);
      if (taskId) track(item, 'install', taskId);
    }
  }

  function track(item: SourcedItem, action: Running['action'], taskId: string) {
    const key = `${item.source}:${item.key}`;
    running = [...running.filter((r) => r.key !== key), { key, item, action, taskId, state: { status: 'queued' } }];
    watchTasks();
  }

  /** Alle zwei Sekunden die laufenden Aufgaben fragen; fertige melden und den Katalog neu laden. */
  function watchTasks() {
    clearTimeout(watching);
    watching = setTimeout(async () => {
      let changed = false;
      for (const run of running) {
        if (run.state.status === 'done' || run.state.status === 'failed') continue;
        const source = sourceOf(run.item);
        if (!source?.watch) continue;
        try {
          const next = await source.watch(run.taskId);
          if (next.status !== run.state.status && (next.status === 'done' || next.status === 'failed')) {
            changed = true;
            const install = run.action === 'install';
            if (next.status === 'done') toast.success(t(install ? 'store.task.installed' : 'store.task.removed', { name: run.item.label }));
            else toast.error(t(install ? 'store.task.notInstalled' : 'store.task.notRemoved', { name: run.item.label }), { description: next.step });
            // Erfolg verschwindet nach ein paar Sekunden, ein Fehler bleibt zum Lesen.
            if (next.status === 'done') setTimeout(() => dismiss(run.key), 6000);
          }
          running = running.map((r) => (r.key === run.key ? { ...r, state: next } : r));
        } catch {
          /* Kurz nicht erreichbar - beim nächsten Mal wieder. */
        }
      }
      if (changed) await load();
      if (running.some((r) => r.state.status === 'queued' || r.state.status === 'running')) watchTasks();
    }, 2000);
  }

  function dismiss(key: string) {
    running = running.filter((r) => r.key !== key);
  }

  onMount(async () => {
    if (!(await requireUser())) return;
    const me = await readJson<{ is_staff?: boolean }>(await apiFetch('/api/auth/me'));
    staff = Boolean(me?.is_staff);
    await load();
    // Von den Einstellungen her (ZIP hochgeladen): den Auftrag hier weiter verfolgen.
    const started = page.url.searchParams.get('job');
    if (staff && started && /^[\w-]{1,64}$/.test(started)) {
      job = await loadJob(started).catch(() => null);
      if (job) follow(started);
    }
  });

  /** Ein Modul, das WebSuite mitbringt, ein- und ausschalten - wirkt sofort, ohne Neustart. */
  async function toggle(item: SourcedItem, on: boolean) {
    try {
      const overview = await setModuleEnabled(item.key, on);
      rememberAvailable(enabledIds(overview.modules, overview.core, overview.product));
      toast.success(t(on ? 'store.toggle.doneOn' : 'store.toggle.doneOff', { name: item.label }));
      await load();
      if (detail) detail = items.find((i) => i.source === item.source && i.key === item.key) ?? null;
    } catch (e) {
      toast.error(t(e instanceof Error ? e.message : String(e)));
    }
  }

  onDestroy(() => {
    clearTimeout(polling);
    clearTimeout(watching);
    clearTimeout(handoff);
  });

  /** Einen Auftrag verfolgen, bis die App neu gestartet ist - dann neu laden. */
  function follow(id: string) {
    clearTimeout(polling);
    polling = setTimeout(async () => {
      try {
        job = await loadJob(id);
      } catch {
        /* Der Server startet gerade neu. */
      }
      if (job?.status === 'restarting' && !restartAnnounced) {
        restartAnnounced = true;
        void connection.expectRestart();
      }
      if (job?.status === 'done') {
        toast.success(t('store.done.reload'));
        // Im Fenster (iframe) die ganze App neu laden - die neue Oberfläche
        // gilt für alles, nicht nur für den Rahmen.
        setTimeout(() => (window.top ?? window).location.reload(), 800);
        return;
      }
      if (job?.status === 'failed') return;
      follow(id);
    }, 1000);
  }

  async function handle(result: StoreActionResult, item?: SourcedItem, action: Running['action'] = 'install') {
    if (result.follow === 'task' && result.taskId && item && sourceOf(item)?.watch) {
      // Sichtbar statt nur gemeldet: oben im Store und auf der Karte.
      detail = null;
      track(item, action, result.taskId);
      return;
    }
    if (result.follow === 'restart' && result.jobId) {
      detail = null;
      job = await loadJob(result.jobId).catch(() => null);
      follow(result.jobId);
      toast.info(result.message);
    } else {
      toast.success(result.message);
      await load();
    }
  }

  async function act(item: SourcedItem, options: { force?: boolean } = {}) {
    const source = sourceOf(item);
    if (!source) return;
    if (jobActive) {
      toast.error(t('store.busy'));
      return;
    }
    if (handOff(item, 'install')) return;
    try {
      const run = item.state === 'update' && source.update ? source.update : source.install;
      await handle(await run(item, options), item, 'install');
    } catch (e) {
      if (e instanceof StoreConfirmError) {
        const ok = await confirmAction({
          title: e.message,
          description: e.details.join(' · ') || t('store.confirm.continue'),
          confirmLabel: e.confirmLabel
        });
        if (ok) await act(item, { force: true });
        return;
      }
      toast.error(t(e instanceof Error ? e.message : String(e)));
    }
  }

  async function uninstall(item: SourcedItem) {
    const source = sourceOf(item);
    // Das App-Fenster fragt selbst nach.
    if (handOff(item, 'uninstall')) return;
    if (!source?.uninstall) return;
    const ok = await confirmAction({
      title: t('store.remove.title', { name: item.label }),
      description:
        item.kind === 'server-app'
          ? t('store.remove.serverApp')
          : t('store.remove.module'),
      confirmLabel: t('store.remove.action'),
      destructive: true
    });
    if (!ok) return;
    try {
      await handle(await source.uninstall(item), item, 'uninstall');
    } catch (e) {
      toast.error(t(e instanceof Error ? e.message : String(e)));
    }
  }

  /** Kanal eines Moduls - danach zeigt der Katalog, was in diesem Kanal neu ist. */
  async function changeChannel(item: SourcedItem, channel: string | null) {
    try {
      await setModuleChannel(item.key, channel);
      await load();
      detail = items.find((i) => i.source === item.source && i.key === item.key) ?? null;
      toast.success(t('store.channel.changed'));
    } catch (e) {
      toast.error(t(e instanceof Error ? e.message : String(e)));
    }
  }

  async function refresh() {
    refreshing = true;
    // Der Katalog liegt zehn Minuten im Zwischenspeicher - ein Administrator darf ihn frisch holen.
    await apiFetch('/api/store/catalog?refresh=true').catch(() => null);
    await load();
    refreshing = false;
  }

  /** Ein Paket von der Platte - Modul oder Erweiterung, das Paket sagt, was es ist. */
  async function upload(event: Event) {
    const file = (event.target as HTMLInputElement).files?.[0];
    if (!file) return;
    (event.target as HTMLInputElement).value = '';
    try {
      const started = await installModule(file);
      job = started;
      follow(started.id);
    } catch (e) {
      toast.error(t(e instanceof Error ? e.message : String(e)));
    }
  }

  const VIEWS: { id: StoreFilter['view']; label: string }[] = [
    { id: 'discover', label: 'store.view.discover' },
    { id: 'installed', label: 'store.view.installed' },
    { id: 'updates', label: 'store.view.updates' }
  ];
</script>

<svelte:head><title>Store - {BRAND.name}</title></svelte:head>

<PageShell class="space-y-6">
  <!-- Kopf: Titel, Ansichten, Suche -->
  <header class="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
    <div>
      <h1 class="text-2xl font-bold tracking-tight">Store</h1>
    </div>
    <div class="flex flex-wrap items-center gap-2">
      <div class="relative flex rounded-full border bg-muted/50 p-1" role="tablist" aria-label={t('store.view')}>
        <SelectionPill />
        {#each VIEWS as view (view.id)}
          <button
            type="button"
            role="tab"
            aria-selected={filter.view === view.id}
            onclick={() => (filter.view = view.id)}
            class="relative rounded-full px-3.5 py-1.5 text-sm font-medium transition-colors {filter.view === view.id ? 'text-foreground' : 'text-muted-foreground hover:text-foreground'}"
          >
            {t(view.label)}
            {#if view.id === 'updates' && updates}
              <span class="ml-1 rounded-full bg-primary px-1.5 text-[0.7rem] font-semibold text-primary-foreground">{updates}</span>
            {/if}
          </button>
        {/each}
      </div>
      {#if staff}
        <button type="button" onclick={refresh} class="rounded-full p-2 text-muted-foreground hover:bg-accent hover:text-foreground" title={t('store.reload')} aria-label={t('store.reload')}>
          <RefreshCw class="size-4 {refreshing ? 'animate-spin' : ''}" />
        </button>
        <input bind:this={fileInput} type="file" accept=".zip,application/zip" class="hidden" onchange={upload} />
        <button type="button" onclick={() => fileInput?.click()} disabled={jobActive} class="rounded-full p-2 text-muted-foreground hover:bg-accent hover:text-foreground disabled:opacity-50" title={t('store.upload.title')} aria-label={t('store.upload')}>
          <Upload class="size-4" />
        </button>
      {/if}
    </div>
  </header>

  <label class="relative block">
    <Search class="pointer-events-none absolute top-1/2 left-4 size-4 -translate-y-1/2 text-muted-foreground" />
    <input
      type="search"
      bind:value={filter.query}
      placeholder={t('store.search')}
      class="h-12 w-full rounded-2xl border bg-card pr-10 pl-11 text-base shadow-xs outline-none placeholder:text-muted-foreground focus-visible:ring-2 focus-visible:ring-ring"
    />
    {#if filter.query}
      <button type="button" class="absolute top-1/2 right-3 -translate-y-1/2 rounded-full p-1 text-muted-foreground hover:bg-accent" onclick={() => (filter.query = '')} aria-label={t('store.search.clear')}><X class="size-4" /></button>
    {/if}
  </label>

  {#if job}
    <div class="rounded-2xl border bg-card p-4 shadow-sm">
      <ModuleJobProgress {job} label={job.steps[0]?.detail.replace(/\s+\S+$/, '') || job.module} />
      {#if job.status === 'failed'}
        <button type="button" class="mt-2 text-xs text-muted-foreground underline" onclick={() => (job = null)}>{t('store.hide')}</button>
      {/if}
    </div>
  {/if}

  {#if running.length}
    <section aria-label={t('store.running')} class="space-y-2">
      <h2 class="text-lg font-semibold tracking-tight">{t('store.running')}</h2>
      <ul class="space-y-2">
        {#each running as run (run.key)}
          <InstallProgress item={run.item} action={run.action} task={run.state} ondismiss={() => dismiss(run.key)} />
        {/each}
      </ul>
    </section>
  {/if}

  {#each notices as notice (notice)}
    <Alert variant="warning"><AlertDescription class="whitespace-pre-line">{notice}</AlertDescription></Alert>
  {/each}

  {#each problems as problem (problem)}
    <Alert variant="warning"><AlertDescription>{problem}</AlertDescription></Alert>
  {/each}

  {#if loading}
    <Skeleton class="h-48 w-full rounded-3xl" />
    <div class="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
      {#each [1, 2, 3, 4, 5, 6] as n (n)}<Skeleton class="h-44 rounded-2xl" />{/each}
    </div>
  {:else}
    {#if filter.view === 'discover' && !filter.query && filter.kind === 'all' && !filter.category && featured.length}
      <StoreStage items={featured} onopen={(item) => (detail = item)} />
    {/if}

    <!-- Rubriken und Kategorien -->
    <div class="space-y-3">
      <div class="relative flex flex-wrap gap-1" role="group" aria-label={t('store.kind')}>
        <SelectionPill />
        <button
          type="button"
          aria-pressed={filter.kind === 'all'}
          onclick={() => ((filter.kind = 'all'), (filter.category = null))}
          class="relative rounded-full px-4 py-1.5 text-sm font-medium transition-colors {filter.kind === 'all' ? 'text-foreground' : 'text-muted-foreground hover:text-foreground'}"
        >
          {t('store.kind.all')} <span class="opacity-60">{items.length}</span>
        </button>
        {#each kinds as kind (kind)}
          {@const count = items.filter((i) => i.kind === kind).length}
          <button
            type="button"
            aria-pressed={filter.kind === kind}
            onclick={() => ((filter.kind = kind), (filter.category = null))}
            class="relative flex items-center gap-2 rounded-full px-4 py-1.5 text-sm font-medium transition-colors {filter.kind === kind ? 'text-foreground' : 'text-muted-foreground hover:text-foreground'}"
          >
            <span class="size-2 rounded-full" style="background: {TONE[kind]}"></span>
            {t(STORE_KINDS[kind].pluralKey)} <span class="opacity-60">{count}</span>
          </button>
        {/each}
      </div>
      {#if categories.length > 1}
        <div class="relative flex flex-wrap gap-1.5" role="group" aria-label={t('store.category')}>
          <SelectionPill />
          {#each categories as category (category)}
            <button
              type="button"
              aria-pressed={filter.category === category}
              onclick={() => (filter.category = filter.category === category ? null : category)}
              class="relative rounded-full px-3 py-1 text-xs text-muted-foreground transition-colors hover:text-foreground aria-pressed:font-medium aria-pressed:text-foreground"
            >
              {category}
            </button>
          {/each}
        </div>
      {/if}
    </div>

    {#if shown.length}
      <div class="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {#each shown as item (item.source + item.key)}
          <StoreCard {item} progress={progressOf(item)} canManage={staff && !jobActive} onopen={() => (detail = item)} onaction={() => act(item)} ontoggle={(on) => toggle(item, on)} />
        {/each}
      </div>
    {:else}
      <div class="rounded-3xl border border-dashed p-12 text-center">
        <p class="font-medium">
          {filter.view === 'updates' ? t('store.empty.updates') : filter.query ? t('store.empty.query', { query: filter.query }) : t('store.empty.none')}
        </p>
        {#if filter.view === 'updates'}<p class="mt-1 text-sm text-muted-foreground">{t('store.updates.empty')}</p>{/if}
      </div>
    {/if}
  {/if}
</PageShell>

<StoreDetail
  item={detail}
  canManage={staff && !jobActive}
  canUninstall={Boolean(detail && sourceOf(detail)?.uninstall)}
  canOpen={Boolean(detail && sourceOf(detail)?.open)}
  onclose={() => (detail = null)}
  onaction={(item) => act(item)}
  onuninstall={(item) => uninstall(item)}
  onopenitem={(item) => {
    detail = null;
    sourceOf(item)?.open?.(item);
  }}
  onchannel={detail?.source === 'store.modulstack' && !detail?.bundled ? changeChannel : undefined}
  ontoggle={toggle}
/>
