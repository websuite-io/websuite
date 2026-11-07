<script lang="ts">
  import { Lock } from '@lucide/svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';

  /** Statt der Auswertung, wenn das Recht fehlt - ein Satz, wer es vergibt. */
</script>

<div class="flex items-center gap-2 rounded-lg border border-dashed bg-card p-4 text-sm text-muted-foreground sm:p-5">
  <Lock class="size-4 shrink-0" />
  {t('kampagnen.noRight')}
</div>
