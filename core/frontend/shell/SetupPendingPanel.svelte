<!--
  Statt jeder Seite, solange ein Administrator die Einrichtung nicht
  abgeschlossen hat (Lizenz bestätigen). Abmelden geht über das Kontomenü.
  Geschützt: kein Baustein aus `#design/…` (`platform/license/protected.ts`).
-->
<script lang="ts">
  import { NOTICE, NOTICE_TEXT, NOTICE_TITLE } from '#core/platform/license/protected.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { Hourglass } from '@lucide/svelte';
</script>

<div class="mx-auto w-full max-w-xl px-4 py-12">
  <div role="alert" data-slot="setup-pending" class={NOTICE}>
    <Hourglass />
    <div class={NOTICE_TITLE}>{t('setup.pending.title')}</div>
    <div class={NOTICE_TEXT}>{t('setup.pending.text')}</div>
  </div>
</div>
