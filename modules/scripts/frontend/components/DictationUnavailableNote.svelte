<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { CircleAlert } from '@lucide/svelte';

  let { scriptId }: { scriptId?: string } = $props();
</script>

<div class="flex items-start gap-2 text-destructive-subtle-foreground text-xs">
  <CircleAlert class="w-3.5 h-3.5 mt-0.5 shrink-0" />
  <span class="font-medium">
    {t('scripts.c.dictation.unavailable')}{#if scriptId}{t('scripts.c.dictation.unavailableOrSwitch')}
    <a class="underline" href={`/scripts/${scriptId}/audio-practice`}>{t('scripts.c.audioPractice')}</a>{t('scripts.c.dictation.unavailableAudioHint')}{/if}.
  </span>
</div>
