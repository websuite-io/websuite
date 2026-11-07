<script lang="ts">
  import Contributions from '#core/shell/Contributions.svelte';

  /**
   * Rechts in der Kopfzeile (Steckplatz `header-end`): was Erweiterungen beitragen (Platz
   * `desktop.header-end`) - etwa „Support“ (`desktop.support`) - vor Helligkeit und Konto. Die
   * Fenster stehen links neben dem Reiter der App (`Taskbar.svelte`, Steckplatz `header-start`).
   */
</script>

<div class="flex min-w-0 items-center gap-1">
  <Contributions name="desktop.header-end" />
</div>
