<script lang="ts">
  import { onMount } from 'svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import SettingsSection from '#core/platform/SettingsSection.svelte';
  import { language, t } from '#core/i18n/i18n.svelte.ts';
  import { loadLicense, type LicenseStatus } from '#core/api/license.ts';
  import LicenseSummary from './LicenseSummary.svelte';
  import LicenseDialog from './LicenseDialog.svelte';
  import { LICENSE_TEXTS, LICENSE_TEXT_LABELS, type LicenseText } from './summary';
  import { SOURCE_URL } from './source';
  import { ExternalLink } from '@lucide/svelte';

  /**
   * Einstellungen → Über: die Kurzfassung, die Volltexte und wer die Lizenz
   * für diese Installation bestätigt hat. Hier steht der Hinweis, den
   * licenses/ADDITIONAL-TERMS.md 7(b) schützt.
   */

  let status = $state<LicenseStatus | null>(null);
  let dialogOpen = $state(false);
  let dialogText = $state<LicenseText>('agpl');

  onMount(async () => {
    try {
      status = await loadLicense();
    } catch {
      // Ohne Status fehlt nur der Abschnitt „Bestätigt" - die Lizenz selbst steht da.
    }
  });

  function open(which: LicenseText) {
    dialogText = which;
    dialogOpen = true;
  }


  function formatDate(iso: string): string {
    return new Date(iso).toLocaleString(language.locale, { dateStyle: 'long', timeStyle: 'short' });
  }
</script>

<!-- Ein Block „Rechtliches“: Kurzfassung, Volltexte, Quellcode, Bestätigung, Fremdkomponenten
     (23.10.2026) - vorher fünf Abschnitte. -->
<SettingsSection title={t('license.legal.title')} description={t('license.summary.description')}>
  <div class="space-y-4">
    <LicenseSummary />

    <div class="flex flex-wrap gap-2 border-t pt-4">
      {#each LICENSE_TEXTS as which (which)}
        <Button variant="outline" size="sm" onclick={() => open(which)}>{t(LICENSE_TEXT_LABELS[which])}</Button>
      {/each}
      <Button variant="outline" size="sm" href={SOURCE_URL} target="_blank" rel="noopener noreferrer">
        <ExternalLink size={14} class="mr-1" />{t('license.source.title')}
      </Button>
    </div>

    <div class="space-y-1 text-xs text-muted-foreground">
      {#if status?.accepted && status.accepted_at}
        <p>
          {t('license.accepted.text', {
            name: status.accepted_by ?? '?',
            date: formatDate(status.accepted_at),
            version: status.version
          })}
        </p>
      {/if}
      <p>{t('license.thirdParty.text')}</p>
    </div>
  </div>
</SettingsSection>

<LicenseDialog bind:open={dialogOpen} initial={dialogText} />
