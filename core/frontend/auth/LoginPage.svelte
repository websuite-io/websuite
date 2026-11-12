<script lang="ts">
  import { brand, refreshBrand } from '#core/design/brand/brandState.svelte.ts';
  import BackgroundImage from '#core/design/brand/BackgroundImage.svelte';
  void refreshBrand();
  import { goto } from '$app/navigation';
  import { page } from '$app/state';
  import { onMount } from 'svelte';
  import { TriangleAlert } from '@lucide/svelte';
  import { apiFetch, readJson } from '#core/api/http.ts';
  import { signIn, currentUser, SECOND_FACTOR } from '#core/auth/auth.ts';
  import { Button } from '#design/ui/button/index.ts';
  import { Input } from '#design/ui/input/index.ts';
  import { Label } from '#design/ui/label/index.ts';
  import { Card, CardContent, CardHeader, CardTitle } from '#design/ui/card/index.ts';
  import { Alert, AlertDescription } from '#design/ui/alert/index.ts';
  import { CircleAlert } from '@lucide/svelte';
  import PageShell from '#design/PageShell.svelte';
  import SlotOutlet from '#core/shell/SlotOutlet.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { modules } from '#core/shell/registry.svelte.ts';
  import { authResolved } from '#core/auth/auth.ts';
  import PortalLoginForm from './PortalLoginForm.svelte';
  import TwoFactorStep from './TwoFactorStep.svelte';
  import TwoFactorSettings from './TwoFactorSettings.svelte';
  import { isPortalLogin } from './portalLogin';

  /** Das Team auf die Übersicht, ein Kunde (Portal-Konto) in sein Portal. */
  const start = () => modules.portalHome($currentUser) ?? '/dashboard';

  let username = $state('');
  let password = $state('');
  let error = $state('');
  let busy = $state(false);

  /**
   * Gibt es einen Anmeldedienst (OIDC, etwa Libre Workspace)? Dann steht sein
   * Knopf oben, und die lokale Anmeldung ist der Notausgang darunter - für den
   * Administrator, wenn der Dienst einmal nicht läuft. Eingerichtet wird das am
   * Server (`MODULSTACK_OIDC_*`), nicht hier.
   */
  let oidc = $state<{ label: string } | null>(null);
  /** „Passwort vergessen?“ gibt es nur mit SMTP-Server (`password_reset` in `/api/auth/config`). */
  let reset = $state(false);
  /** `beta`/`alpha` in einer Vorabversion (`channel` in `/api/auth/config`) - dann warnt die Seite. */
  let channel = $state('');
  /** Community oder Business (`edition` in `/api/auth/config`) - unten in der Karte genannt. */
  let edition = $state<'community' | 'business' | ''>('');
  /** Die Seite läuft unter der Portal-Adresse eines Unternehmens (`portal` in `/api/auth/config`). */
  let portalHost = $state(false);
  /**
   * Anmelden im Portal in zwei Schritten (Kunden-Portal 0.5): unter `?portal` (dorthin schickt jede
   * Seite eines Portals ohne Anmeldung) und auf der Portal-Adresse - `?team` zeigt die Anmeldung des
   * Teams wie immer (Benutzername und Passwort, Anmeldedienst).
   */
  const portal = $derived(isPortalLogin(page.url.searchParams, portalHost));
  /** Was der Anmeldedienst zurückgemeldet hat, wenn es nicht geklappt hat. */
  const oidcError = $derived(page.url.searchParams.get('oidc_error'));

  onMount(async () => {
    try {
      const response = await apiFetch('/api/auth/config');
      const config = await readJson<{ oidc: { label: string } | null; password_reset?: boolean; channel?: string; portal?: boolean; edition?: string }>(
        response
      );
      oidc = response.ok ? (config?.oidc ?? null) : null;
      reset = Boolean(response.ok && config?.password_reset);
      channel = response.ok ? (config?.channel ?? '') : '';
      edition = response.ok && (config?.edition === 'business' || config?.edition === 'community') ? config.edition : '';
      portalHost = Boolean(response.ok && config?.portal);
    } catch {
      oidc = null;
    }
  });

  /** Gerade im Portal angemeldet: wohin, entscheidet `portalSignedIn` - nicht der Wächter darunter. */
  let routed = false;
  /** Passwort stimmt, jetzt der Code aus der App (Core 1.3.8). */
  let secondFactor = $state(false);
  /** Angemeldet, aber das Unternehmen verlangt einen zweiten Faktor, den der Zugang noch nicht hat. */
  const mustSetUp = $derived(Boolean($currentUser?.two_factor?.setup_required));

  $effect(() => {
    if ($currentUser && !routed && !mustSetUp) goto(start());
  });

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  function teamSignedIn(user: any) {
    secondFactor = false;
    currentUser.set(user);
    authResolved.set(true);
    void refreshBrand(true);
    goto(start());
  }

  /** Nach dem Einrichten weiter wie nach jeder Anmeldung. */
  function setUpDone() {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const user: any = $currentUser;
    const account = modules.portalAccount(user);
    goto(user?.password_set === false && account ? account : start());
  }

  async function submit(event: SubmitEvent) {
    event.preventDefault();
    if (busy) return;

    busy = true;
    const answer = await signIn(username, password);
    busy = false;
    if (answer === SECOND_FACTOR) {
      secondFactor = true;
      return;
    }
    error = answer ?? '';

    if (!error) {
      // Angemeldet gilt das Aussehen des eigenen Zugangs (Portal je Unternehmen), nicht das der Adresse.
      void refreshBrand(true);
      goto(start());
    }
  }

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  function portalSignedIn(user: any) {
    routed = true;
    currentUser.set(user);
    authResolved.set(true);
    void refreshBrand(true);
    if (user?.two_factor?.setup_required) return;
    // Ohne Passwort (Code) auf die Kontoseite - dort legt man eines fest.
    const account = modules.portalAccount(user);
    goto(user?.password_set === false && account ? account : start());
  }
