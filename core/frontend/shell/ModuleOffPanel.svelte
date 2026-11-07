<!--
  Statt der Seite eines abgeschalteten Moduls. Die Daten sind nicht weg - das
  sagt dieser Hinweis ausdrücklich, weil „Modul aus“ sonst wie „gelöscht“ wirkt.
-->
<script lang="ts">
  import { Alert, AlertDescription, AlertTitle } from '#core/design/ui/alert/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Lock, PowerOff } from '@lucide/svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';

  /** `forbidden`: eingeschaltet, aber nicht für die Gruppen dieses Kontos freigegeben. */
  let { label, forbidden = false }: { label: string; forbidden?: boolean } = $props();
</script>

<div class="mx-auto w-full max-w-xl px-4 py-12">
  {#if forbidden}
    <Alert variant="warning">
      <Lock />
      <AlertTitle>{t('shell.moduleOff.forbidden.title', { name: label })}</AlertTitle>
      <AlertDescription>{t('shell.moduleOff.forbidden.text')}</AlertDescription>
    </Alert>
    <div class="mt-4 flex flex-wrap gap-2">
      <Button variant="outline" href="/dashboard">{t('shell.toDashboard')}</Button>
    </div>
  {:else}
    <Alert variant="warning">
      <PowerOff />
      <AlertTitle>{t('shell.moduleOff.title', { name: label })}</AlertTitle>
      <AlertDescription>
        {t('shell.moduleOff.text')}
      </AlertDescription>
    </Alert>
    <div class="mt-4 flex flex-wrap gap-2">
      <Button href="/settings?tab=module">{t('shell.moduleOff.toModules')}</Button>
      <Button variant="outline" href="/dashboard">{t('shell.toDashboard')}</Button>
    </div>
  {/if}
</div>
