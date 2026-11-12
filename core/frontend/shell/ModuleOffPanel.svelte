<!--
  Statt der Seite eines abgeschalteten Moduls. Die Daten sind nicht weg - das
  sagt dieser Hinweis ausdrücklich, weil „Modul aus“ sonst wie „gelöscht“ wirkt.
  Geschützt: kein Baustein aus `#design/…` (`platform/license/protected.ts`).
-->
<script lang="ts">
  import { action, NOTICE, NOTICE_TEXT, NOTICE_TITLE } from '#core/platform/license/protected.ts';
  import { Lock, PowerOff } from '@lucide/svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';

  /** `forbidden`: eingeschaltet, aber nicht für die Gruppen dieses Kontos freigegeben. */
  let { label, forbidden = false }: { label: string; forbidden?: boolean } = $props();
</script>

<div class="mx-auto w-full max-w-xl px-4 py-12">
  {#if forbidden}
    <div role="alert" data-slot="module-off" class={NOTICE}>
      <Lock />
      <div class={NOTICE_TITLE}>{t('shell.moduleOff.forbidden.title', { name: label })}</div>
      <div class={NOTICE_TEXT}>{t('shell.moduleOff.forbidden.text')}</div>
    </div>
    <div class="mt-4 flex flex-wrap gap-2">
      <a class={action('outline')} href="/dashboard">{t('shell.toDashboard')}</a>
    </div>
  {:else}
    <div role="alert" data-slot="module-off" class={NOTICE}>
      <PowerOff />
      <div class={NOTICE_TITLE}>{t('shell.moduleOff.title', { name: label })}</div>
      <div class={NOTICE_TEXT}>{t('shell.moduleOff.text')}</div>
    </div>
    <div class="mt-4 flex flex-wrap gap-2">
      <a class={action()} href="/settings?tab=module">{t('shell.moduleOff.toModules')}</a>
      <a class={action('outline')} href="/dashboard">{t('shell.toDashboard')}</a>
    </div>
  {/if}
</div>
