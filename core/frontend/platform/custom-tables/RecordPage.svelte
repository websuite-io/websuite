<script lang="ts">
  import { onMount } from 'svelte';
  import { page } from '$app/state';
  import { goto } from '$app/navigation';
  import { toast } from 'svelte-sonner';
  import { ArrowLeft, Pencil, Trash2 } from '@lucide/svelte';
  import { requireUser } from '#core/auth/auth.ts';
  import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
  import PageShell from '#core/shell/PageShell.svelte';
  import Hint from '#core/design/Hint.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import CustomFields from '#core/design/custom-fields/CustomFields.svelte';
  import Backlinks from '#core/design/custom-fields/Backlinks.svelte';
  import { t, language } from '#core/i18n/i18n.svelte.ts';
  import { loadCustomFields } from '#core/api/customFields.ts';
  import { tableHref } from '#core/api/customTables.ts';
  import { customTables } from './customTablesState.svelte.ts';
  import RecordSheet from './RecordSheet.svelte';
  import { deleteRecord, loadRecord, type CustomRecordRow } from './records';

  /**
   * Ein Datensatz einer eigenen Tabelle (`/daten/<slug>/<id>`): Nummer und Titel, darunter die
   * Felder (die Karte der Zusatzfelder) und wer hierher verweist, Bearbeiten im Sheet, Löschen - beides nur mit Schreibrecht.
   */

  const slug = $derived(page.params.slug ?? '');
  const id = $derived(page.params.id ?? '');
  const table = $derived(customTables.bySlug(slug));
  let record = $state<CustomRecordRow | null>(null);
  let loading = $state(true);
  let editing = $state(false);
  let fieldCount = $state(0);

  onMount(async () => {
    if (!(await requireUser())) return;
    await customTables.load();
  });

  $effect(() => {
    const current = table;
    const recordId = id;
    if (current && recordId) void load(current.name, recordId);
    else if (customTables.loaded) loading = false;
  });

  async function load(name: string, recordId: string) {
    loading = true;
    const [found, fields] = await Promise.all([
      loadRecord(name, recordId).catch(() => null),
      loadCustomFields(name).catch(() => [])
    ]);
    record = found;
    fieldCount = fields.length;
    loading = false;
  }

  async function remove() {
    if (!table || !record) return;
    const ok = await confirmAction({
      title: t('data.delete.title', { id: record.display_id }),
      description: t('data.delete.text'),
      confirmLabel: t('common.delete'),
      destructive: true
    });
    if (!ok) return;
    try {
      await deleteRecord(table.name, record.id);
      toast.success(t('data.deleted', { id: record.display_id }));
      await goto(tableHref(table));
    } catch (e) {
      toast.error(t('data.notDeleted'), { description: (e as Error).message });
    }
  }

  const time = (iso: string) => new Date(iso).toLocaleString(language.locale);
</script>

<PageShell>
  {#if loading && !record}
    <div class="space-y-3"><Skeleton class="h-8 w-64" /><Skeleton class="h-40 w-full" /></div>
  {:else if !table || !record}
    <p class="text-muted-foreground">
      {table ? t('data.record.notFound') : t('data.notFound')}
      {#if table}<a href={tableHref(table)} class="underline">{t('data.toList')}</a>{/if}
    </p>
  {:else}
    <div class="space-y-8">
      <div class="flex flex-wrap items-start justify-between gap-3">
        <div class="min-w-0">
          <a href={tableHref(table)} class="inline-flex items-center gap-1 text-sm text-muted-foreground hover:underline">
            <ArrowLeft size={14} />{table.plural}
          </a>
          <h1 class="text-2xl font-bold tracking-tight">
            {#if record.title}<span class="text-muted-foreground">{record.display_id}</span> {record.title}{:else}{record.display_id}{/if}
          </h1>
          <p class="mt-1 text-sm text-muted-foreground">
            {t('data.column.created')} {time(record.created_at)} · {t('data.column.updated')} {time(record.updated_at)}
          </p>
        </div>
        {#if table.can_write}
          <div class="flex gap-2">
            <Hint text={t('data.edit')}>
              <Button variant="ghost" size="icon" onclick={() => (editing = true)} aria-label={t('data.edit')}><Pencil size={16} /></Button>
            </Hint>
            <Hint text={t('common.delete')}>
              <Button variant="ghost" size="icon" onclick={remove} aria-label={t('common.delete')}><Trash2 size={16} /></Button>
            </Hint>
          </div>
        {/if}
      </div>

      <div class="max-w-3xl space-y-8">
        {#if fieldCount}
          <CustomFields table={table.name} row={record} title={t('data.details')} />
        {:else}
          <div class="rounded-lg border border-dashed bg-card p-4 text-sm text-muted-foreground sm:p-5">{t('data.noFields')}</div>
        {/if}
        <!-- Wer über ein Verweis-Zusatzfeld hierher zeigt - ohne Verweise erscheint nichts. -->
        <Backlinks table={table.name} id={record.id} />
      </div>
    </div>
    <RecordSheet bind:open={editing} {table} {record} hasFields={fieldCount > 0} onsaved={(saved) => (record = saved)} />
  {/if}
</PageShell>
