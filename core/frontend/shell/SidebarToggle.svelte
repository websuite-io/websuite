<script lang="ts">
  import { PanelLeftClose, PanelLeftOpen } from '@lucide/svelte';
  import Hint from '#core/design/Hint.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { sidebar, toggleSidebar } from './sidebarState.svelte';

  /**
   * Der kleine Knopf, der die Seitenleiste auf ihre Symbole einklappt - und wieder auf.
   * Steht links vor dem Titel, über den Symbolen: so bleibt er beim Einklappen, wo er ist.
   *
   * Ohne `aria-expanded`: der Knopf `ghost` färbt sich damit grau ein, und offen sah er
   * dann anders aus als zu. Den Zustand sagt die Beschriftung („einklappen“/„ausklappen“).
   */
  let label = $derived(sidebar.collapsed ? t('shell.sidebar.expand') : t('shell.sidebar.collapse'));
</script>

<Hint text={label} side="right">
  <Button variant="ghost" size="icon" class="ml-0.5 size-8 shrink-0 text-muted-foreground" onclick={toggleSidebar} aria-label={label}>
    {#if sidebar.collapsed}<PanelLeftOpen size={16} />{:else}<PanelLeftClose size={16} />{/if}
  </Button>
</Hint>
