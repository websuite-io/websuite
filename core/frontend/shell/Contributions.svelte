<script lang="ts">
  import { modules } from './registry.svelte';

  /**
   * Die Beiträge anderer Module zu einem Platz auf dieser Seite (`contributions` im
   * Registry-Eintrag). Die Seite nennt den Platz und reicht die Props durch; welche
   * Module etwas beitragen, weiss sie nicht - so bleibt das anbietende Modul ohne
   * Abhängigkeit zu den beitragenden.
   *
   * Jeder Beitrag hat eine eigene Fehlergrenze wie die Steckplätze (`SlotOutlet.svelte`):
   * scheitert er, bleibt nur sein Platz leer, der Fehler geht in die Konsole.
   */
  /** `only`: nur der Beitrag dieses Eintrags - etwa ein Bereich der Einstellungen je Erweiterung. */
  let { name, props = {}, only }: { name: string; props?: Record<string, unknown>; only?: string } = $props();

  function failed(error: unknown) {
    console.error(`[Beitrag ${name}]`, error);
  }

  const components = $derived(
    modules.contributions(name).filter((entry) => !only || entry.id === only).map((entry) => ({
      id: entry.id,
      promise: entry.load().catch((error: unknown) => {
        failed(error);
        return null;
      })
    }))
  );
</script>

{#each components as teil (teil.id)}
  {#await teil.promise then geladen}
    {#if geladen}
      {@const Teil = geladen.default}
      <svelte:boundary onerror={failed}>
        <Teil {...props} />
      </svelte:boundary>
    {/if}
  {/await}
{/each}
