<script lang="ts">
  import { SuggestButton, type AssistProps } from '#modules/ki/public/index.ts';

  /** Beitrag zum Platz `tickets.reply.assist`: der Knopf der KI für das Antwortfeld (Feld `reply`). */
  let { value, setValue, context }: AssistProps = $props();
</script>

<SuggestButton kind={context.kind} id={context.id} field="reply" {value} {setValue} />
