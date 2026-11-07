<!--
  „Neue Fassung – neu laden“ - als Meldung in der Liste unten rechts.

  SvelteKit fragt jede Minute `_app/version.json` (`version` am Plugin
  `sveltekit()` in `vite.config.ts`) und setzt `updated.current`, wenn dort eine andere
  Fassung steht - nach einem Neubau, etwa weil ein Modul installiert wurde.
  Danach ist der nächste Seitenwechsel ohnehin ein volles Laden; dieser Hinweis
  sagt nur, warum, und bietet es gleich an. Wie jede Meldung geht er nach einigen Sekunden von
  selbst; ohne „Später“ - wer nicht lädt, bekommt die neue Fassung beim nächsten Seitenwechsel.
-->
<script lang="ts">
  import { updated } from '$app/state';
  import { toast } from 'svelte-sonner';
  import { t } from '#core/i18n/i18n.svelte.ts';

  let shown = false;

  $effect(() => {
    if (!updated.current || shown) return;
    shown = true;
    toast.info(t('shell.update.title'), {
      id: 'update',
      description: t('shell.update.text'),
      duration: 8000,
      action: { label: t('shell.reload'), onClick: () => location.reload() }
    });
  });
</script>
