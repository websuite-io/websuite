<script lang="ts">
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import SettingsSection from '#core/platform/SettingsSection.svelte';
  import CompanyScope from '#core/shell/CompanyScope.svelte';
  import { companies } from '#core/shell/companies.svelte.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { loadTemplateSettings, saveTemplates, useSharedTemplates, type TicketTemplate } from '../lib/api';
  import TemplateItems from './TemplateItems.svelte';

  /**
   * Textbausteine (Ticket 0.6): Name, Kürzel und Text mit Platzhaltern - für alle oder je
   * Unternehmen (Stufe 6). Im Antwortfeld über den Knopf oder „/kürzel“. Je Baustein ein Text auf
   * Englisch (Ticket 0.7) für Kontakte, die Englisch sprechen.
   */
  let items = $state<TicketTemplate[]>([]);
  let loaded = $state(false);
  let busy = $state(false);
  let company = $state('');
  let own = $state(false);
  let ownCompanies = $state<string[]>([]);
  let sharedAllowed = $state(true);

  function show(found: { items: TicketTemplate[]; own?: boolean; own_companies?: string[]; shared_allowed?: boolean }) {
    items = found.items.map((i) => ({ ...i }));
    own = !!found.own;
    if (found.own_companies) ownCompanies = found.own_companies;
    if (found.shared_allowed !== undefined) sharedAllowed = found.shared_allowed;
  }

  async function load() {
    try {
      show(await loadTemplateSettings(company));
      loaded = true;
    } catch (e) {
      toast.error((e as Error).message);
    }
  }

  onMount(() => {
    companies.ensure();
    void load();
  });

  async function save() {
    busy = true;
    try {
      show(await saveTemplates(company, items.filter((i) => i.name.trim() || i.body.trim())));
      if (company && !ownCompanies.includes(company)) ownCompanies = [...ownCompanies, company];
      toast.success(t('tickets.templates.saved'));
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      busy = false;
    }
  }

  async function backToShared() {
    busy = true;
    try {
      show(await useSharedTemplates(company));
      ownCompanies = ownCompanies.filter((id) => id !== company);
      toast.success(t('tickets.templates.usingShared'));
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      busy = false;
    }
  }
</script>

<SettingsSection title={t('tickets.templates.title')} description={t('tickets.templates.description')}>
  {#if !loaded}
    <Skeleton class="h-32 w-full" />
  {:else}
    <div class="space-y-4">
      <CompanyScope bind:value={company} own={ownCompanies} shared={sharedAllowed} onchange={() => void load()} />
      <TemplateItems bind:items />
      <div class="flex flex-wrap items-center gap-2">
        <Button onclick={save} disabled={busy}>{t('tickets.templates.save')}</Button>
        {#if company && own}
          <Button variant="outline" onclick={backToShared} disabled={busy}>{t('companies.scope.useShared')}</Button>
        {/if}
      </div>
    </div>
  {/if}
</SettingsSection>
