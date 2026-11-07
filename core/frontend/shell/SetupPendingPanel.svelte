<!--
  Statt jeder Seite, solange ein Administrator die Einrichtung nicht
  abgeschlossen hat (Lizenz bestätigen). Abmelden geht über das Kontomenü.
-->
<script lang="ts">
  import { Alert, AlertDescription, AlertTitle } from '#core/design/ui/alert/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { Hourglass } from '@lucide/svelte';
</script>

<div class="mx-auto w-full max-w-xl px-4 py-12">
  <Alert variant="warning">
    <Hourglass />
    <AlertTitle>{t('setup.pending.title')}</AlertTitle>
    <AlertDescription>{t('setup.pending.text')}</AlertDescription>
  </Alert>
</div>
