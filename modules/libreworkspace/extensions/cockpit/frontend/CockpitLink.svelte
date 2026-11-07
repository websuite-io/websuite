<script lang="ts">
  import { SquareArrowOutUpRight } from '@lucide/svelte';
  import Hint from '#core/design/Hint.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { areaUrl, cockpit, type CockpitArea } from './cockpit.svelte';

  /**
   * „In Cockpit öffnen“ an einem Abschnitt der Seite „Gesundheit“ (Platz `libreworkspace.health.cockpit`).
   * Neuer Tab, ohne Opener - Cockpit hat seine eigene Anmeldung. Ohne Adresse: nichts.
   */
  let { area = 'overview' }: { area?: CockpitArea } = $props();

  $effect(() => {
    cockpit.ensure().catch(() => {});
  });
  const href = $derived(cockpit.info ? areaUrl(cockpit.info.url, area) : undefined);
  const label = $derived(t(`libreworkspace.cockpit.open.${area}`));
</script>

{#if href}
  <Hint text={label}>
    <Button variant="ghost" size="icon" {href} target="_blank" rel="noopener noreferrer" aria-label={label}>
      <SquareArrowOutUpRight />
    </Button>
  </Hint>
{/if}
