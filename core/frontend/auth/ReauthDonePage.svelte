<script lang="ts">
  import { onMount } from 'svelte';
  import { goto } from '$app/navigation';
  import { page } from '$app/state';
  import { CircleCheck, CircleX } from '@lucide/svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { REAUTH_CHANNEL, reauthErrorKey, safeReturnPath } from './reauthPopup';

  /**
   * Hier endet die erneute Anmeldung bei Libre Workspace (`oidc.py`, `CONFIRMED_PAGE`).
   *
   * Im Popup (`?id=`): das Ergebnis an den Dialog melden, der es geöffnet hat
   * (`ReauthDialog.svelte`), und sich schließen. Ohne Popup - der Browser hat es blockiert, dann
   * lief alles in diesem Fenster (`?zurueck=`): zurück zur Seite, von der es kam.
   * Die Seite selbst entscheidet nichts: frisch ist die Sitzung nur, wenn der Server es sagt.
   */
  const id = page.url.searchParams.get('id') ?? '';
  const error = page.url.searchParams.get('fehler') ?? '';
  let closed = $state(false);

  onMount(() => {
    if (!id) {
      void goto(safeReturnPath(page.url.searchParams.get('zurueck')), { replace: true });
      return;
    }
    const channel = new BroadcastChannel(REAUTH_CHANNEL);
    channel.postMessage({ type: REAUTH_CHANNEL, id, ok: !error, error });
    channel.close();
    if (!error) {
      window.close();
      // Lässt der Browser das Schließen nicht zu, steht hier, dass man es selbst darf.
      setTimeout(() => (closed = true), 400);
    }
  });
</script>

<div class="bg-background flex min-h-[60dvh] items-center justify-center p-6">
  <div class="flex max-w-sm items-start gap-3 text-sm">
    {#if error}
      <CircleX class="text-destructive mt-0.5 size-5 shrink-0" />
      <p>{t(reauthErrorKey(error))} {t('auth.reauth.closeYourself')}</p>
    {:else}
      <CircleCheck class="text-success mt-0.5 size-5 shrink-0" />
      <p>{closed ? t('auth.reauth.doneManual') : t('auth.reauth.done')}</p>
    {/if}
  </div>
</div>
