<!--
  „E-Mail-Adresse“ auf der Kontoseite des Portals (0.6): die neue Adresse anfordern (frisch angemeldet -
  den Dialog bringt `apiFetch`), bestätigt wird über den Link an die neue Adresse. Der Link führt auf diese
  Seite (`#email=…`); das Geheimnis kommt in den Rumpf, nie in die Adresse einer Anfrage, und verschwindet
  sofort aus der Adressleiste (`backend/email_change.py`).
-->
<script lang="ts">
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import SettingsSection from '#core/platform/SettingsSection.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { cancelEmailChange, confirmEmailChange, requestEmailChange } from '../lib/api';
  import { take } from '../lib/emailLink';
  import type { PortalProfile } from '../types';

  let { profile = $bindable() }: { profile: PortalProfile } = $props();

  let address = $state('');
  let busy = $state(false);
  let error = $state('');

  onMount(async () => {
    const secret = take();
    if (!secret) return;
    try {
      const { email } = await confirmEmailChange(secret);
      profile = { ...profile, email, pending_email: '' };
      toast.success(t('kundenportal.email.changed', { email }));
    } catch (e) {
      toast.error(t('kundenportal.email.confirmFailed'), { description: (e as Error).message });
    }
  });

  async function submit(event: SubmitEvent) {
    event.preventDefault();
    busy = true;
    error = '';
    try {
      const { pending_email } = await requestEmailChange(address.trim());
      profile = { ...profile, pending_email };
      address = '';
      toast.success(t('kundenportal.email.sent', { email: pending_email }));
    } catch (e) {
      error = (e as Error).message;
    } finally {
      busy = false;
    }
  }

  async function cancel() {
    try {
      await cancelEmailChange();
      profile = { ...profile, pending_email: '' };
      toast.success(t('kundenportal.email.cancelled'));
    } catch (e) {
      toast.error(t('kundenportal.email.failed'), { description: (e as Error).message });
    }
  }
</script>

<SettingsSection title={t('kundenportal.email.title')} description={t('kundenportal.email.hint')}>
  <div class="space-y-4">
    <p class="text-sm"><span class="text-muted-foreground">{t('kundenportal.email.current')}</span> <span class="font-medium break-all">{profile.email || '–'}</span></p>
    {#if profile.pending_email}
      <div class="flex flex-wrap items-center justify-between gap-2 rounded-md border bg-muted/40 p-3 text-sm" role="status">
        <span class="break-all">{t('kundenportal.email.pending', { email: profile.pending_email })}</span>
        <Button size="sm" variant="ghost" onclick={cancel}>{t('kundenportal.email.cancel')}</Button>
      </div>
    {/if}
    <form class="flex flex-col gap-2 sm:flex-row sm:items-end" onsubmit={submit}>
      <div class="flex-1 space-y-1.5">
        <Label for="portal-new-email">{t('kundenportal.email.new')}</Label>
        <Input id="portal-new-email" type="email" autocomplete="email" bind:value={address} aria-invalid={error ? 'true' : undefined} aria-describedby={error ? 'portal-new-email-error' : undefined} />
        {#if error}<p id="portal-new-email-error" class="text-xs text-destructive">{error}</p>{/if}
      </div>
      <Button type="submit" variant="outline" disabled={busy || !address.trim() || !profile.mail_ready}>{t('kundenportal.email.submit')}</Button>
    </form>
  </div>
</SettingsSection>
