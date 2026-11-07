<script lang="ts">
  import { BRAND } from '#core/design/brand/brand.ts';
  import PageShell from '#core/shell/PageShell.svelte';
  import ModuleSettingsPage from '#core/platform/ModuleSettingsPage.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { currentUser } from '#core/auth/auth.ts';
  import Contributions from '#core/shell/Contributions.svelte';
  import ModuleExtensions from '#core/platform/ModuleExtensions.svelte';
  import { page } from '$app/state';
  import { modules } from '#core/shell/registry.svelte.ts';
  import { companies } from '#core/shell/companies.svelte.ts';
  import CustomerFileSettings from '../components/CustomerFileSettings.svelte';

  /**
   * Die Einstellungen des CRM, je Bereich eine Ansicht (`?bereich=`; gewählt in der Seitenleiste,
   * `CrmLayout`) - vorher stand alles untereinander:
   *
   * - **Allgemein:** was jedes Konto für sich einstellt (`CrmSettingsTab`) und was Erweiterungen je
   *   Konto beitragen (`crm.settings.account`); für Admins ab zwei Unternehmen die Kundenkartei
   *   (gemeinsam oder getrennt, CRM 0.8)
   * - **Erweiterungen** (Admins): ein- und ausschalten
   * - **je Erweiterung** (Admins): ihr Beitrag zum Platz `crm.settings` - Anrufarten, NocoDB, Frappe
   *   CRM, Kunden-Portal; gilt fürs Team und wirkt sofort
   */
  const bereich = $derived(page.url.searchParams.get('bereich') || 'allgemein');
  const owner = $derived(modules.find(bereich));
  $effect(() => companies.ensure());
</script>

<svelte:head>
  <title>{t('crm.settings.title')} · CRM - {BRAND.name}</title>
</svelte:head>

<PageShell>
  <div class="space-y-8">
    {#if bereich === 'allgemein'}
      <ModuleSettingsPage moduleId="crm" />
      {#if $currentUser?.is_staff && companies.several}<CustomerFileSettings />{/if}
      <!-- Was Erweiterungen je Konto einstellen - etwa das eigene Skript je Anrufart (`crm.anrufe`). -->
      <Contributions name="crm.settings.account" />
    {:else if !$currentUser?.is_staff}
      <p class="text-sm text-muted-foreground">{t('crm.settings.adminOnly')}</p>
    {:else if bereich === 'erweiterungen'}
      <h1 class="text-2xl font-bold tracking-tight">{t('crm.settings.section.extensions')}</h1>
      <ModuleExtensions module="crm" />
    {:else}
      <h1 class="text-2xl font-bold tracking-tight">{owner ? t(owner.label) : bereich}</h1>
      <Contributions name="crm.settings" only={bereich} />
    {/if}
  </div>
</PageShell>
