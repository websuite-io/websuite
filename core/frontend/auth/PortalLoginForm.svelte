<!--
  Anmelden im Portal in zwei Schritten (Kunden-Portal 0.5) - die Karte der Anmeldeseite unter
  `?portal` oder der Portal-Adresse eines Unternehmens (`LoginPage.svelte`). Erst die E-Mail-Adresse,
  dann klappt darunter auf, was der Server sagt (`portalLogin.ts`): Passwort, Code aus der Mail oder
  der Weg über „Passwort vergessen“. Die Adresse bleibt sichtbar und lässt sich ändern.
-->
<script lang="ts">
  import { onDestroy, tick } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import {
    PortalLoginError,
    cleanCode,
    isCompleteCode,
    portalCode,
    portalPassword,
    secondsLeft,
    startPortalLogin,
    type PortalStep
  } from './portalLogin';
  import TwoFactorStep from './TwoFactorStep.svelte';
  import { needsSecondFactor } from './twoFactor';

  let {
    reset = false,
    teamLink = false,
    onsignedin
  }: {
    /** „Passwort vergessen“ gibt es (SMTP am Server). */
    reset?: boolean;
    /** Der Weg zur Anmeldung des Teams (Anmeldedienst) - nur, wenn es einen gibt. */
    teamLink?: boolean;
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    onsignedin: (user: any) => void;
  } = $props();

  let email = $state('');
  let step = $state<PortalStep | null>(null);
  let password = $state('');
  let code = $state('');
  let minutes = $state(30);
  let busy = $state(false);
  /** Erster Faktor bestanden - jetzt der Code aus der App. */
  let secondFactor = $state(false);
  /** Fehler am Feld - alles andere kommt als Toast. */
  let emailError = $state('');
  let secretError = $state('');

  /** „Code erneut senden“: Zeitpunkt des letzten Versands und Wartezeit. */
  let sentAt = $state(0);
  let resendAfter = $state(60);
  let now = $state(Date.now());
  const timer = setInterval(() => (now = Date.now()), 1000);
  onDestroy(() => clearInterval(timer));
  const wait = $derived(step === 'code' ? secondsLeft(sentAt, resendAfter, now) : 0);

  let passwordInput = $state<HTMLInputElement | null>(null);
  let codeInput = $state<HTMLInputElement | null>(null);
  let emailInput = $state<HTMLInputElement | null>(null);

  function fail(error: unknown, field?: 'email' | 'secret') {
    const message = (error as Error).message;
    if (field && error instanceof PortalLoginError && (error.status === 400 || error.status === 401)) {
      if (field === 'email') emailError = message;
      else secretError = message;
    } else {
      toast.error(message);
    }
  }

  async function start(resend = false) {
    busy = true;
    emailError = secretError = '';
    try {
      const answer = await startPortalLogin(email.trim());
      step = answer.step;
      if (answer.step === 'code') {
        minutes = answer.minutes ?? 30;
        resendAfter = answer.resend_after ?? 60;
        sentAt = now = Date.now();
        code = '';
        toast.success(t(resend ? 'auth.portal.codeResent' : 'auth.portal.codeSent'), {
          description: t('auth.portal.codeSentHint', { minutes })
        });
      }
      await tick();
      (answer.step === 'password' ? passwordInput : answer.step === 'code' ? codeInput : null)?.focus();
    } catch (error) {
      fail(error, 'email');
    } finally {
      busy = false;
    }
  }

  async function finish() {
    busy = true;
    secretError = '';
    try {
      const answer = step === 'password' ? await portalPassword(email.trim(), password) : await portalCode(email.trim(), code);
      // Mit zweitem Faktor (Core 1.3.8) erst noch der Code aus der App - auch nach dem Code per Mail.
      if (needsSecondFactor(answer)) secondFactor = true;
      else onsignedin(answer);
    } catch (error) {
      fail(error, 'secret');
      if (step === 'code') code = '';
    } finally {
      busy = false;
    }
  }

  async function submit(event: SubmitEvent) {
    event.preventDefault();
    if (busy) return;
    if (step === null) await start();
    else if (step === 'password' && password) await finish();
    else if (step === 'code' && isCompleteCode(code)) await finish();
  }

  async function change() {
    step = null;
    password = code = '';
    emailError = secretError = '';
    await tick();
    emailInput?.focus();
  }

  function typed(event: Event) {
    code = cleanCode((event.currentTarget as HTMLInputElement).value);
    (event.currentTarget as HTMLInputElement).value = code;
    secretError = '';
    // Sechs Ziffern - etwa aus der Mail eingefügt oder vom Handy vorgeschlagen: gleich anmelden.
    if (isCompleteCode(code) && !busy) void finish();
  }
