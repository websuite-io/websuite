<script lang="ts">
  import { onMount } from 'svelte';
  import { currentUser, requireUser } from '#core/auth/auth.ts';
  import PageShell from '#core/shell/PageShell.svelte';
  import Contributions from '#core/shell/Contributions.svelte';
  import ModuleExtensions from '#core/platform/ModuleExtensions.svelte';
  import { modules } from '#core/shell/registry.svelte.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';

  /**
   * Die Einstellungen der Projekte (Projekt 1.0): die Erweiterungen mit Schalter (Tickets, Zeitplan,
   * Bausteine …) und ihr Platz `projekte.settings` für eigene Einstellungen. Schalten dürfen nur Administratoren.
   */
  onMount(() => void requireUser());

  let filled = $derived(modules.contributions('projekte.settings').length > 0);
</script>

<PageShell>
  <div class="space-y-8">
    <h1 class="text-2xl font-bold tracking-tight">{t('projekte.settings.title')}</h1>
    {#if !$currentUser?.is_staff}
      <p class="text-sm text-muted-foreground">{t('projekte.settings.adminOnly')}</p>
    {:else}
      <ModuleExtensions module="projekte" />
      {#if filled}
        <Contributions name="projekte.settings" />
      {/if}
    {/if}
  </div>
</PageShell>
