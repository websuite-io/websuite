<script lang="ts">
  import { SuggestButton, type AssistProps } from '#modules/ki/public/index.ts';

  /** Beitrag zum Platz `crm.email.assist`: der Knopf der KI für den Text einer E-Mail (Feld `email`). */
  let { value, setValue, context }: AssistProps = $props();
</script>

<SuggestButton kind={context.kind} id={context.id} field="email" {value} {setValue} />
