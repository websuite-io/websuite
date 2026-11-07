<script lang="ts">
  import type { Snippet } from 'svelte';
  import { modules } from '#core/shell/registry.svelte.ts';
  import type { SlotName } from '#core/shell/registry.ts';

  /**
   * Ein Steckplatz der Hülle: zeichnet, was ein Modul dafür angemeldet hat.
   *
   * Solange die Komponente lädt, steht nichts da; scheitert sie, auch nicht -
   * der Fehler geht in die Konsole. Ein Steckplatz in der Kopfzeile darf die
   * Kopfzeile nie mitreissen, sonst käme man aus keiner App mehr heraus.
   * Ist er frei, zeichnet die Hülle `fallback`, wenn sie einen hat.
   *
   * `header-start`, `header-end` und `floating` nehmen alle Module, die sie stellen,
   * nebeneinander (nach `order`), jedes mit eigener Fehlergrenze. `home` und
   * `overlay` gehören einem.
   */
  let { name, fallback }: { name: SlotName; fallback?: Snippet } = $props();

  const MULTI: SlotName[] = ['header-start', 'header-end', 'floating', 'login'];

  function failed(error: unknown) {
    console.error(`[Steckplatz ${name}]`, error);
  }

  const loaders = $derived(
    MULTI.includes(name) ? modules.slots(name) : (() => {
      const one = modules.slot(name);
      return one ? [{ id: name, load: one }] : [];
    })()
  );
  const components = $derived(
    loaders.map((l) => ({
      id: l.id,
      promise: l.load().catch((error: unknown) => {
        failed(error);
        return null;
      })
    }))
  );
</script>

{#if components.length}
  {#each components as teil (teil.id)}
    {#await teil.promise then geladen}
      {#if geladen}
        {@const Teil = geladen.default}
        <svelte:boundary onerror={failed}>
          <Teil />
        </svelte:boundary>
      {/if}
    {/await}
  {/each}
{:else}
  {@render fallback?.()}
{/if}
