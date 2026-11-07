<!--
  Zweiter Faktor (Core 1.3.8) - einrichten mit QR-Code, bestätigen, Wiederherstellungscodes,
  abschalten. Steht unter Mein Konto (Team, lokale Konten) und auf der Kontoseite des Portals; mit
  `required` auch dort, wo ein Portal-Zugang ihn einrichten muss, bevor er weiterkommt.
  Konten aus dem Anmeldedienst sehen den Abschnitt nicht - der Faktor liegt dort.
-->
<script lang="ts">
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { Copy, Download } from '@lucide/svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import InfoHint from '#core/design/InfoHint.svelte';
  import SettingsSection from '#core/platform/SettingsSection.svelte';
  import { currentUser } from '#core/auth/auth.ts';
  import { language, t } from '#core/i18n/i18n.svelte.ts';
  import {
    TwoFactorError,
    beginTwoFactor,
    cleanSecondFactor,
    confirmTwoFactor,
    disableTwoFactor,
    groupSecret,
    isCompleteSecondFactor,
    qrPath,
    renewRecoveryCodes,
    revokeProgramAccess,
    twoFactorStatus,
    type TwoFactorSetup,
    type TwoFactorStatus
  } from './twoFactor';

  let { ondone }: { /** Eingerichtet (und die Codes gesehen) - etwa, um ins Portal weiterzugehen. */ ondone?: () => void } = $props();

  let status = $state<TwoFactorStatus | null>(null);
  let setup = $state<TwoFactorSetup | null>(null);
  let codes = $state<string[] | null>(null);
  /** Schlüssel und Tokens von vor dem Einrichten - nach dem Bestätigen einmal zum Widerrufen angeboten. */
  let oldAccess = $state(0);
  let code = $state('');
  let busy = $state(false);
  let error = $state('');
  /** Neue Codes oder Abschalten - beides braucht einen Code aus der App. */
  let action = $state<'renew' | 'disable' | null>(null);

  const qr = $derived(setup ? qrPath(setup.uri) : null);

  onMount(async () => {
    try {
      status = await twoFactorStatus();
    } catch (e) {
      toast.error((e as Error).message);
    }
  });

  function syncUser(next: TwoFactorStatus) {
    status = next;
    currentUser.update((user) =>
      user ? { ...user, two_factor: { enabled: next.enabled, required: next.required, available: next.available, setup_required: next.setup_required } } : user
    );
  }

  async function run(job: () => Promise<void>) {
    busy = true;
    error = '';
    try {
      await job();
    } catch (e) {
      const failure = e as TwoFactorError;
      if (failure.status === 400) error = failure.message;
      else toast.error(failure.message);
    } finally {
      busy = false;
    }
  }

  const start = () =>
    run(async () => {
      setup = await beginTwoFactor();
      code = '';
    });

  const confirm = () =>
    run(async () => {
      const answer = await confirmTwoFactor(code);
      codes = answer.recovery_codes;
      oldAccess = answer.program_access ?? 0;
      setup = null;
      code = '';
      syncUser(answer);
      toast.success(t('auth.twoFactor.enabled'));
    });

  const finishAction = () =>
    run(async () => {
      if (action === 'renew') {
        const answer = await renewRecoveryCodes(code);
        codes = answer.recovery_codes;
        syncUser(answer);
      } else if (action === 'disable') {
        syncUser(await disableTwoFactor(code));
        toast.success(t('auth.twoFactor.disabled'));
      }
      action = null;
      code = '';
    });

  function typed(event: Event, recovery = false) {
    const field = event.currentTarget as HTMLInputElement;
    code = cleanSecondFactor(field.value, recovery);
    field.value = code;
    error = '';
  }

  async function copy(text: string) {
    try {
      await navigator.clipboard.writeText(text);
      toast.success(t('auth.twoFactor.copied'));
    } catch {
      toast.error(t('auth.twoFactor.copyFailed'));
    }
  }

  function download() {
    if (!codes) return;
    const blob = new Blob([`${t('auth.twoFactor.recoveryTitle')}\n\n${codes.join('\n')}\n`], { type: 'text/plain' });
    const link = document.createElement('a');
    link.href = URL.createObjectURL(blob);
    link.download = 'wiederherstellungscodes.txt';
    link.click();
    URL.revokeObjectURL(link.href);
  }

  const revokeOld = () =>
    run(async () => {
      const { revoked } = await revokeProgramAccess();
      oldAccess = 0;
      toast.success(t('auth.twoFactor.accessRevoked', { count: revoked }));
    });

  function done() {
    codes = null;
    oldAccess = 0;
    ondone?.();
  }
</script>

