<script lang="ts">
  import { useStore, useSvelteFlow } from '@xyflow/svelte';
  import { NODE_WIDTH } from '#modules/scripts/frontend/lib/treeLayout.ts';

  /**
   * Die Ansicht beim Öffnen: der Einstieg oben in der Mitte, in lesbarer Größe.
   *
   * Ein Gespräch mit zwanzig Schritten passt nie lesbar auf einen Schirm, und
   * „alles einpassen" machte jede Karte zur Ameise. Gelesen wird ein Skript von
   * oben, also beginnt die Ansicht dort. Das Ganze zeigt weiter der Knopf
   * „Ansicht anpassen" und die Minikarte.
   *
   * Eine eigene Komponente, weil `useSvelteFlow` nur innerhalb von `SvelteFlow`
   * funktioniert.
   */
  interface Props {
    /** Wo der Einstieg liegt (obere linke Ecke), oder null. */
    root: { x: number; y: number } | null;
  }

  let { root }: Props = $props();

  const ZOOM = 0.9;
  const TOP_GAP = 40;

  const store = useStore();
  const flow = useSvelteFlow();
  let done = false;

  $effect(() => {
    // Erst, wenn die Leinwand ihre Größe kennt - vorher rechnete die Mitte mit 0.
    if (done || !root || store.height === 0) return;
    done = true;
    void flow.setCenter(root.x + NODE_WIDTH / 2, root.y + (store.height / 2 - TOP_GAP) / ZOOM, {
      zoom: ZOOM
    });
  });
</script>
