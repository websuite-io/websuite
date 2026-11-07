<script lang="ts">
  import { onMount } from 'svelte';
  import { Info, LoaderCircle } from '@lucide/svelte';
  import { Badge } from '#core/design/ui/badge/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import { loadEdition, saveEdition, type EditionStatus } from '#core/api/edition.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';

  /**
   * Der Schritt „Edition“ der Einrichtung, nach der Lizenz: ein Business-Schlüssel ist freiwillig.
   * Ohne ihn läuft die Community Edition. Kam der Schlüssel schon mit der Installation
   * (`--license-key-file`, `WEBSUITE_LICENSE_KEY`), steht hier nur, was erkannt wurde.
   * Ein Schlüssel wird beim Weiter geprüft; ein Fehler steht am Feld und bricht die Einrichtung
   * nicht ab - „Weiter“ ohne Eingabe geht immer.
   */
  interface Props {
    next: () => void;
  }
  let { next }: Props = $props();

  let status = $state<EditionStatus | null>(null);
  let key = $state('');
  let error = $state('');
  let busy = $state(false);

  onMount(async () => {
    try {
      status = await loadEdition();
    } catch {
      // Ohne Antwort geht die Einrichtung ohne diesen Schritt weiter.
      next();
    }
  });

  async function submit(event: SubmitEvent) {
    event.preventDefault();
    error = '';
    if (!key.trim()) return next();
    busy = true;
    try {
      await saveEdition({ key });
      key = '';
      next();
    } catch (e) {
      error = e instanceof Error ? e.message : String(e);
    } finally {
      busy = false;
    }
  }
</script>

{#if status}
  {#if status.edition === 'business'}
    <div class="space-y-4">
      <div class="flex flex-wrap items-center gap-2 rounded-md border bg-muted/40 p-3 text-sm">
        <Badge>{t('edition.business')}</Badge>
        {#if status.plan}<span class="font-medium">{t(`edition.plan.${status.plan}`)}</span>{/if}
        {#if status.customer}<span class="text-muted-foreground">{status.customer}</span>{/if}
      </div>
      <div class="flex justify-end">
        <Button onclick={next}>{t('common.next')}</Button>
      </div>
    </div>
  {:else}
    <form class="space-y-4" onsubmit={submit}>
      <div class="space-y-1.5">
        <div class="flex items-center gap-1.5">
          <Label for="setup-edition-key">{t('edition.setup.field')}</Label>
          <Hint text={t('edition.setup.hint')}>
            <Info size={14} class="text-muted-foreground" aria-label={t('edition.setup.hint')} role="img" />
          </Hint>
        </div>
        <!-- Ein Geheimnis: als Passwortfeld, ohne Vorschläge und ohne Rechtschreibprüfung. -->
        <Input
          id="setup-edition-key"
          type="password"
          bind:value={key}
          autocomplete="off"
          spellcheck={false}
          class="font-mono"
          aria-invalid={Boolean(error)}
          aria-describedby={error ? 'setup-edition-error' : undefined}
        />
        {#if error}<p id="setup-edition-error" class="text-xs text-destructive">{error}</p>{/if}
      </div>
      <div class="flex justify-end">
        <Button type="submit" disabled={busy}>
          {#if busy}<LoaderCircle class="animate-spin" />{/if}
          {t('common.next')}
        </Button>
      </div>
    </form>
  {/if}
{/if}
