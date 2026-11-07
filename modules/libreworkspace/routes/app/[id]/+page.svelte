<script lang="ts">
  // Ohne Desktop öffnet eine App als Seite statt als Fenster.
  import { page } from '$app/state';
  import PageShell from '#core/shell/PageShell.svelte';
  import AppWindow from '#modules/libreworkspace/frontend/windows/AppWindow.svelte';
</script>

<PageShell padded={false}>
  {#key page.params.id}
    <AppWindow params={{ appId: page.params.id }} />
  {/key}
</PageShell>
