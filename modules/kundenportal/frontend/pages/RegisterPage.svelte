<script lang="ts" module>
  import type { InvitationCheck } from '../types';

  /**
   * Das Geheimnis, sobald es aus der Adresse genommen ist. Auf Modulebene, weil die Hülle die Seite
   * beim Start noch einmal einhängen kann - dann steht es nicht mehr in der Adresse. Nach dem Anlegen leer.
   */
  let pending = '';
  /** Die Prüfung dieses Geheimnisses - einmal, auch wenn die Seite zweimal eingehängt wird (die Bremse zählt jeden Fehlversuch). */
  let checked: { secret: string; result: Promise<InvitationCheck> } | null = null;
</script>

<script lang="ts">
  import { onMount } from 'svelte';
  import { get } from 'svelte/store';
  import { currentUser, waitForAuth } from '#core/auth/auth.ts';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import PageShell from '#core/shell/PageShell.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { toast } from 'svelte-sonner';
  import { checkInvitation, redeemInvitation } from '../lib/api';
  import { applyPortalLook, refreshBrand } from '#core/design/brand/brandState.svelte.ts';

  /**
   * Die Seite hinter dem Einladungslink (Kunden-Portal 0.5, Stufe 2): `/kundenportal/registrieren#<geheimnis>`,
   * ohne Anmeldung (`public` im Eintrag des Moduls).
   *
   * Das Geheimnis steht hinter `#` - der Browser schickt es nie mit einer Anfrage, es landet in keinem
   * Protokoll und keinem `Referer` - und verschwindet sofort aus der Adresse, wie beim Anmeldelink
   * (`LoginLinkPage`). An den Server geht es nur im Rumpf (`checkInvitation`, `redeemInvitation`).
   * Den Namen der Organisation zeigt die Seite nur, wenn der Server den Link für gültig hält; sonst
   * dieselbe Meldung für jeden Fall (unbekannt, abgelaufen, widerrufen, verbraucht).
   *
   * Angelegt wird erst auf Klick - mit eigenem Passwort; danach ist man angemeldet und im Portal.
   */
  let secret = '';
  let organization = $state('');
  let invalid = $state('');
  let checking = $state(true);
  let signedInAs = $state('');
  let draft = $state({ first_name: '', last_name: '', email: '', password: '', password2: '' });
  // Nennt die Einladung eine Adresse, gilt sie nur für diese (der Server prüft es auch).
  let emailFixed = $state(false);
  let saving = $state(false);
  let error = $state('');

  onMount(async () => {
    const raw = location.hash.slice(1);
    if (raw) {
      history.replaceState(history.state, '', location.pathname);
      try {
        pending = decodeURIComponent(raw);
      } catch {
        pending = '';
      }
    }
    secret = pending;
    await waitForAuth();
    signedInAs = get(currentUser)?.username ?? '';
    if (!secret) {
      invalid = t('kundenportal.register.invalid');
      checking = false;
      return;
    }
    try {
      if (checked?.secret !== secret) checked = { secret, result: checkInvitation(secret) };
      const found = await checked.result;
      organization = found.organization;
      // Logo, Name und Farbe des Unternehmens, das einlädt (Stufe 4) - auch unter der Adresse der WebSuite.
      if (found.company) {
        await refreshBrand();
        applyPortalLook(found.company);
      }
      draft = { ...draft, first_name: found.first_name, last_name: found.last_name, email: found.email };
      emailFixed = !!found.email;
    } catch (e) {
      // Die Meldung des Servers ist für jeden ungültigen Link dieselbe (oder „zu viele Versuche“).
      invalid = (e as Error).message || t('kundenportal.register.invalid');
    } finally {
      checking = false;
    }
  });

  async function submit(event: SubmitEvent) {
    event.preventDefault();
    error = '';
    if (draft.password !== draft.password2) {
      error = t('kundenportal.register.mismatch');
      return;
    }
    saving = true;
    try {
      await redeemInvitation({ secret, ...$state.snapshot(draft) });
      secret = '';
      pending = '';
      checked = null;
      toast.success(t('kundenportal.register.done'));
      // Neu laden: die Hülle fragt dann, wer angemeldet ist, und zeigt das Portal.
      window.location.assign('/kundenportal');
    } catch (e) {
      error = (e as Error).message;
    } finally {
      saving = false;
    }
  }
</script>

<PageShell>
  <div class="mx-auto max-w-md space-y-8">
    <div class="space-y-1.5">
      <h1 class="text-2xl font-bold tracking-tight">{t('kundenportal.register.title')}</h1>
      {#if organization}<p class="text-sm text-muted-foreground">{t('kundenportal.register.for', { organization })}</p>{/if}
    </div>

    {#if checking}
      <div class="space-y-2" aria-label={t('kundenportal.register.checking')}><Skeleton class="h-10 w-full" /><Skeleton class="h-10 w-full" /></div>
    {:else if invalid}
      <div class="space-y-4 rounded-lg border bg-card p-4 text-sm sm:p-5">
        <p>{invalid}</p>
        <Button variant="outline" href="/login">{t('kundenportal.register.toLogin')}</Button>
      </div>
    {:else}
      <form class="space-y-4 rounded-lg border bg-card p-4 sm:p-5" onsubmit={submit}>
        {#if signedInAs}<p class="text-sm text-muted-foreground">{t('kundenportal.register.switch', { username: signedInAs })}</p>{/if}
        <div class="grid gap-4 sm:grid-cols-2">
          <div class="space-y-1.5">
            <Label for="reg-first">{t('kundenportal.accounts.firstName')}</Label>
            <Input id="reg-first" bind:value={draft.first_name} autocomplete="given-name" />
          </div>
          <div class="space-y-1.5">
            <Label for="reg-last">{t('kundenportal.accounts.lastName')}</Label>
            <Input id="reg-last" bind:value={draft.last_name} autocomplete="family-name" />
          </div>
        </div>
        <div class="space-y-1.5">
          <Label for="reg-email">{t('kundenportal.accounts.email')}</Label>
          <Input id="reg-email" type="email" bind:value={draft.email} required autocomplete="email" readonly={emailFixed} />
        </div>
        <div class="space-y-1.5">
          <div class="flex items-center gap-1.5">
            <Label for="reg-password">{t('kundenportal.register.password')}</Label>
            <InfoHint text={t('kundenportal.register.passwordHint')} />
          </div>
          <Input id="reg-password" type="password" bind:value={draft.password} required autocomplete="new-password" />
        </div>
        <div class="space-y-1.5">
          <Label for="reg-password2">{t('kundenportal.register.password2')}</Label>
          <Input id="reg-password2" type="password" bind:value={draft.password2} required autocomplete="new-password" />
        </div>
        {#if error}<p class="text-sm text-destructive">{error}</p>{/if}
        <Button
          type="submit"
          class="w-full"
          disabled={saving || !draft.email.trim() || !(draft.first_name.trim() || draft.last_name.trim()) || !draft.password}
        >
          {t(saving ? 'kundenportal.register.working' : 'kundenportal.register.submit')}
        </Button>
      </form>
    {/if}
  </div>
</PageShell>
