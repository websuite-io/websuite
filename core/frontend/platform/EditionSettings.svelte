<script lang="ts">
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { KeyRound } from '@lucide/svelte';
  import { Badge } from '#design/ui/badge/index.ts';
  import { Button } from '#design/ui/button/index.ts';
  import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from '#design/ui/dialog/index.ts';
  import { Input } from '#design/ui/input/index.ts';
  import { Label } from '#design/ui/label/index.ts';
  import Hint from '#design/Hint.svelte';
  import SettingsSection from '#core/platform/SettingsSection.svelte';
  import {
    checkEdition,
    loadEdition,
    releaseServer,
    removeEditionKey,
    saveEdition,
    type EditionRole,
    type EditionStatus
  } from '#core/api/edition.ts';
  import { currentUser } from '#core/auth/auth.ts';
  import { language, t } from '#core/i18n/i18n.svelte.ts';

  /**
   * Die Edition in Einstellungen → Über: Community oder Business, bei Business die Lizenz
   * (Updates oder Support), Kunde, Ablauf und die Endung des Schlüssels. Eintragen, ändern und
   * entfernen darf nur ein Administrator; der Server verlangt dafür eine frische Anmeldung
   * (`http.ts` fragt danach). Der Schlüssel steht nie in der Oberfläche, nur seine letzten
   * vier Zeichen.
   */
  let status = $state<EditionStatus | null>(null);
  let open = $state(false);
  let key = $state('');
  let error = $state('');
  let busy = $state(false);

  const staff = $derived(Boolean($currentUser?.is_staff));
  const business = $derived(status?.edition === 'business');
  const date = $derived(new Intl.DateTimeFormat(language.locale, { dateStyle: 'medium' }));

  onMount(async () => {
    try {
      status = await loadEdition();
    } catch {
      // Ohne Antwort bleibt die Karte weg - die Seite hängt nicht daran.
    }
  });

  async function save(event: SubmitEvent) {
    event.preventDefault();
    busy = true;
    error = '';
    try {
      status = await saveEdition({ key });
      key = '';
      open = false;
      toast.success(t('edition.saved'));
    } catch (e) {
      error = e instanceof Error ? e.message : String(e);
    } finally {
      busy = false;
    }
  }

  async function remove() {
    try {
      status = await removeEditionKey();
      toast.success(t('edition.removed'));
    } catch (e) {
      toast.error(e instanceof Error ? e.message : String(e));
    }
  }

  async function release() {
    if (!confirm(t('edition.release.confirm'))) return;
    try {
      status = await releaseServer();
      toast.success(t('edition.released'));
    } catch (e) {
      toast.error(e instanceof Error ? e.message : String(e));
    }
  }

  async function check() {
    busy = true;
    try {
      status = await checkEdition();
      toast.success(t('edition.online.checked'));
    } catch (e) {
      toast.error(e instanceof Error ? e.message : String(e));
    } finally {
      busy = false;
    }
  }

  const dateTime = $derived(new Intl.DateTimeFormat(language.locale, { dateStyle: 'medium', timeStyle: 'short' }));
  const onlineLabel = $derived(
    !status?.online
      ? ''
      : status.online.state === 'ok'
        ? t('edition.online.ok')
        : status.online.state === 'unreachable'
          ? t('edition.online.unreachable')
          : t('edition.online.refused')
  );
  const onlineColor = $derived(
    status?.online?.state === 'ok' ? 'bg-primary' : status?.online?.state === 'unreachable' ? 'bg-muted-foreground' : 'bg-destructive'
  );

  async function setRole(role: EditionRole) {
    if (!status || status.role === role) return;
    try {
      status = await saveEdition({ role });
      toast.success(t('edition.roleSaved'));
    } catch (e) {
      toast.error(e instanceof Error ? e.message : String(e));
    }
  }

  function openDialog() {
    key = '';
    error = '';
    open = true;
  }
</script>

