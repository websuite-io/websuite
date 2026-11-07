<script lang="ts">
  import { onMount } from 'svelte';
  import { currentUser, requireUser } from '#core/auth/auth.ts';
  import PageShell from '#core/shell/PageShell.svelte';
  import Contributions from '#core/shell/Contributions.svelte';
  import ModuleExtensions from '#core/platform/ModuleExtensions.svelte';
  import { modules } from '#core/shell/registry.svelte.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';

  /** Die Einstellungen des Servers: die Erweiterungen mit Schalter und ihr Platz (`libreworkspace.settings`). */
  onMount(() => void requireUser());

  let filled = $derived(modules.contributions('libreworkspace.settings').length > 0);
</script>

<svelte:head><title>{t('libreworkspace.settings.title')}</title></svelte:head>

<PageShell>
  <div class="space-y-8">
    <h1 class="text-2xl font-bold tracking-tight">{t('libreworkspace.settings.title')}</h1>
    {#if !$currentUser?.is_staff}
      <p class="text-sm text-muted-foreground">{t('libreworkspace.settings.adminOnly')}</p>
    {:else}
      <ModuleExtensions module="libreworkspace" />
      {#if filled}
        <Contributions name="libreworkspace.settings" />
      {/if}
    {/if}
  </div>
</PageShell>
