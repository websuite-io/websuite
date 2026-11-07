<!--
  Der Schalter „Aufgaben mit Karten abgleichen“ (Platz `projekte.settings`, `projekte.deck` 0.2): an oder aus,
  der Stand des letzten Laufs als Punkt (Zeit oder Fehler im Tooltip) und „Jetzt abgleichen“. Einschalten
  verlangt eine frische Anmeldung (Daten gehen nach Nextcloud) - den Dialog dafür zeigt `apiFetch`.
-->
<script lang="ts">
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { RefreshCw } from '@lucide/svelte';
  import Hint from '#core/design/Hint.svelte';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { Switch } from '#core/design/ui/switch/index.ts';
  import SettingsSection from '#core/platform/SettingsSection.svelte';
  import { language, t } from '#core/i18n/i18n.svelte.ts';
  import { loadSync, saveSync, syncNow, type SyncState } from './api.svelte';

  let info = $state<SyncState | null>(null);
  let busy = $state(false);

  onMount(async () => {
    try {
      info = await loadSync();
    } catch (e) {
      toast.error((e as Error).message);
    }
  });

  async function toggle(on: boolean) {
    busy = true;
    try {
      info = await saveSync(on);
      toast.success(t(on ? 'projekte.deck.sync.on' : 'projekte.deck.sync.off'));
    } catch (e) {
      toast.error((e as Error).message);
      info = await loadSync().catch(() => info);
    } finally {
      busy = false;
    }
  }

  async function runNow() {
    busy = true;
    try {
      const result = await syncNow();
      info = result;
      if (result.run?.state === 'done') toast.success(t('projekte.deck.sync.done', { result: result.run.result ?? '' }));
      else toast.error(t('projekte.deck.sync.failed'), { description: result.run?.error || result.last_error });
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      busy = false;
    }
  }

  let dot = $derived(
    !info?.enabled ? 'bg-muted-foreground/40' : info.last_error ? 'bg-destructive' : info.last_sync_at ? 'bg-success' : 'bg-muted-foreground/40'
  );
  let stateText = $derived.by(() => {
    if (!info) return '';
    const parts = [
      info.last_error
        ? t('projekte.deck.sync.state.error', { error: info.last_error })
        : info.last_sync_at
          ? t('projekte.deck.sync.state.ok', { time: new Date(info.last_sync_at).toLocaleString(language.locale) })
          : t('projekte.deck.sync.state.never')
    ];
    if (info.waiting) parts.push(t('projekte.deck.sync.state.waiting', { count: info.waiting }));
    if (!info.boards) parts.push(t('projekte.deck.sync.noBoards'));
    return parts.join(' · ');
  });
</script>

{#if info}
  <SettingsSection title={t('projekte.deck.sync.title')} description={t('projekte.deck.sync.hint')}>
    <div class="flex flex-wrap items-center justify-between gap-2">
      <div class="flex items-center gap-2">
        <Switch id="deck-sync" checked={info.enabled} disabled={busy} onCheckedChange={toggle} />
        <Label for="deck-sync">{t('projekte.deck.sync.enabled')}</Label>
        <InfoHint text={t('projekte.deck.sync.enabledHint')} />
      </div>
      {#if info.enabled}
        <div class="flex items-center gap-2">
          <Hint text={stateText}>
            <span class="inline-block size-2 shrink-0 rounded-full {dot}" role="img" aria-label={stateText}></span>
          </Hint>
          <Hint text={t('projekte.deck.sync.now')}>
            <Button variant="ghost" size="icon" onclick={runNow} disabled={busy} aria-label={t('projekte.deck.sync.now')}>
              <RefreshCw size={16} class={busy ? 'animate-spin' : ''} />
            </Button>
          </Hint>
        </div>
      {/if}
    </div>
  </SettingsSection>
{/if}
