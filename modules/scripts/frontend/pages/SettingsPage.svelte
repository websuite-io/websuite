<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
  import PageShell from '#core/shell/PageShell.svelte';
  import ModuleSettingsPage from '#core/platform/ModuleSettingsPage.svelte';
  import ModuleExtensions from '#core/platform/ModuleExtensions.svelte';
  import Contributions from '#core/shell/Contributions.svelte';
  import { currentUser } from '#core/auth/auth.ts';

  /**
   * Die Einstellungen von „Skript üben" - Bewertung und Spracherkennung.
   *
   * Standen bis Core 0.8 als Bereich „Üben" in den Einstellungen der Plattform.
   * Jetzt gehören sie in die App: Laden, Entwurf und Speichern übernimmt
   * `ModuleSettingsPage` aus dem Core, die Felder zeichnet `ScriptSettingsTab`.
   */
</script>

<svelte:head>
  <title>{t('scripts.e.settings.pageTitle')}</title>
</svelte:head>

<PageShell>
  <div class="space-y-8">
    <ModuleSettingsPage moduleId="scripts" />
    <!-- Die Erweiterungen (Whisper, Word, Video) schaltet ein Administrator hier; ihre
         Einstellungen tragen sie in den Platz `scripts.settings` bei. -->
    {#if $currentUser?.is_staff}
      <ModuleExtensions module="scripts" />
    {/if}
    <Contributions name="scripts.settings" />
  </div>
</PageShell>
