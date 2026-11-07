<script lang="ts">
  import { onMount } from 'svelte';
  import { goto } from '$app/navigation';
  import { page } from '$app/state';

  /**
   * Die alte Adresse der Organisationsliste (`/crm/organisationen`). Seit CRM 0.7 gibt es eine
   * Liste, `/crm`; hier bleibt nur die Weiterleitung, damit Lesezeichen weiter gehen.
   */
  onMount(() => {
    goto(`/crm${page.url.search}`, { replaceState: true });
  });
</script>
