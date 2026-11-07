<script lang="ts">
  import Hint from '#core/design/Hint.svelte';
  import { t, language } from '#core/i18n/i18n.svelte.ts';
  import type { Connection } from '#core/api/connections.ts';

  /** Der Stand der letzten Prüfung als Punkt - das Wort steht im Tooltip. */
  let { connection }: { connection: Connection } = $props();

  let text = $derived(
    !connection.available
      ? t('connections.unavailable')
      : connection.last_test_ok === null
        ? t('connections.untested')
        : connection.last_test_ok
          ? `${t('connections.testOk')} ${connection.last_test_at ? new Date(connection.last_test_at).toLocaleString(language.locale) : ''}`
          : t('connections.testFailed', { detail: connection.last_test_detail })
  );
  let color = $derived(
    !connection.available || connection.last_test_ok === null
      ? 'bg-muted-foreground/40'
      : connection.last_test_ok
        ? 'bg-success'
        : 'bg-destructive'
  );
</script>

<Hint {text}>
  <span class="inline-block size-2 shrink-0 rounded-full {color}" role="img" aria-label={text}></span>
</Hint>
