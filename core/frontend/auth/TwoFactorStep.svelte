<!--
  Der zweite Schritt der Anmeldung (Core 1.3.8): der Code aus der Authenticator-App - oder ein
  Wiederherstellungscode. Erscheint, wenn Passwort, Code per Mail oder Anmeldelink mit
  `{"two_factor": true}` antworten (`twoFactor.ts`). Sechs Ziffern melden gleich an.
-->
<script lang="ts">
  import { onMount, tick } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { TwoFactorError, cleanSecondFactor, isCompleteSecondFactor, verifyTwoFactor } from './twoFactor';

  let {
    onsignedin,
    oncancel
  }: {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    onsignedin: (user: any) => void;
    /** Zurück zum ersten Schritt - etwa, wenn die offene Anmeldung abgelaufen ist. */
    oncancel: () => void;
  } = $props();

  let code = $state('');
  let recovery = $state(false);
  let busy = $state(false);
  let error = $state('');
  let input = $state<HTMLInputElement | null>(null);

  onMount(() => input?.focus());

  async function finish() {
    if (busy || !isCompleteSecondFactor(code, recovery)) return;
    busy = true;
    error = '';
    try {
      onsignedin(await verifyTwoFactor(code));
    } catch (e) {
      const failure = e as TwoFactorError;
      if (failure.status === 410) {
        toast.error(failure.message);
        oncancel();
      } else if (failure.status === 400 || failure.status === 401) {
        error = failure.message;
      } else {
        toast.error(failure.message);
      }
      code = '';
    } finally {
      busy = false;
    }
  }

  function typed(event: Event) {
    const field = event.currentTarget as HTMLInputElement;
    code = cleanSecondFactor(field.value, recovery);
    field.value = code;
    error = '';
    if (!recovery && isCompleteSecondFactor(code, false)) void finish();
  }

  async function switchMode() {
    recovery = !recovery;
    code = error = '';
    await tick();
    input?.focus();
  }
</script>

<form
  class="space-y-4"
  onsubmit={(event) => {
    event.preventDefault();
    void finish();
  }}
>
  <div class="space-y-1.5">
    <Label for="second-factor">{t(recovery ? 'auth.twoFactor.recoveryCode' : 'auth.twoFactor.appCode')}</Label>
    <Input
      id="second-factor"
      bind:ref={input}
      value={code}
      oninput={typed}
      inputmode={recovery ? 'text' : 'numeric'}
      autocomplete="one-time-code"
      autocapitalize="off"
      spellcheck={false}
      maxlength={recovery ? 19 : 6}
      placeholder={recovery ? 'xxxx-xxxx-xxxx-xxxx' : '000000'}
      class={recovery
        ? 'h-12 text-center font-mono text-lg'
        : 'h-12 text-center font-mono text-2xl tracking-[0.5em] placeholder:text-muted-foreground/40'}
      aria-invalid={error ? 'true' : undefined}
      aria-describedby={error ? 'second-factor-error' : 'second-factor-hint'}
    />
    {#if error}
      <p id="second-factor-error" role="alert" class="text-sm text-destructive">{error}</p>
    {:else}
      <p id="second-factor-hint" class="text-xs text-muted-foreground">
        {t(recovery ? 'auth.twoFactor.recoveryHint' : 'auth.twoFactor.appHint')}
      </p>
    {/if}
  </div>
  <Button type="submit" class="w-full" disabled={busy || !isCompleteSecondFactor(code, recovery)}>
    {busy ? t('auth.busy') : t('auth.login.submit')}
  </Button>
  <div class="flex flex-wrap items-center justify-between gap-2 text-xs">
    <button type="button" class="text-muted-foreground hover:text-foreground hover:underline" onclick={switchMode}>
      {t(recovery ? 'auth.twoFactor.useApp' : 'auth.twoFactor.useRecovery')}
    </button>
    <button type="button" class="text-muted-foreground hover:text-foreground hover:underline" onclick={oncancel}>
      {t('auth.twoFactor.back')}
    </button>
  </div>
</form>
