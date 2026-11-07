<script lang="ts">
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Switch } from '#core/design/ui/switch/index.ts';
  import SettingsSection from '#core/platform/SettingsSection.svelte';
  import CompanyScope from '#core/shell/CompanyScope.svelte';
  import { companies } from '#core/shell/companies.svelte.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { loadTicketsKiSettings, saveTicketsKiSettings, useSharedTicketsKiSettings, type TicketsKiSettings } from './api';

  /**
   * Die Einstellung der KI-Vorschläge (Platz `tickets.settings`, nur für Admins): ob bei jedem neuen
   * Anliegen eines Kunden von selbst ein Entwurf entsteht - für alle oder je Unternehmen (Ticket 0.7).
   * Wirkt sofort.
   */
  let settings = $state<TicketsKiSettings | null>(null);
  let busy = $state(false);
  let attempt = $state(0);
  let company = $state('');
  let ownCompanies = $state<string[]>([]);
  let sharedAllowed = $state(true);

  function show(found: TicketsKiSettings) {
    settings = found;
    if (found.own_companies) ownCompanies = found.own_companies;
    if (found.shared_allowed !== undefined) sharedAllowed = found.shared_allowed;
  }

  async function load() {
    try {
      show(await loadTicketsKiSettings(company));
    } catch {
      settings = null;
    }
  }

  onMount(() => {
    companies.ensure();
    void load();
  });

  async function setAuto(auto_suggest: boolean) {
    busy = true;
    try {
      show(await saveTicketsKiSettings(company, { auto_suggest }));
      if (company && !ownCompanies.includes(company)) ownCompanies = [...ownCompanies, company];
      toast.success(t(auto_suggest ? 'tickets.ki.settings.on' : 'tickets.ki.settings.off'));
    } catch (e) {
      toast.error((e as Error).message);
      attempt += 1;
    } finally {
      busy = false;
    }
  }

  async function backToShared() {
    busy = true;
    try {
      show(await useSharedTicketsKiSettings(company));
      ownCompanies = ownCompanies.filter((id) => id !== company);
      toast.success(t('tickets.ki.settings.usingShared'));
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      busy = false;
    }
  }
</script>

{#if settings}
  <SettingsSection title={t('tickets.ki.settings.title')} description={t('tickets.ki.settings.description')}>
    <div class="space-y-4">
      <CompanyScope bind:value={company} own={ownCompanies} shared={sharedAllowed} onchange={() => void load()} />
      <div class="flex items-center gap-2">
        <span class="flex min-w-0 flex-1 items-center gap-1.5 text-sm font-medium">
          <label for="tickets-ki-auto">{t('tickets.ki.settings.auto')}</label>
          <InfoHint text={t('tickets.ki.settings.autoHint')} />
        </span>
        {#key `${settings.auto_suggest}-${attempt}-${company}`}
          <Switch id="tickets-ki-auto" checked={settings.auto_suggest} disabled={busy} onCheckedChange={(value) => setAuto(value)} />
        {/key}
      </div>
      {#if company && settings.own}
        <Button variant="outline" onclick={backToShared} disabled={busy}>{t('companies.scope.useShared')}</Button>
      {/if}
    </div>
  </SettingsSection>
{/if}
