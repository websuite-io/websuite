<script lang="ts">
  import { currentUser } from '#core/auth/auth.ts';
  import ModuleExtensions from '#core/platform/ModuleExtensions.svelte';
  import Contributions from '#core/shell/Contributions.svelte';
  import ContactSettings from './ContactSettings.svelte';
  import LoginSettings from './LoginSettings.svelte';

  /**
   * Das Kunden-Portal in den Einstellungen des CRM (Platz `crm.settings`) - das Portal bleibt ein
   * eigenes Modul, verwaltet wird es dort, wo das Team die Organisationen pflegt. Nur für Admins:
   * welche Erweiterungen des Portals laufen und darunter ihre Einstellungen (Platz
   * `kundenportal.settings`, etwa „Eigene Seite Rechnungen“).
   *
   * Die Überschrift „Kunden-Portal“ setzt das CRM: jeder Beitrag zu `crm.settings` ist dort ein
   * eigener Bereich (`/crm/einstellungen?bereich=kundenportal`, Titel = Name des Registry-Eintrags).
   * Hier stehen nur Abschnitte (`SettingsSection`) - die bringen `ModuleExtensions` und die Beiträge mit.
   * Dazu (0.5) die Anmeldung im Portal (`LoginSettings`, Code oder Passwort) und der Ansprechpartner
   * im Portal, die Vorgabe für alle Kunden (`ContactSettings`).
   */
</script>

{#if $currentUser?.is_staff}
  <div class="space-y-8">
    <ModuleExtensions module="kundenportal" />
    <LoginSettings />
    <ContactSettings />
    <Contributions name="kundenportal.settings" />
  </div>
{/if}
