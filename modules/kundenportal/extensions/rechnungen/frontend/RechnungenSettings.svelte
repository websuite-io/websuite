<script lang="ts">
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { Switch } from '#core/design/ui/switch/index.ts';
  import SettingsSection from '#core/platform/SettingsSection.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { loadInvoiceSettings, saveInvoiceSettings, type InvoicePortalSettings } from './invoices';

  /**
   * Die Einstellungen der Rechnungen im Portal (Platz `kundenportal.settings`, in den Einstellungen
   * des CRM, nur für Admins): ob es die eigene Seite „Rechnungen“ gibt. Gilt für alle Kunden und
   * wirkt sofort.
   */
  let settings = $state<InvoicePortalSettings | null>(null);
  let busy = $state(false);
  /** Zählt Fehlversuche hoch, damit der Schalter nach einem Fehler zurückspringt. */
  let attempt = $state(0);

  onMount(async () => {
    settings = await loadInvoiceSettings().catch(() => null);
  });

  async function setOwnPage(own_page: boolean) {
    busy = true;
    try {
      settings = await saveInvoiceSettings({ own_page });
      toast.success(t(own_page ? 'kundenportal.rechnungen.settings.on' : 'kundenportal.rechnungen.settings.off'));
    } catch (e) {
      toast.error(e instanceof Error ? e.message : String(e));
      attempt += 1;
    } finally {
      busy = false;
    }
  }
</script>

{#if settings}
  <SettingsSection title={t('kundenportal.rechnungen.settings.title')}>
    <div class="flex items-center gap-2">
      <span class="flex min-w-0 flex-1 items-center gap-1.5 text-sm font-medium">
        <label for="kundenportal-rechnungen-own-page">{t('kundenportal.rechnungen.settings.ownPage')}</label>
        <InfoHint text={t('kundenportal.rechnungen.settings.ownPageHint')} />
      </span>
      {#key `${settings.own_page}-${attempt}`}
        <Switch
          id="kundenportal-rechnungen-own-page"
          checked={settings.own_page}
          disabled={busy}
          onCheckedChange={(value) => setOwnPage(value)}
        />
      {/key}
    </div>
  </SettingsSection>
{/if}
