<script lang="ts">
  import { onMount } from 'svelte';
  import { Maximize, Minimize } from '@lucide/svelte';
  import * as DropdownMenu from '#core/design/ui/dropdown-menu/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { fullscreen } from '#core/shell/fullscreen.svelte.ts';

  /**
   * Vollbild wie F11 als Eintrag im Konto-Menü (vorher ein Symbol in der Kopfzeile): die WebSuite deckt
   * den ganzen Bildschirm, Esc oder der Eintrag beendet es. Wo der Browser kein Vollbild kann (iPhone),
   * fehlt der Eintrag.
   */
  let moeglich = $state(false);
  onMount(() => (moeglich = fullscreen.possible));

  const text = $derived(fullscreen.on ? t('shell.fullscreen.off') : t('shell.fullscreen.on'));
</script>

{#if moeglich}
  <DropdownMenu.Item onclick={() => fullscreen.toggle()}>
    {#snippet children()}
      {#if fullscreen.on}<Minimize class="mr-2 h-4 w-4" />{:else}<Maximize class="mr-2 h-4 w-4" />{/if}
      {text}
    {/snippet}
  </DropdownMenu.Item>
{/if}
