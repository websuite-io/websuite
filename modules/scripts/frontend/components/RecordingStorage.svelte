<script lang="ts">
  import { t, language } from '#core/i18n/i18n.svelte.ts';
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { Button } from '#core/design/ui/button/index.ts';
  import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
  import { cleanupRecordings, loadStorage, type StorageOverview } from '#modules/scripts/frontend/lib/scriptsApi.ts';
  import { formatBytes } from '#modules/scripts/frontend/lib/storageFormat.ts';

  /**
   * Der Platz der eigenen Aufnahmen je Skript (1.0) und „jetzt aufräumen“ nach der Frist. Die Frist
   * selbst ist ein Feld der Einstellungen (`recordings_keep_days`); der Zeitplan `scripts.cleanup`
   * wendet sie einmal am Tag an.
   */
  let { keepDays }: { keepDays: number } = $props();

  let storage = $state<StorageOverview | null>(null);
  let busy = $state(false);

  onMount(refresh);

  async function refresh() {
    try {
      storage = await loadStorage();
    } catch {
      storage = null;
    }
  }

  async function cleanup() {
    const days = keepDays;
    const confirmed = await confirmAction({
      title: t('scripts.storage.confirmTitle'),
      description: days ? t('scripts.storage.confirmDays', { days }) : t('scripts.storage.confirmAll'),
      confirmLabel: t('scripts.ui.loeschen'),
      destructive: true
    });
    if (!confirmed) return;
    busy = true;
    try {
      const result = await cleanupRecordings(days);
      toast.success(t('scripts.storage.deleted', { count: result.deleted, size: formatBytes(result.bytes, language.locale) }));
      await refresh();
    } catch (e) {
      toast.error(t('scripts.storage.failed'), { description: e instanceof Error ? e.message : String(e) });
    } finally {
      busy = false;
    }
  }
</script>

{#if storage}
  <div class="space-y-3">
    <p class="text-sm">
      {t('scripts.storage.total', { count: storage.count, size: formatBytes(storage.bytes, language.locale) })}
    </p>
    {#if storage.scripts.length}
      <ul class="space-y-1 rounded-md border bg-muted/40 p-3 text-sm" aria-label={t('scripts.storage.perScript')}>
        {#each storage.scripts as entry (entry.script_id ?? '')}
          <li class="flex justify-between gap-3">
            <span class="min-w-0 truncate">{entry.title || t('scripts.storage.noScript')}</span>
            <span class="shrink-0 tabular-nums text-muted-foreground">
              {t('scripts.storage.entry', { count: entry.count, size: formatBytes(entry.bytes, language.locale) })}
            </span>
          </li>
        {/each}
      </ul>
      <Button variant="outline" size="sm" disabled={busy} onclick={cleanup}>
        {keepDays ? t('scripts.storage.cleanupDays', { days: keepDays }) : t('scripts.storage.cleanupAll')}
      </Button>
    {/if}
  </div>
{/if}