</script>

<svelte:head>
  <title>{t('auth.login.pageTitle')}</title>
</svelte:head>

<!--
  `min-h-dvh` statt `min-h-[70vh]`: die Navigationsleiste rendert nur für
  angemeldete Nutzer, auf dieser Seite ist also die volle Höhe da. `dvh` und
  nicht `vh` wegen der Adressleiste auf Mobilgeräten, und `place-items-center`
  zentriert beide Achsen in einer Deklaration.

  Die Breite bleibt `sm` (384 px). Für zwei Felder ist das richtig - eine
  breitere Karte macht ein Anmeldeformular nicht besser, nur grösser.
-->
<!-- Das Hintergrundbild aus den Einstellungen (Darstellung), hell und dunkel. -->
<BackgroundImage light={brand.loginBackground} dark={brand.loginBackgroundDark} />
<!-- Die Höhe, die die Shell lässt - darunter steht ihr Lizenzhinweis. -->
<PageShell width="sm" padded={false} class="relative z-10 grid h-full place-items-center">
  <div class="w-full space-y-8">
    <!-- Wer nicht angemeldet ist, sieht die Navigationsleiste nicht und damit
         nirgends den Produktnamen. Hier steht er. -->
    <!-- Das Logo in zwei Fassungen: dunkle Schrift auf hellem Grund, weisse auf
         dunklem. Welche gilt, entscheidet dieselbe Klasse `dark` wie überall. -->
    <!-- Mittig über der Karte. -->
    <!-- Ohne `m-0`: das schlüge den Abstand von `space-y` zur Karte. -->
    <!-- Im Portal eines Unternehmens (Stufe 4) dessen Logo - ohne eigenes Logo sein Name. -->
    <h1 class="mx-auto flex w-fit justify-center">
      {#if brand.portal && !brand.portal.logo}
        <span class="text-2xl font-bold tracking-tight">{brand.name}</span>
      {:else}
        <img src={brand.logoLight} alt={brand.name} class="h-10 w-auto dark:hidden" />
        <img src={brand.logoDark} alt={brand.name} class="hidden h-10 w-auto dark:block" />
      {/if}
    </h1>

    <Card class="w-full">
      <CardHeader>
        <CardTitle class="text-lg font-semibold tracking-tight">{t(mustSetUp ? 'auth.twoFactor.requiredTitle' : 'auth.login.title')}</CardTitle>
      </CardHeader>
      <CardContent>
        {#if oidcError}
          <Alert variant="destructive" class="mb-4">
            <CircleAlert />
            <AlertDescription>{oidcError}</AlertDescription>
          </Alert>
        {/if}

        {#if mustSetUp}
          <TwoFactorSettings ondone={setUpDone} />
        {:else if secondFactor}
          <TwoFactorStep onsignedin={teamSignedIn} oncancel={() => ((secondFactor = false), (password = ''))} />
        {:else if portal}
          <PortalLoginForm {reset} teamLink={Boolean(oidc)} onsignedin={portalSignedIn} />
        {:else if oidc}
          <!-- Ein Link, kein fetch: die Anmeldung läuft als ganze Seite über den
               Anmeldedienst und kommt mit einer Sitzung zurück. -->
          <Button href="/api/auth/oidc/login?next=/dashboard" data-sveltekit-reload class="w-full">{oidc.label || t('auth.login.oidc')}</Button>
          <details class="group mt-4">
            <summary class="cursor-pointer text-xs text-muted-foreground select-none hover:text-foreground">
              {t('auth.login.local')}
            </summary>
            <div class="mt-3">
              {@render lokal()}
            </div>
          </details>
        {:else}
          {@render lokal()}
        {/if}
        <!-- In der Karte, nicht darunter: auf dem Hintergrundbild wäre die Zeile kaum lesbar. -->
        {#if edition && !channel}
          <p class="mt-4 border-t pt-4 text-center text-xs text-muted-foreground">
            {t(edition === 'community' ? 'edition.footer.community' : 'edition.footer.business')}
          </p>
        {/if}
        {#if channel}
          <p class="mt-4 flex items-start gap-2 border-t pt-4 text-xs text-muted-foreground">
            <TriangleAlert size={14} class="mt-px shrink-0 text-warning" />
            {t('auth.login.prerelease')}
          </p>
        {/if}
      </CardContent>
    </Card>
    <!-- Hinweise eines Moduls unter der Karte (Steckplatz `login`) - etwa die Zugänge einer Demo. -->
    <SlotOutlet name="login" />
  </div>
</PageShell>

{#snippet lokal()}
  <form class="space-y-4" onsubmit={submit}>
    <div class="space-y-1.5">
      <Label for="username">{t('auth.login.username')}</Label>
      <!-- svelte-ignore a11y_autofocus -->
      <Input
        id="username"
        bind:value={username}
        autocomplete="username"
        autofocus
        aria-invalid={error ? 'true' : undefined}
        aria-describedby={error ? 'login-error' : undefined}
      />
    </div>

    <div class="space-y-1.5">
      <Label for="password">{t('auth.login.password')}</Label>
      <Input
        id="password"
        type="password"
        bind:value={password}
        autocomplete="current-password"
        aria-invalid={error ? 'true' : undefined}
        aria-describedby={error ? 'login-error' : undefined}
      />
    </div>

    {#if error}
      <!-- `Alert` bringt `role="alert"` mit, der Fehler wird also
           vorgelesen, sobald er erscheint. Vorher stand hier ein stummer
           Absatz. -->
      <Alert variant="destructive" id="login-error">
        <CircleAlert />
        <AlertDescription>{error}</AlertDescription>
      </Alert>
    {/if}

    <Button type="submit" class="w-full" disabled={busy || !username || !password}>
      {busy ? t('auth.busy') : t('auth.login.submit')}
    </Button>

    <p class="text-xs text-muted-foreground">
      {#if reset}
        <a href="/passwort" class="hover:text-foreground hover:underline">{t('auth.login.forgot')}</a>
      {:else}
        {oidc ? t('auth.login.localAccountsHint') : t('auth.login.accountsHint')}
      {/if}
    </p>
  </form>
{/snippet}