{#if status}
  <SettingsSection title={t('edition.title')}>
    <div class="space-y-4 text-sm">
      <dl class="grid gap-x-8 gap-y-2 sm:grid-cols-[auto_1fr]">
        <dt class="text-muted-foreground">{t('edition.title')}</dt>
        <dd class="flex flex-wrap items-center gap-2">
          <Badge variant={business ? 'default' : 'outline'}>{t(business ? 'edition.business' : 'edition.community')}</Badge>
          {#if status.plan}<span class="font-medium">{t(`edition.plan.${status.plan}`)}</span>{/if}
          {#if business && status.role === 'test'}<Badge variant="secondary">{t('edition.test')}</Badge>{/if}
        </dd>

        {#if business}
          {#if status.customer}
            <dt class="text-muted-foreground">{t('edition.customer')}</dt>
            <dd>{status.customer}</dd>
          {/if}
          <dt class="text-muted-foreground">{t('edition.expires')}</dt>
          <dd>{status.expires ? date.format(new Date(status.expires)) : t('edition.noExpiry')}</dd>
        {/if}

        {#if status.key_hint}
          <dt class="text-muted-foreground">{t('edition.key')}</dt>
          <dd class="flex items-center gap-2">
            <!-- Nur die Endung: der Schlüssel selbst verlässt den Server nicht. -->
            <span class="font-mono">…{status.key_hint}</span>
            <Hint text={t(status.reason ? 'edition.status.bad' : 'edition.status.ok')}>
              <span
                class="size-2 rounded-full {status.reason ? 'bg-destructive' : 'bg-primary'}"
                role="img"
                aria-label={t(status.reason ? 'edition.status.bad' : 'edition.status.ok')}
              ></span>
            </Hint>
            {#if status.source === 'env'}<span class="text-muted-foreground">{t('edition.source.env')}</span>{/if}
          </dd>
        {/if}

        {#if status.online}
          <dt class="text-muted-foreground">{t('edition.online')}</dt>
          <dd class="flex flex-wrap items-center gap-2">
            <Hint text={onlineLabel}>
              <span class="size-2 rounded-full {onlineColor}" role="img" aria-label={onlineLabel}></span>
            </Hint>
            <span>{status.online.checked_at ? dateTime.format(new Date(status.online.checked_at)) : t('edition.online.never')}</span>
            {#if staff}
              <Button size="sm" variant="ghost" disabled={busy} onclick={check}>{t('edition.online.check')}</Button>
            {/if}
          </dd>
        {/if}

        {#if business}
          <dt class="text-muted-foreground">{t('edition.role')}</dt>
          <dd>
            <div class="inline-flex gap-2" role="group" aria-label={t('edition.role')}>
              {#each ['production', 'test'] as const as role}
                <Button
                  size="sm"
                  variant={status.role === role ? 'secondary' : 'ghost'}
                  aria-pressed={status.role === role}
                  disabled={!staff}
                  onclick={() => setRole(role)}
                >
                  {t(`edition.role.${role}`)}
                </Button>
              {/each}
            </div>
          </dd>
        {/if}
      </dl>

      {#if status.reason}
        <!-- Ein Schlüssel, der nicht gilt: Ladefehler-Art, bleibt an Ort und Stelle. -->
        <p class="text-destructive">{t(`edition.reason.${status.reason}`)}</p>
      {/if}

      {#if staff}
        <div class="flex flex-wrap gap-2">
          <Button onclick={openDialog}><KeyRound size={16} class="mr-1.5" />{t(status.key_hint ? 'edition.change' : 'edition.add')}</Button>
          {#if status.source === 'file'}
            <Button variant="ghost" onclick={remove}>{t('edition.remove')}</Button>
          {/if}
          {#if status.online && status.key_hint}
            <Hint text={t('edition.release.hint')}>
              <Button variant="ghost" onclick={release}>{t('edition.release')}</Button>
            </Hint>
          {/if}
        </div>
      {/if}
    </div>
  </SettingsSection>

  <Dialog bind:open>
    <DialogContent class="sm:max-w-md">
      <DialogHeader>
        <DialogTitle class="flex items-center gap-2"><KeyRound class="size-4" />{t('edition.dialog.title')}</DialogTitle>
      </DialogHeader>
      <form onsubmit={save} class="space-y-4">
        <div class="space-y-1.5">
          <Label for="edition-key">{t('edition.dialog.label')}</Label>
          <!-- Ein Geheimnis: als Passwortfeld, ohne Vorschläge und ohne Rechtschreibprüfung. -->
          <Input
            id="edition-key"
            type="password"
            bind:value={key}
            autocomplete="off"
            spellcheck={false}
            class="font-mono"
            aria-invalid={Boolean(error)}
            aria-describedby={error ? 'edition-key-error' : undefined}
          />
          {#if error}<p id="edition-key-error" class="text-xs text-destructive">{error}</p>{/if}
        </div>
        <DialogFooter>
          <Button type="button" variant="ghost" onclick={() => (open = false)}>{t('common.cancel')}</Button>
          <Button type="submit" disabled={busy || !key.trim()}>{t('edition.dialog.save')}</Button>
        </DialogFooter>
      </form>
    </DialogContent>
  </Dialog>
{/if}
