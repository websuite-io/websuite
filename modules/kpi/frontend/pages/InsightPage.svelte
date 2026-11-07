<script lang="ts">
  import { page } from '$app/state';
  import { goto } from '$app/navigation';
  import { toast } from 'svelte-sonner';
  import { ChartLine, Table2, Trash2 } from '@lucide/svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { Switch } from '#core/design/ui/switch/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import PageShell from '#core/shell/PageShell.svelte';
  import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { createInsight, deleteInsight, loadInsight, loadKinds, loadTemplates, runQuery, startSpec, updateInsight, type KindInfo, type Result, type Spec, type Template } from '../api';
  import Builder from '../components/Builder.svelte';
  import TemplatePicker from '../components/TemplatePicker.svelte';
  import ResultView from '../components/ResultView.svelte';
  import { insights } from '../insights.svelte';

  /**
   * Eine Auswertung zusammenklicken (`/kpi/neu`) oder eine gespeicherte ansehen und ändern
   * (`/kpi/<id>`). Jede Änderung rechnet nach kurzer Pause neu; gespeichert wird nur, was rechnet.
   */
  let kinds = $state<KindInfo[] | null>(null);
  let people = $state(false);
  let spec = $state<Spec | null>(null);
  let name = $state('');
  let shared = $state(true);
  let mine = $state(true);
  let result = $state<Result | null>(null);
  let resultSpec = $state<Spec | null>(null);
  let error = $state('');
  let loadError = $state('');
  let table = $state(false);
  let busy = $state(false);
  let run = 0;

  const id = $derived(page.params.id ?? null);

  $effect(() => {
    const current = id;
    void open(current);
  });

  async function open(current: string | null) {
    kinds = null;
    spec = null;
    result = null;
    loadError = '';
    try {
      const found = await loadKinds();
      people = found.people;
      if (current) {
        const insight = await loadInsight(current);
        name = insight.name;
        shared = insight.shared;
        mine = insight.mine;
        spec = insight.spec;
        result = insight.result;
        resultSpec = insight.spec;
      } else {
        name = '';
        shared = true;
        mine = true;
        spec = startSpec('timeseries', found.kinds);
        // Von der Startseite mit `?vorlage=<id>` - gleich mit dieser Vorlage beginnen.
        const wanted = page.url.searchParams.get('vorlage');
        const template = wanted ? (await loadTemplates().catch(() => [])).find((x) => x.id === wanted) : undefined;
        if (template) pick(template);
      }
      kinds = found.kinds;
    } catch (e) {
      loadError = e instanceof Error ? e.message : String(e);
    }
  }

  // Vorschau: rechnet 400 ms nach der letzten Änderung; nur die jüngste Antwort zählt.
  $effect(() => {
    if (!spec || !kinds?.length) return;
    const snapshot = $state.snapshot(spec) as Spec;
    const ticket = ++run;
    const timer = setTimeout(async () => {
      try {
        const found = await runQuery(snapshot);
        if (ticket !== run) return;
        result = found;
        resultSpec = snapshot;
        error = '';
      } catch (e) {
        if (ticket === run) error = e instanceof Error ? e.message : String(e);
      }
    }, 400);
    return () => clearTimeout(timer);
  });

  function pick(template: Template) {
    spec = $state.snapshot(template.spec) as Spec;
    name = t(template.name_key);
  }

  async function save() {
    if (!spec || !name.trim()) return;
    busy = true;
    try {
      const body = $state.snapshot(spec) as Spec;
      const saved = id ? await updateInsight(id, name.trim(), body, shared) : await createInsight(name.trim(), body, shared);
      await insights.refresh();
      toast.success(t('kpi.saved'));
      if (!id) void goto(`/kpi/${saved.id}`);
    } catch (e) {
      toast.error(e instanceof Error ? e.message : String(e));
    } finally {
      busy = false;
    }
  }

  async function remove() {
    if (!id) return;
    const ok = await confirmAction({
      title: t('kpi.delete'),
      description: t('kpi.deleteConfirm', { name }),
      confirmLabel: t('kpi.delete'),
      destructive: true
    });
    if (!ok) return;
    try {
      await deleteInsight(id);
      await insights.refresh();
      toast.success(t('kpi.deleted'));
      void goto('/kpi', { replace: true });
    } catch (e) {
      toast.error(e instanceof Error ? e.message : String(e));
    }
  }
</script>

<PageShell>
  <div class="space-y-8">
    <div class="flex flex-wrap items-center gap-2">
      <h1 class="min-w-0 flex-1 truncate text-2xl font-bold tracking-tight">{id ? name : t('kpi.nav.new')}</h1>
      {#if id && mine}
        <Hint text={t('kpi.delete')}>
          <Button variant="ghost" size="icon-sm" aria-label={t('kpi.delete')} onclick={remove}><Trash2 class="size-4" /></Button>
        </Hint>
      {/if}
    </div>

    {#if loadError}
      <p class="text-sm text-destructive">{loadError}</p>
    {:else if !kinds || !spec}
      <Skeleton class="h-64 w-full" />
    {:else if !kinds.length}
      <div class="rounded-lg border border-dashed bg-card p-4 text-sm text-muted-foreground sm:p-5">{t('kpi.noData')}</div>
    {:else}
      {#if !id}
        <TemplatePicker onpick={pick} />
      {/if}
      <section class="space-y-4 rounded-lg border bg-card p-4 sm:p-5">
        <div class="flex items-center gap-2">
          <h2 class="flex-1 text-sm font-medium">{t(`kpi.type.${spec.type}`)}</h2>
          {#if spec.type === 'timeseries'}
            <Hint text={table ? t('kpi.chart') : t('kpi.table')}>
              <Button variant="ghost" size="icon-sm" aria-label={table ? t('kpi.chart') : t('kpi.table')} onclick={() => (table = !table)}>
                {#if table}<ChartLine class="size-4" />{:else}<Table2 class="size-4" />{/if}
              </Button>
            </Hint>
          {/if}
        </div>
        {#if error}
          <p class="text-sm text-destructive">{error}</p>
        {:else if result && resultSpec?.type === spec.type}
          <ResultView spec={resultSpec} {result} {table} />
        {:else}
          <Skeleton class="h-48 w-full" />
        {/if}
      </section>

      <section class="rounded-lg border bg-card p-4 sm:p-5">
        <Builder bind:spec={() => spec!, (v) => (spec = v)} {kinds} {people} />
      </section>

      {#if mine}
        <div class="flex flex-wrap items-end gap-2">
          <div class="space-y-1.5">
            <Label for="kpi-name">{t('kpi.field.name')}</Label>
            <Input id="kpi-name" class="w-64" bind:value={name} />
          </div>
          <div class="flex h-9 items-center gap-2">
            <Switch id="kpi-shared" bind:checked={shared} />
            <Label for="kpi-shared">{t('kpi.shared')}</Label>
          </div>
          <Button disabled={busy || !name.trim() || !!error} onclick={save}>{t('kpi.save')}</Button>
        </div>
      {/if}
    {/if}
  </div>
</PageShell>
