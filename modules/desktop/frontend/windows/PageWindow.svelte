<script lang="ts">
  import { appPath } from '#core/design/safeHref.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import type { WindowProps } from '#core/shell/windows.ts';

  /**
   * Eine Seite der App im Fenster - im iframe auf die eigene Route.
   *
   * Die Hülle im Rahmen merkt, dass sie eingebettet ist (`isEmbedded()`), und
   * zeichnet weder Kopfzeile noch Fenster; zu sehen ist nur der Inhalt. Die
   * Anmeldung gilt, weil das Sitzungs-Cookie dasselbe ist.
   */
  let { params }: WindowProps<{ href?: string }> = $props();
</script>

<!-- Nur ein Pfad der App - was aus gespeicherten Fenstern kommt, wird erneut geprüft. -->
<iframe src={appPath(params.href) ?? '/dashboard'} title={t('desktop.window.page')} class="block h-full w-full border-0"></iframe>
