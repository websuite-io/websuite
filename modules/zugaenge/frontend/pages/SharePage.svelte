<script lang="ts">
  import { onMount } from 'svelte';
  import { KeyRound, Settings } from '@lucide/svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { currentUser, requireUser } from '#core/auth/auth.ts';
  import PageShell from '#core/shell/PageShell.svelte';
  import Contributions from '#core/shell/Contributions.svelte';
  import { modules } from '#core/shell/registry.svelte.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';

  /**
   * Sicher teilen - der Platz `zugaenge.share`, den ein Tresor füllt (Vaultwarden). Ohne Tresor
   * ein Hinweis mit dem Weg zu den Einstellungen.
   */
  onMount(() => void requireUser());

  let filled = $derived(modules.contributions('zugaenge.share').length > 0);
</script>

<PageShell>
  <div class="space-y-8">
    <h1 class="text-2xl font-bold tracking-tight">{t('zugaenge.share.title')}</h1>
    {#if filled}
      <Contributions name="zugaenge.share" />
    {:else}
      <div class="flex flex-col items-start gap-4 rounded-lg border border-dashed bg-card p-4 sm:p-5">
        <KeyRound class="size-6 text-muted-foreground" />
        <div class="flex items-center gap-1.5">
          <p class="text-sm font-medium">{t('zugaenge.share.empty')}</p>
          <InfoHint text={t('zugaenge.share.emptyHint')} />
        </div>
        {#if $currentUser?.is_staff}
          <Button variant="outline" href="/zugaenge/einstellungen"><Settings size={16} class="mr-1" />{t('zugaenge.share.toSettings')}</Button>
        {/if}
      </div>
    {/if}
  </div>
</PageShell>
