<script lang="ts">
  import ReauthDialog from './ReauthDialog.svelte';
  import { reauthPrompt } from './reauthPrompt.svelte';

  /** Der Dialog „Noch einmal anmelden“ für jede Seite - ausgelöst von `apiFetch` (`reauthPrompt`). */
</script>

{#if reauthPrompt.open}
  <ReauthDialog onDone={() => reauthPrompt.finish(true)} onCancel={() => reauthPrompt.finish(false)} />
{/if}
