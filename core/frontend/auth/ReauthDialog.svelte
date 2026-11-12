<script lang="ts">
  import { ShieldCheck } from '@lucide/svelte';
  import { csrfToken } from '#core/api/csrf.ts';
  import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';
  import { currentUser } from '#core/auth/auth.ts';
  import { Button } from '#design/ui/button/index.ts';
  import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from '#design/ui/dialog/index.ts';
  import { Input } from '#design/ui/input/index.ts';
  import { Label } from '#design/ui/label/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { onDestroy } from 'svelte';
  import { REAUTH_CHANNEL, acceptReauthMessage, reauthErrorKey } from './reauthPopup';

  /**
   * Noch einmal anmelden, bevor es heikel wird (`core/backend/accounts/reauth.py`).
   * Ein lokales Konto gibt sein Passwort ein; ein Konto aus dem Anmeldedienst
   * (Libre Workspace) bestätigt dort - in einem Popup, die Seite bleibt, und die Aktion läuft
   * danach von selbst weiter (`http.ts`). Das Popup endet auf `/bestaetigt` und meldet sich über
   * einen `BroadcastChannel` (`reauthPopup.ts`). Blockiert der Browser das Popup, geht es wie
   * früher in diesem Fenster hin und zurück.
   */
  interface Props {
    onDone: () => void;
    onCancel: () => void;
  }

  let { onDone, onCancel }: Props = $props();

  let password = $state('');
  /** Mit zweitem Faktor auch der Code aus der App (oder ein Wiederherstellungscode). */
  let code = $state('');
  const withCode = $derived($currentUser?.two_factor?.enabled === true);
  let busy = $state(false);
  let error = $state('');
  const viaOidc = $derived($currentUser?.reauth === 'oidc');
  /** Ein Portal-Konto ohne Passwort: frisch macht nur der Anmeldelink (oder ein eigenes Passwort). */
  const viaLink = $derived($currentUser?.reauth === 'link');

  async function confirm(event: SubmitEvent) {
    event.preventDefault();
    busy = true;
    error = '';
    try {
      const response = await apiFetch('/api/auth/reauth', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
        body: JSON.stringify(withCode ? { password, code } : { password })
      });
      if (!response.ok) {
        error = failureMessage(response, await readJson(response));
        return;
      }
      password = '';
      code = '';
      onDone();
    } finally {
      busy = false;
    }
  }

  /** Wartet das Popup? Dann zeigt der Dialog, wo es weitergeht. */
  let waiting = $state(false);
  /** Schon einmal geöffnet - dann heisst der Knopf „wieder öffnen“. */
  let opened = $state(false);
  let channel: BroadcastChannel | null = null;
  let watch: ReturnType<typeof setInterval> | undefined;

  function stop() {
    channel?.close();
    channel = null;
    clearInterval(watch);
  }
  onDestroy(stop);

  function viaService() {
    const back = window.location.pathname + window.location.search;
    const id = crypto.randomUUID();
    const next = `/bestaetigt?id=${id}`;
    error = '';
    stop();
    channel = new BroadcastChannel(REAUTH_CHANNEL);
    channel.onmessage = (event) => {
      const result = acceptReauthMessage(event.data, id);
      if (!result) return;
      stop();
      waiting = false;
      if (result.ok) onDone();
      else error = t(reauthErrorKey(result.error));
    };
    const popup = window.open(`/api/auth/oidc/login?reauth=true&next=${encodeURIComponent(next)}`, REAUTH_CHANNEL, 'popup,width=520,height=720');
    if (!popup) {
      // Popup blockiert: wie früher in diesem Fenster - `/bestaetigt` schickt einen zurück.
      stop();
      window.location.href = `/api/auth/oidc/login?reauth=true&next=${encodeURIComponent(`/bestaetigt?zurueck=${encodeURIComponent(back)}`)}`;
      return;
    }
    waiting = true;
    opened = true;
    // Schließt jemand das Popup, darf man es wieder öffnen. Die Antwort kann trotzdem noch kommen:
    // beim Wechsel zum Anmeldedienst meldet der Browser das Popup oft schon als geschlossen.
    watch = setInterval(() => {
      if (popup.closed) {
        clearInterval(watch);
        waiting = false;
      }
    }, 500);
  }
</script>

<Dialog open onOpenChange={(open) => !open && onCancel()}>
  <DialogContent class="sm:max-w-sm">
    <DialogHeader>
      <DialogTitle class="flex items-center gap-2"><ShieldCheck class="size-4" />{t('auth.reauth.title')}</DialogTitle>
    </DialogHeader>
    {#if viaLink}
      <p class="text-sm text-muted-foreground">{t('auth.reauth.link')}</p>
      <DialogFooter>
        <Button onclick={onCancel}>{t('common.close')}</Button>
      </DialogFooter>
    {:else if viaOidc}
      {#if waiting}<p class="text-sm text-muted-foreground">{t('auth.reauth.waiting')}</p>{/if}
      {#if error}<p class="text-xs text-destructive">{error}</p>{/if}
      <DialogFooter>
        <Button variant="ghost" onclick={onCancel}>{t('common.cancel')}</Button>
        <Button onclick={viaService} disabled={waiting}>{opened ? t('auth.reauth.reopen') : t('auth.reauth.oidc')}</Button>
      </DialogFooter>
    {:else}
      <form class="space-y-4" onsubmit={confirm}>
        <div class="space-y-1.5">
          <Label for="reauth-password">{t('auth.login.password')}</Label>
          <!-- svelte-ignore a11y_autofocus -->
          <Input id="reauth-password" type="password" autocomplete="current-password" bind:value={password} autofocus />
          {#if error && !withCode}<p class="text-xs text-destructive">{error}</p>{/if}
        </div>
        {#if withCode}
          <div class="space-y-1.5">
            <Label for="reauth-code">{t('auth.twoFactor.codeToConfirm')}</Label>
            <Input id="reauth-code" autocomplete="one-time-code" inputmode="text" bind:value={code} />
            {#if error}<p class="text-xs text-destructive">{error}</p>{/if}
          </div>
        {/if}
        <DialogFooter>
          <Button type="button" variant="ghost" onclick={onCancel}>{t('common.cancel')}</Button>
          <Button type="submit" disabled={busy || !password || (withCode && !code.trim())}>{t('auth.reauth.confirm')}</Button>
        </DialogFooter>
      </form>
    {/if}
  </DialogContent>
</Dialog>
