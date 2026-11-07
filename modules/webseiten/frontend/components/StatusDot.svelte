<script lang="ts">
  import Hint from '#core/design/Hint.svelte';
  import { t, language } from '#core/i18n/i18n.svelte.ts';
  import { statusColor, statusLabelKey } from '../lib/status';
  import type { Site } from '../types';

  /** Der Stand der letzten Prüfung als Punkt - Wort, Grund und Zeit stehen im Tooltip. */
  let { site }: { site: Pick<Site, 'status' | 'status_detail' | 'checked_at' | 'problem_since'> } = $props();

  let text = $derived(
    [
      t(statusLabelKey(site.status)),
      site.status_detail,
      site.problem_since ? t('webseiten.problemSince', { time: new Date(site.problem_since).toLocaleString(language.locale) }) : '',
      site.checked_at ? t('webseiten.checkedAt', { time: new Date(site.checked_at).toLocaleString(language.locale) }) : ''
    ]
      .filter(Boolean)
      .join(' · ')
  );
</script>

<Hint {text}>
  <span class="inline-block size-2.5 shrink-0 rounded-full {statusColor(site.status)}" role="img" aria-label={text}></span>
</Hint>
