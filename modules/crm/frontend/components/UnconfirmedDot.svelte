<script lang="ts">
  import Hint from '#core/design/Hint.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';

  /**
   * Die E-Mail-Adresse kam aus dem Kunden-Portal und ist nicht bestätigt (Kunden-Portal 1.0,
   * `email_unconfirmed`): sie ordnet keine Mails und Formulare zu. Ein Punkt, der Satz im Tooltip.
   */
  const text = $derived(t('crm.contact.emailUnconfirmed'));
</script>

<Hint {text}>
  <span class="inline-block size-2.5 shrink-0 rounded-full bg-warning" role="img" aria-label={text}></span>
</Hint>
