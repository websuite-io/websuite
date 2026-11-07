<script lang="ts">
  // Eine Unterhaltung - die Seite gehört dem Modul „KI“.
  import { page } from '$app/state';
  import Page from '#modules/ki/frontend/pages/KiPage.svelte';
</script>

<Page id={page.params.id} />
