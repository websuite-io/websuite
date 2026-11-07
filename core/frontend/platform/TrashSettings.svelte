<script lang="ts">
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { RotateCcw, Trash2 } from '@lucide/svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import InfoHint from '#core/design/InfoHint.svelte';
  import SettingsSection from '#core/platform/SettingsSection.svelte';
  import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
  import { language, t } from '#core/i18n/i18n.svelte.ts';
  import {
    emptyTrash,
    loadTrash,
    loadTrashRows,
    purgeRows,
    restoreRows,
    saveRetention,
    type TrashOverview,
    type TrashRow
  } from '#core/api/records.ts';

  /**
   * Einstellungen → Daten → Papierkorb (Core 1.3.8): je Tabelle mit Papierkorb, in die das Konto
   * schreiben darf, die gelöschten Einträge - wiederherstellen (Schreibrecht), endgültig löschen und
   * leeren (Administrator, leeren mit frischer Anmeldung). Darunter für Administratoren die Fristen.
   */

  let overview = $state<TrashOverview | null>(null);
  let rows = $state<Record<string, TrashRow[]>>({});
  let totals = $state<Record<string, number>>({});
  let failed = $state(false);
  let busy = $state(false);
  let trashDays = $state(30);
  let historyDays = $state(730);

  async function load() {
    try {
      overview = await loadTrash();
      trashDays = overview.trash_days;
      historyDays = overview.history_days;
      const next: Record<string, TrashRow[]> = {};
      const counts: Record<string, number> = {};
      await Promise.all(
        overview.tables
          .filter((table) => table.count > 0)
          .map(async (table) => {
            const found = await loadTrashRows(table.name);
            next[table.name] = found.rows;
            counts[table.name] = found.total;
          })
      );
      rows = next;
      totals = counts;
      failed = false;
    } catch {
      failed = true;
    }
  }

  onMount(load);

  async function more(table: string) {
    const found = await loadTrashRows(table, rows[table]?.length ?? 0).catch(() => null);
    if (found) rows = { ...rows, [table]: [...(rows[table] ?? []), ...found.rows] };
  }

  const time = (iso: string) => new Date(iso).toLocaleString(language.locale, { dateStyle: 'medium', timeStyle: 'short' });
  const tables = $derived((overview?.tables ?? []).filter((table) => (totals[table.name] ?? 0) > 0));
  const total = $derived(tables.reduce((sum, table) => sum + (totals[table.name] ?? 0), 0));

  async function run(action: () => Promise<unknown>, success: string) {
    busy = true;
    try {
      await action();
      toast.success(success);
      await load();
    } catch (e) {
      toast.error(t('records.trash.failed', { error: (e as Error).message }));
    } finally {
      busy = false;
    }
  }

  const restore = (table: string, row: TrashRow) =>
    run(() => restoreRows(table, [row.id]), t('records.trash.restored', { name: row.label }));

  async function purge(table: string, row: TrashRow) {
    const ok = await confirmAction({
      title: t('records.trash.purge.title', { name: row.label }),
      description: t('records.trash.purge.description'),
      confirmLabel: t('records.trash.purge'),
      destructive: true
    });
    if (ok) await run(() => purgeRows(table, [row.id]), t('records.trash.purged', { name: row.label }));
  }

  async function emptyAll() {
    const ok = await confirmAction({
      title: t('records.trash.emptyAll.title'),
      description: t('records.trash.emptyAll.description', { count: total }),
      confirmLabel: t('records.trash.emptyAll'),
      destructive: true
    });
    if (ok) await run(() => emptyTrash(), t('records.trash.emptied'));
  }

  const retention = () =>
    run(() => saveRetention({ trash_days: Number(trashDays), history_days: Number(historyDays) }), t('records.retention.saved'));
</script>

<div class="space-y-8">
  {#if failed}
    <p class="text-sm text-destructive">{t('records.trash.loadFailed')}</p>
  {:else if !overview}
    <Skeleton class="h-40 w-full" />
  {:else}
    <!-- Die Seite heißt schon „Papierkorb“ - keine zweite Überschrift; der Hinweis steht an jeder Tabelle. -->
    {#if overview.admin && total > 0}
      <div class="flex justify-end">
        <Button variant="destructive" disabled={busy} onclick={emptyAll}><Trash2 class="size-4" />{t('records.trash.emptyAll')}</Button>
      </div>
    {/if}

    {#if !tables.length}
      <div class="rounded-lg border border-dashed bg-card p-4 text-sm text-muted-foreground sm:p-5">{t('records.trash.empty')}</div>
    {/if}

    {#each tables as table (table.name)}
      <SettingsSection
        title={table.label ? t(table.label) : table.name}
        description={t('records.trash.hint', { days: overview.trash_days })}
        card={false}
      >
        <ul class="divide-y rounded-lg border bg-card">
          {#each rows[table.name] ?? [] as row (row.id)}
            <li class="flex items-center justify-between gap-2 px-4 py-2.5">
              <div class="min-w-0">
                <p class="truncate text-sm">{row.label}</p>
                <p class="truncate text-xs text-muted-foreground">
                  {row.deleted_by
                    ? t('records.trash.deletedBy', { time: time(row.deleted_at), name: row.deleted_by })
                    : t('records.trash.deletedAt', { time: time(row.deleted_at) })}
                </p>
              </div>
              <div class="flex shrink-0 gap-2">
                <Hint text={t('records.trash.restore')}>
                  <Button variant="ghost" size="icon-sm" disabled={busy} aria-label={t('records.trash.restore')} onclick={() => restore(table.name, row)}>
                    <RotateCcw class="size-4" />
                  </Button>
                </Hint>
                {#if overview.admin}
                  <Hint text={t('records.trash.purge')}>
                    <Button variant="ghost" size="icon-sm" class="text-destructive" disabled={busy} aria-label={t('records.trash.purge')} onclick={() => purge(table.name, row)}>
                      <Trash2 class="size-4" />
                    </Button>
                  </Hint>
                {/if}
              </div>
            </li>
          {/each}
        </ul>
        {#if (rows[table.name]?.length ?? 0) < (totals[table.name] ?? 0)}
          <Button variant="outline" size="sm" class="mt-2" onclick={() => more(table.name)}>{t('records.trash.more')}</Button>
        {/if}
      </SettingsSection>
    {/each}

    {#if overview.admin}
      <SettingsSection title={t('records.retention.title')}>
        <div class="space-y-4">
          <div class="grid gap-4 sm:grid-cols-2">
            <div class="space-y-1.5">
              <div class="flex items-center gap-1.5">
                <Label for="trash-days">{t('records.retention.trashDays')}</Label>
                <InfoHint text={t('records.retention.trashDaysHint')} />
              </div>
              <Input id="trash-days" type="number" min="1" max="365" bind:value={trashDays} />
            </div>
            <div class="space-y-1.5">
              <div class="flex items-center gap-1.5">
                <Label for="history-days">{t('records.retention.historyDays')}</Label>
                <InfoHint text={t('records.retention.historyDaysHint')} />
              </div>
              <Input id="history-days" type="number" min="30" max="3650" bind:value={historyDays} />
            </div>
          </div>
          <div class="flex gap-2">
            <Button variant="outline" disabled={busy} onclick={retention}>{t('common.save')}</Button>
          </div>
        </div>
      </SettingsSection>
    {/if}
  {/if}
</div>
