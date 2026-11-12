<script lang="ts">
  /**
   * Die gleitende Pille hinter der gewählten Auswahl eines Umschalters - überall gleich: hell
   * hinterlegt mit feinem Rand, die übrigen Einträge sind nur grauer Text. Beim Wechsel gleitet
   * sie zur neuen Auswahl; wer Bewegung abgeschaltet hat, sieht sie sofort dort.
   *
   * Einsetzen: den Umschalter `relative` machen und die Pille als erstes Kind hineinlegen. Sie
   * sucht die Auswahl selbst - das Element mit `aria-current="page"`, `aria-pressed="true"`,
   * `aria-selected="true"`, `aria-checked="true"` oder `data-state="on"` - und folgt ihr, wenn
   * sich die Auswahl oder ihre Größe ändert. Die Einträge selbst haben keine eigene Fläche, nur
   * `relative` (damit sie über der Pille liegen) und die Schriftfarbe.
   *
   * `onImage`: dahinter liegt ein Hintergrundbild - dann Milchglas. `selector`: wenn die Auswahl
   * anders markiert ist (etwa mehrere `aria-pressed`, aber nur eines vorn).
   */
  const SELECTED =
    '[aria-current="page"],[aria-pressed="true"],[aria-selected="true"],[aria-checked="true"],[data-state="on"]';

  let {
    onImage = false,
    rounded = 'rounded-full',
    selector = SELECTED
  }: { onImage?: boolean; rounded?: string; selector?: string } = $props();

  let pille = $state<HTMLSpanElement>();
  let lage = $state<{ left: number; top: number; width: number; height: number } | null>(null);
  /** Beim ersten Zeichnen nicht gleiten - die Pille steht einfach da. */
  let bereit = $state(false);

  $effect(() => {
    const box = pille?.parentElement;
    if (!box) return;
    let ziel: HTMLElement | null = null;
    const groesse = new ResizeObserver(() => messen());

    function messen() {
      const neu = box!.querySelector<HTMLElement>(selector);
      if (neu !== ziel) {
        if (ziel) groesse.unobserve(ziel);
        ziel = neu;
        if (ziel) groesse.observe(ziel);
      }
      if (!ziel || !ziel.offsetWidth) {
        lage = null;
        return;
      }
      // offsetLeft zählt ab dem nächsten positionierten Vorfahren - bei verschachtelten
      // Einträgen (Gruppe um den Link) über die Rechtecke rechnen.
      const b = box!.getBoundingClientRect();
      const z = ziel.getBoundingClientRect();
      lage = { left: z.left - b.left + box!.scrollLeft, top: z.top - b.top + box!.scrollTop, width: z.width, height: z.height };
    }

    const wechsel = new MutationObserver(() => messen());
    wechsel.observe(box, {
      subtree: true,
      childList: true,
      attributes: true,
      attributeFilter: ['aria-current', 'aria-pressed', 'aria-selected', 'aria-checked', 'data-state', 'data-front']
    });
    groesse.observe(box);
    messen();
    const frame = requestAnimationFrame(() => (bereit = true));
    return () => {
      cancelAnimationFrame(frame);
      wechsel.disconnect();
      groesse.disconnect();
    };
  });
</script>

<span
  bind:this={pille}
  aria-hidden="true"
  class="pointer-events-none absolute border {rounded} {onImage
    ? 'border-foreground/15 bg-background/80 backdrop-blur-sm'
    : 'border-foreground/15 bg-foreground/[0.06]'} {bereit
    ? 'transition-[left,top,width,height,opacity] duration-300 ease-[cubic-bezier(0.22,1,0.36,1)] motion-reduce:transition-none'
    : ''} {lage ? 'opacity-100' : 'opacity-0'}"
  style:left="{lage?.left ?? 0}px"
  style:top="{lage?.top ?? 0}px"
  style:width="{lage?.width ?? 0}px"
  style:height="{lage?.height ?? 0}px"
></span>
