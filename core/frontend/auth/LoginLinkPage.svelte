<script lang="ts">
  import { goto } from '$app/navigation';
  import { onMount } from 'svelte';
  import { get } from 'svelte/store';
  import { refreshBrand } from '#core/design/brand/brandState.svelte.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Card, CardContent, CardHeader, CardTitle } from '#core/design/ui/card/index.ts';
  import PageShell from '#core/shell/PageShell.svelte';
  import { modules } from '#core/shell/registry.svelte.ts';
  import { currentUser, signInWithLink, waitForAuth, SECOND_FACTOR } from '#core/auth/auth.ts';
  import TwoFactorStep from './TwoFactorStep.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  void refreshBrand();

  /**
   * Der Anmeldelink eines Portal-Kontos (Core 1.3.2): `/login/link#<geheimnis>`.
   *
   * Das Geheimnis steht hinter `#` - der Browser schickt es nie mit einer Anfrage, es landet in
   * keinem Protokoll und keinem `Referer`. Es verschwindet sofort aus der Adresse, auch wenn es
   * kaputt kodiert ist.
   *
   * **Ein Klick, nicht von selbst** (Sicherheits-Review 25.10.2026): sonst könnte jemand einen
   * fremden Link unterschieben - der Empfänger säße still im Portal eines anderen und schriebe
   * seine Anliegen dorthin. Ist schon jemand angemeldet, sagt die Seite, wer abgemeldet wird.
   */
  let secret = '';
  let error = $state('');
  let busy = $state(false);
  let signedInAs = $state('');

  onMount(async () => {
    const raw = location.hash.slice(1);
    history.replaceState(history.state, '', location.pathname);
    try {
      secret = decodeURIComponent(raw);
    } catch {
      secret = '';
    }
    if (!secret) error = t('auth.link.missing');
    await waitForAuth();
    signedInAs = get(currentUser)?.username ?? '';
  });

  async function signIn() {
    busy = true;
    const failed = await signInWithLink(secret);
    busy = false;
    if (failed === SECOND_FACTOR) {
      secret = '';
      secondFactor = true;
      return;
    }
    if (failed) {
      error = failed;
      return;
    }
    secret = '';
    await proceed(get(currentUser));
  }

  /** Der Anmeldelink ersetzt den zweiten Faktor nicht (Core 1.3.8) - erst der Code aus der App. */
  let secondFactor = $state(false);

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  async function proceed(user: any) {
    currentUser.set(user);
    // Verlangt das Unternehmen einen zweiten Faktor, richtet die Anmeldeseite ihn ein.
    if (user?.two_factor?.setup_required) {
      await goto('/login?portal', { replace: true });
      return;
    }
    const home = modules.portalHome(user) ?? '/';
    const account = modules.portalAccount(user);
    await goto(user?.password_set === false && account ? account : home, { replace: true });
  }
</script>

<PageShell>
  <div class="mx-auto max-w-sm">
    <Card>
      <CardHeader><CardTitle class="text-lg font-semibold tracking-tight">{t('auth.link.title')}</CardTitle></CardHeader>
      <CardContent class="space-y-4 text-sm">
        {#if error}
          <p class="text-destructive">{error}</p>
          <Button variant="outline" href="/login">{t('auth.link.toLogin')}</Button>
        {:else}
          {#if signedInAs}<p class="text-muted-foreground">{t('auth.link.switch', { username: signedInAs })}</p>{/if}
          {#if secondFactor}
            <TwoFactorStep onsignedin={(user) => void proceed(user)} oncancel={() => goto('/login?portal')} />
          {:else}
          <Button class="w-full" disabled={busy} onclick={signIn}>{t(busy ? 'auth.link.working' : 'auth.link.signIn')}</Button>
          {/if}
        {/if}
      </CardContent>
    </Card>
  </div>
</PageShell>
