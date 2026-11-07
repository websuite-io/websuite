<script lang="ts">
  import { onMount } from 'svelte';
  import { ExternalLink, Send } from '@lucide/svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { windowManager } from '#core/shell/windowManager.svelte.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { loadVaultwardenSettings, sendsUrl, type VaultwardenSettings } from './api';

  /**
   * „Neues Send“ (Platz `zugaenge.share`): öffnet die Sends von Vaultwarden im Fenster - ohne
   * Desktop in einem neuen Tab. Erstellt und verschlüsselt wird dort; die WebSuite fasst kein
   * Geheimnis an.
   */
  let settings = $state<VaultwardenSettings | null>(null);
  let error = $state('');

  onMount(async () => {
    try {
      settings = await loadVaultwardenSettings();
    } catch (e) {
      error = (e as Error).message;
    }
  });

  function newSend() {
    if (!settings?.url) return;
    windowManager.openLink({
      url: sendsUrl(settings.url),
      title: t('zugaenge.vaultwarden.share.title'),
      icon: 'KeyRound',
      jump: t('zugaenge.vaultwarden.share.jump')
    });
  }
</script>

<section class="space-y-4 rounded-lg border bg-card p-4 sm:p-5">
  <div class="flex items-center gap-1.5">
    <h2 class="text-sm font-medium">{t('zugaenge.vaultwarden.share.title')}</h2>
    <InfoHint text={t('zugaenge.vaultwarden.share.hint')} />
  </div>
  {#if error}
    <p class="text-sm text-destructive">{error}</p>
  {:else if !settings}
    <Skeleton class="h-9 w-40" />
  {:else if !settings.url}
    <div class="flex items-center gap-1.5 text-sm text-muted-foreground">
      {t('zugaenge.vaultwarden.share.notConnected')}
      <InfoHint text={t('zugaenge.vaultwarden.share.notConnectedHint')} />
    </div>
  {:else}
    <div class="flex flex-wrap gap-2">
      <Button onclick={newSend}><Send size={16} class="mr-1" />{t('zugaenge.vaultwarden.share.new')}</Button>
      <Button variant="outline" href={settings.url} target="_blank" rel="noopener noreferrer">
        <ExternalLink size={16} class="mr-1" />{t('zugaenge.vaultwarden.share.open')}
      </Button>
    </div>
  {/if}
</section>
