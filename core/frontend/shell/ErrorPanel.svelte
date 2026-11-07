<!--
  Was erscheint, wenn eine Seite scheitert - statt eines weissen Schirms.

  Zweimal benutzt: als Fehlergrenze um den Inhalt in `Shell.svelte` (ein
  Fehler beim Zeichnen einer Modulseite nimmt die Kopfzeile nicht mit, man
  kommt weiter in jede andere App) und als Fehlerseite des Routers
  (`src/routes/+error.svelte`, etwa für eine Adresse, die es nicht gibt).
-->
<script lang="ts">
  import { Alert, AlertDescription, AlertTitle } from '#core/design/ui/alert/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { TriangleAlert } from '@lucide/svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';

  let {
    title,
    message = '',
    status = null,
    retry = null
  }: {
    title?: string;
    message?: string;
    status?: number | null;
    /** Neu zeichnen, ohne die Seite zu laden - bei der Fehlergrenze. */
    retry?: (() => void) | null;
  } = $props();
</script>

<div class="mx-auto w-full max-w-xl px-4 py-12">
  <Alert variant={status === 404 ? 'warning' : 'destructive'}>
    <TriangleAlert />
    <AlertTitle>{title ?? t('shell.error.title')}</AlertTitle>
    <AlertDescription>
      {#if message}<p class="break-words">{message}</p>{/if}
      <p>{t('shell.error.restRuns')}</p>
    </AlertDescription>
  </Alert>
  <div class="mt-4 flex flex-wrap gap-2">
    {#if retry}
      <Button onclick={retry}>{t('common.retry')}</Button>
    {:else}
      <Button onclick={() => location.reload()}>{t('shell.reload')}</Button>
    {/if}
    <Button variant="outline" href="/dashboard">{t('shell.toDashboard')}</Button>
  </div>
</div>
