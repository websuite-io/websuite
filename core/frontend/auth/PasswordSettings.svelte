<script lang="ts">
  import { toast } from 'svelte-sonner';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Field, FieldDescription, FieldError, FieldLabel } from '#core/design/ui/field/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import SettingsSection from '#core/platform/SettingsSection.svelte';
  import { changePassword } from '#core/api/account.ts';
  import { currentUser } from '#core/auth/auth.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';

  /**
   * Passwort wechseln - mit eigenem Formular, bewusst nicht im Sammelspeichern.
   *
   * Ein Passwortwechsel ist keine Einstellung unter anderen: er kann an einer
   * Regel scheitern, und er darf nicht nebenbei mit vier Punktabzügen zusammen
   * abgeschickt werden. Deshalb ein eigener Knopf, der genau eine Sache tut.
   *
   * Das alte Passwort wird abgefragt, obwohl die Sitzung gültig ist. Es ist das
   * Einzige, was zwischen einem geliehenen, entsperrten Browser und einem
   * übernommenen Konto steht.
   */

  let current = $state('');
  let next = $state('');
  let repeat = $state('');
  let busy = $state(false);
  let error = $state('');

  let mismatch = $derived(repeat.length > 0 && next !== repeat);
  /** Noch kein Passwort (Portal-Konto mit Anmeldelink): das erste braucht kein altes. */
  let first = $derived($currentUser?.password_set === false);
  let ready = $derived(
    (first || current.length > 0) && next.length > 0 && repeat.length > 0 && !mismatch && !busy
  );

  async function submit(event: SubmitEvent) {
    event.preventDefault();
    if (!ready) return;

    busy = true;
    error = '';
    const result = await changePassword(current, next);
    busy = false;

    if (!result.ok) {
      // Die Meldung kommt vom Server und sagt, *welche* Regel verletzt wurde -
      // „Dieses Passwort ist zu kurz. Es muss mindestens 8 Zeichen enthalten."
      error = result.message;
      return;
    }

    current = '';
    next = '';
    repeat = '';
    // Ab jetzt gibt es eines - das Banner im Portal verschwindet.
    currentUser.update((user) => (user ? { ...user, password_set: true } : user));
    // Toast und nicht inline: wer hier fertig ist, hat den Knopf oft schon aus
    // dem Blick. Die Sitzung bleibt bestehen - dafür sorgt der Server.
    toast.success(t('auth.password.changed'), {
      description: t('auth.password.changedDescription')
    });
  }
</script>

<SettingsSection
  title={t(first ? 'auth.password.firstTitle' : 'auth.password.title')}
  description={t(first ? 'auth.password.firstDescription' : 'auth.password.description')}
>
  <!-- Zwei Spalten: das Formular füllt die Karte, statt rechts eine leere
       Hälfte zu lassen. Oben das aktuelle, darunter die zwei neuen. -->
  <form class="space-y-4" onsubmit={submit}>
    {#if !first}
    <div class="grid gap-4 sm:grid-cols-2">
    <Field>
      {#snippet children()}
        <FieldLabel for="current-password">
          {#snippet children()}{t('auth.password.current')}{/snippet}
        </FieldLabel>
        <Input
          id="current-password"
          type="password"
          autocomplete="current-password"
          bind:value={current}
          aria-invalid={error ? 'true' : undefined}
        />
      {/snippet}
    </Field>
    </div>
    {/if}

    <div class="grid items-start gap-4 sm:grid-cols-2">
    <Field>
      {#snippet children()}
        <FieldLabel for="new-password">
          {#snippet children()}{t('auth.password.new')}{/snippet}
        </FieldLabel>
        <Input
          id="new-password"
          type="password"
          autocomplete="new-password"
          bind:value={next}
          aria-invalid={error ? 'true' : undefined}
        />
        <FieldDescription>
          {#snippet children()}{t('auth.password.rules')}{/snippet}
        </FieldDescription>
      {/snippet}
    </Field>

    <Field data-invalid={mismatch ? 'true' : undefined}>
      {#snippet children()}
        <FieldLabel for="repeat-password">
          {#snippet children()}{t('auth.password.repeat')}{/snippet}
        </FieldLabel>
        <Input
          id="repeat-password"
          type="password"
          autocomplete="new-password"
          bind:value={repeat}
          aria-invalid={mismatch ? 'true' : undefined}
        />
        {#if mismatch}
          <FieldError>
            {#snippet children()}{t('auth.password.mismatch')}{/snippet}
          </FieldError>
        {/if}
      {/snippet}
    </Field>
    </div>

    {#if error}
      <!-- Die echte Meldung des Servers, nicht „Es ist ein Fehler
           aufgetreten": bei einem Passwort steht darin, was zu tun ist. -->
      <p class="text-sm text-destructive" role="alert">{error}</p>
    {/if}

    <Button type="submit" disabled={!ready}>
      {busy ? t('auth.busy') : t(first ? 'auth.password.firstTitle' : 'auth.password.title')}
    </Button>
  </form>
</SettingsSection>
