<script lang="ts">
  import { onMount } from 'svelte';
  import { currentUser, requireUser } from '#core/auth/auth.ts';
  import PageShell from '#core/shell/PageShell.svelte';
  import Contributions from '#core/shell/Contributions.svelte';
  import ModuleExtensions from '#core/platform/ModuleExtensions.svelte';
  import { modules } from '#core/shell/registry.svelte.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { ArrowLeft } from '@lucide/svelte';
  import SlaSettings from '../components/SlaSettings.svelte';
  import WebformSettings from '../components/WebformSettings.svelte';
  import RoutingSettings from '../components/RoutingSettings.svelte';
  import TemplateSettings from '../components/TemplateSettings.svelte';

  /**
   * Die Einstellungen der Tickets: die Fristen (Ticket 0.5) und ein Platz (`tickets.settings`),
   * den Erweiterungen füllen, etwa Nextcloud Deck. Nur für Administratoren.
   */
  onMount(() => void requireUser());

  let filled = $derived(modules.contributions('tickets.settings').length > 0);
</script>

<PageShell>
  <div class="space-y-8">
    <div>
      <a href="/tickets" class="inline-flex items-center gap-1 text-sm text-muted-foreground hover:underline">
        <ArrowLeft size={14} />{t('tickets.title')}
      </a>
      <h1 class="text-2xl font-bold tracking-tight">{t('tickets.settings.title')}</h1>
    </div>
    {#if !$currentUser?.is_staff}
      <p class="text-sm text-muted-foreground">{t('tickets.settings.adminOnly')}</p>
    {:else}
      <RoutingSettings />
      <TemplateSettings />
      <SlaSettings />
      <WebformSettings />
      <ModuleExtensions module="tickets" />
      {#if filled}
        <Contributions name="tickets.settings" />
      {/if}
    {/if}
  </div>
</PageShell>