{#if status === null}
  <Skeleton class="h-24 w-full" />
{:else if status.available}
  <SettingsSection title={t('auth.twoFactor.title')} description={t('auth.twoFactor.description')}>
    {#if codes}
      <div class="space-y-4">
        <p class="text-sm font-medium">{t('auth.twoFactor.recoveryTitle')}</p>
        <ul class="grid grid-cols-1 gap-1 rounded-md border bg-muted/40 p-3 font-mono text-sm sm:grid-cols-2" aria-label={t('auth.twoFactor.recoveryTitle')}>
          {#each codes as entry (entry)}<li>{entry}</li>{/each}
        </ul>
        <p class="text-xs text-muted-foreground">{t('auth.twoFactor.recoveryOnce')}</p>
        {#if oldAccess > 0}
          <div class="flex flex-wrap items-center gap-2 rounded-md border bg-muted/40 p-3 text-sm">
            <span>{t('auth.twoFactor.oldAccess', { count: oldAccess })}</span>
            <InfoHint text={t('auth.twoFactor.oldAccessHint')} />
            <Button variant="outline" size="sm" class="ml-auto" disabled={busy} onclick={revokeOld}>{t('auth.twoFactor.revokeAccess')}</Button>
          </div>
        {/if}
        <div class="flex flex-wrap gap-2">
          <Button onclick={done}>{t('auth.twoFactor.saved')}</Button>
          <Button variant="outline" onclick={() => copy(codes?.join('\n') ?? '')}><Copy />{t('auth.twoFactor.copy')}</Button>
          <Button variant="outline" onclick={download}><Download />{t('auth.twoFactor.download')}</Button>
        </div>
      </div>
    {:else if setup && qr}
      <form
        class="space-y-4"
        onsubmit={(event) => {
          event.preventDefault();
          if (isCompleteSecondFactor(code, false)) void confirm();
        }}
      >
        <p class="text-sm font-medium">{t('auth.twoFactor.scan')}</p>
        <div class="flex flex-col gap-4 sm:flex-row sm:items-start">
          <!-- Schwarz auf Weiß in beiden Darstellungen - so liest jede Kamera den Code. -->
          <svg
            viewBox="0 0 {qr.size} {qr.size}"
            class="size-48 shrink-0 rounded-md border bg-white text-black"
            shape-rendering="crispEdges"
            role="img"
            aria-label={t('auth.twoFactor.qrLabel', { issuer: setup.issuer })}
          >
            <path d={qr.d} fill="currentColor" />
          </svg>
          <div class="min-w-0 space-y-1.5">
            <Label for="two-factor-secret">{t('auth.twoFactor.manual')}</Label>
            <div class="flex items-center gap-2">
              <code id="two-factor-secret" class="rounded-md border bg-muted/40 p-2 font-mono text-xs break-all">{groupSecret(setup.secret)}</code>
              <Hint text={t('auth.twoFactor.copy')}>
                <Button variant="ghost" size="icon" aria-label={t('auth.twoFactor.copy')} onclick={() => copy(setup?.secret ?? '')}><Copy /></Button>
              </Hint>
            </div>
          </div>
        </div>
        <div class="space-y-1.5">
          <Label for="two-factor-confirm">{t('auth.twoFactor.appCode')}</Label>
          <Input
            id="two-factor-confirm"
            value={code}
            oninput={(event) => typed(event)}
            inputmode="numeric"
            autocomplete="one-time-code"
            maxlength={6}
            placeholder="000000"
            class="h-11 max-w-48 text-center font-mono text-xl tracking-[0.4em] placeholder:text-muted-foreground/40"
            aria-invalid={error ? 'true' : undefined}
            aria-describedby={error ? 'two-factor-error' : undefined}
          />
          {#if error}<p id="two-factor-error" role="alert" class="text-sm text-destructive">{error}</p>{/if}
        </div>
        <div class="flex flex-wrap gap-2">
          <Button type="submit" disabled={busy || !isCompleteSecondFactor(code, false)}>{busy ? t('auth.busy') : t('auth.twoFactor.confirm')}</Button>
          <Button variant="outline" type="button" onclick={() => ((setup = null), (code = error = ''))}>{t('auth.twoFactor.cancel')}</Button>
        </div>
      </form>
    {:else if status.enabled}
      <div class="space-y-4">
        <p class="text-sm">
          <span class="mr-2 inline-block size-2 rounded-full bg-success align-middle" aria-hidden="true"></span>{t('auth.twoFactor.on', {
            date: status.confirmed_at ? new Date(status.confirmed_at).toLocaleDateString(language.locale) : ''
          })}
          <span class="text-muted-foreground">· {t('auth.twoFactor.left', { count: status.recovery_left })}</span>
        </p>
        {#if action}
          <form
            class="space-y-4"
            onsubmit={(event) => {
              event.preventDefault();
              if (code.length >= 6) void finishAction();
            }}
          >
            <div class="space-y-1.5">
              <Label for="two-factor-action">{t('auth.twoFactor.codeToConfirm')}</Label>
              <Input
                id="two-factor-action"
                value={code}
                oninput={(event) => typed(event, code.length > 6 || /[a-z-]/.test(code))}
                autocomplete="one-time-code"
                autocapitalize="off"
                class="max-w-64 font-mono"
                aria-invalid={error ? 'true' : undefined}
                aria-describedby={error ? 'two-factor-action-error' : undefined}
              />
              {#if error}<p id="two-factor-action-error" role="alert" class="text-sm text-destructive">{error}</p>{/if}
            </div>
            <div class="flex flex-wrap gap-2">
              <Button type="submit" variant={action === 'disable' ? 'destructive' : 'default'} disabled={busy || code.length < 6}>
                {t(action === 'disable' ? 'auth.twoFactor.disable' : 'auth.twoFactor.renew')}
              </Button>
              <Button variant="outline" type="button" onclick={() => ((action = null), (code = error = ''))}>{t('auth.twoFactor.cancel')}</Button>
            </div>
          </form>
        {:else}
          <div class="flex flex-wrap gap-2">
            <Button variant="outline" onclick={() => (action = 'renew')}>{t('auth.twoFactor.renew')}</Button>
            {#if !status.required}
              <Button variant="outline" onclick={() => (action = 'disable')}>{t('auth.twoFactor.disable')}</Button>
            {/if}
          </div>
        {/if}
      </div>
    {:else}
      <div class="flex flex-wrap items-center gap-2">
        {#if status.required}<p class="w-full text-sm">{t('auth.twoFactor.requiredNow')}</p>{/if}
        <Button disabled={busy} onclick={start}>{t('auth.twoFactor.setup')}</Button>
      </div>
    {/if}
  </SettingsSection>
{/if}
