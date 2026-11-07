<script lang="ts">
  import { Button } from '#core/design/ui/button/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { Textarea } from '#core/design/ui/textarea/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import Stars from './Stars.svelte';

  /** Sterne, ein Satz, senden - für das Portal und die Seite aus der Mail. */
  let { onsubmit, id = 'rating' }: { onsubmit: (score: number, comment: string) => Promise<void>; id?: string } = $props();

  let score = $state(0);
  let comment = $state('');
  let busy = $state(false);

  async function submit(event: SubmitEvent) {
    event.preventDefault();
    if (!score) return;
    busy = true;
    try {
      await onsubmit(score, comment);
    } finally {
      busy = false;
    }
  }
</script>

<form class="space-y-4" onsubmit={submit}>
  <Stars bind:value={score} />
  <div class="space-y-1.5">
    <Label for="{id}-comment">{t('tickets.zufriedenheit.comment')}</Label>
    <Textarea id="{id}-comment" rows={3} maxlength={2000} bind:value={comment} />
  </div>
  <Button type="submit" disabled={!score || busy}>{t('tickets.zufriedenheit.send')}</Button>
</form>
