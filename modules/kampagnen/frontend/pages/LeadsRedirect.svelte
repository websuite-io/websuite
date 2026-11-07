<script lang="ts">
  import { onMount } from 'svelte';
  import { goto } from '$app/navigation';
  import { page } from '$app/state';

  /**
   * Die alte Adresse `/kampagnen/leads` („Leads je Kampagne“). Seit CRM 0.7 hängt die Herkunft an der
   * Organisation, die Seite heißt „Einsendungen“; hier bleibt die Weiterleitung samt Filtern, damit
   * Lesezeichen weiter gehen.
   */
  onMount(() => {
    goto(`/kampagnen/einsendungen${page.url.search}`, { replaceState: true });
  });
</script>
