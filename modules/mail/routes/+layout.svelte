<script lang="ts">
  // Das Layout gehört dem Modul „Mail“; hier steht nur, unter welcher Adresse es erscheint.
  import Layout from '#modules/mail/frontend/components/MailLayout.svelte';

  let { children } = $props();
</script>

<Layout {children} />