</script>

{#if secondFactor}
  <TwoFactorStep {onsignedin} oncancel={() => ((secondFactor = false), change())} />
{:else}
<form class="space-y-4" onsubmit={submit}>
  <div class="space-y-1.5">
    <div class="flex items-center justify-between gap-2">
      <Label for="portal-email">{t('auth.portal.email')}</Label>
      {#if step}
        <button type="button" class="text-xs text-muted-foreground hover:text-foreground hover:underline" onclick={change}>
          {t('auth.portal.change')}
        </button>
      {/if}
    </div>
    <!-- svelte-ignore a11y_autofocus -->
    <Input
      id="portal-email"
      type="text"
      inputmode="email"
      bind:ref={emailInput}
      bind:value={email}
      autocomplete="username"
      autocapitalize="off"
      spellcheck={false}
      autofocus
      readonly={step !== null}
      class={step !== null ? 'bg-muted/40 text-muted-foreground' : ''}
      aria-invalid={emailError ? 'true' : undefined}
      aria-describedby={emailError ? 'portal-email-error' : undefined}
    />
    {#if emailError}<p id="portal-email-error" role="alert" class="text-sm text-destructive">{emailError}</p>{/if}
  </div>

  {#if step === null}
    <Button type="submit" class="w-full" disabled={busy || !email.trim()}>{busy ? t('auth.busy') : t('auth.portal.next')}</Button>
  {:else if step === 'password'}
    <div class="space-y-1.5">
      <div class="flex items-center justify-between gap-2">
        <Label for="portal-password">{t('auth.login.password')}</Label>
        {#if reset}
          <a href="/passwort" class="text-xs text-muted-foreground hover:text-foreground hover:underline">{t('auth.login.forgot')}</a>
        {/if}
      </div>
      <Input
        id="portal-password"
        type="password"
        bind:ref={passwordInput}
        bind:value={password}
        autocomplete="current-password"
        aria-invalid={secretError ? 'true' : undefined}
        aria-describedby={secretError ? 'portal-secret-error' : undefined}
      />
      {#if secretError}<p id="portal-secret-error" role="alert" class="text-sm text-destructive">{secretError}</p>{/if}
    </div>
    <Button type="submit" class="w-full" disabled={busy || !password}>{busy ? t('auth.busy') : t('auth.login.submit')}</Button>
  {:else if step === 'code'}
    <div class="space-y-1.5">
      <div class="flex items-center justify-between gap-2">
        <Label for="portal-code">{t('auth.portal.code')}</Label>
        <button
          type="button"
          class="text-xs text-muted-foreground tabular-nums enabled:hover:text-foreground enabled:hover:underline disabled:opacity-60"
          disabled={busy || wait > 0}
          onclick={() => start(true)}
        >
          {wait > 0 ? t('auth.portal.resendIn', { seconds: wait }) : t('auth.portal.resend')}
        </button>
      </div>
      <Input
        id="portal-code"
        bind:ref={codeInput}
        value={code}
        oninput={typed}
        inputmode="numeric"
        autocomplete="one-time-code"
        pattern="[0-9]*"
        maxlength={6}
        placeholder="000000"
        class="h-12 text-center font-mono text-2xl tracking-[0.5em] placeholder:text-muted-foreground/40"
        aria-invalid={secretError ? 'true' : undefined}
        aria-describedby={secretError ? 'portal-secret-error' : 'portal-code-hint'}
      />
      {#if secretError}
        <p id="portal-secret-error" role="alert" class="text-sm text-destructive">{secretError}</p>
      {:else}
        <p id="portal-code-hint" class="text-xs text-muted-foreground">{t('auth.portal.codeHint', { minutes })}</p>
      {/if}
    </div>
    <Button type="submit" class="w-full" disabled={busy || !isCompleteCode(code)}>{busy ? t('auth.busy') : t('auth.login.submit')}</Button>
  {:else}
    <div class="rounded-md border bg-muted/40 p-3 text-sm">
      {reset ? t('auth.portal.needsPassword') : t('auth.portal.needsPasswordNoMail')}
    </div>
    {#if reset}
      <Button href="/passwort" class="w-full">{t('auth.portal.setPassword')}</Button>
    {/if}
  {/if}

  {#if teamLink}
    <p class="text-xs text-muted-foreground">
      <a href="/login?team" class="hover:text-foreground hover:underline">{t('auth.portal.team')}</a>
    </p>
  {/if}
</form>
{/if}
