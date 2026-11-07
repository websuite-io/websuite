<script lang="ts">
  import { onMount } from 'svelte';
  import { page } from '$app/state';
  import { goto } from '$app/navigation';

  /**
   * Die alte Adresse der Anrufansicht (`/crm/lead/<id>/anruf`). Seit CRM 0.9 gibt es keine Leads mehr:
   * sie führt über `/crm/lead/<id>` zur Organisation, in der der Lead aufging - dort steht „Mit Skript
   * anrufen“. Bleibt, damit Lesezeichen und alte Links weiter gehen.
   */
  onMount(() => {
    goto(`/crm/lead/${encodeURIComponent(page.params.id ?? '')}`, { replace: true });
  });
</script>
