<script lang="ts">
  import { onMount } from 'svelte';
  import { currentUser, requireUser } from '#core/auth/auth.ts';
  import PasswordSettings from '#core/auth/PasswordSettings.svelte';
  import AvatarSettings from '#core/auth/AvatarSettings.svelte';
  import TwoFactorSettings from '#core/auth/TwoFactorSettings.svelte';
  import PageShell from '#core/shell/PageShell.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { isPreview } from '../lib/preview';
  import { loadProfile } from '../lib/api';
  import { stash } from '../lib/emailLink';
  import type { PortalProfile } from '../types';
  import ActivitySettings from '../components/ActivitySettings.svelte';
  import EmailSettings from '../components/EmailSettings.svelte';
  import NotificationSettings from '../components/NotificationSettings.svelte';
  import OwnDataExport from '../components/OwnDataExport.svelte';

  /**
   * Das Konto eines Kunden: Profilbild, E-Mail-Adresse, Passwort, zweiter Faktor, Benachrichtigungen,
   * Anmeldungen, eigene Daten (0.6). Der Link „Adresse bestätigen“ führt hierher (`#email=…`) - das
   * Geheimnis wird vor der Anmeldung gemerkt (`lib/emailLink.ts`).
   */
  let profile = $state<PortalProfile | null>(null);
  let failed = $state('');

  onMount(async () => {
    stash();
    const user = await requireUser();
    if (!user || isPreview(user)) return;
    try {
      profile = await loadProfile();
    } catch (e) {
      failed = (e as Error).message;
    }
  });

  /** In der Kundenansicht ist man nicht der Kunde - Bild und Passwort wären die eigenen des Teams. */
  const preview = $derived(isPreview($currentUser));
</script>

<PageShell>
  <div class="space-y-8">
    <h1 class="text-2xl font-bold tracking-tight">{t('kundenportal.portal.account')}</h1>
    {#if preview}
      <p class="rounded-lg border border-dashed bg-card p-4 text-sm text-muted-foreground sm:p-5">{t('kundenportal.preview.noAccount')}</p>
    {:else if $currentUser}
      <AvatarSettings />
      {#if profile}<EmailSettings bind:profile />{/if}
      <PasswordSettings />
      <TwoFactorSettings />
      {#if profile}<NotificationSettings bind:value={profile.notifications} />{/if}
      {#if failed}<p class="text-sm text-destructive">{t('kundenportal.portal.notLoaded', { error: failed })}</p>{/if}
      <ActivitySettings />
      <OwnDataExport />
    {/if}
  </div>
</PageShell>
