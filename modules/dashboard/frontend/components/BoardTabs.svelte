<script lang="ts">
  import SelectionPill from '#core/design/SelectionPill.svelte';

  /**
   * Die Seiten des Dashboards als Umschalter: die gewählte hell hinterlegt in einer Pille mit
   * Rand (`SelectionPill`, gleitet beim Wechsel), die übrigen nur grauer Text.
   *
   * `onImage`: dahinter liegt ein Hintergrundbild - dann ist die Pille Milchglas; die übrigen
   * bleiben ohne Fläche, ihre Schrift hat einen Schein in der Hintergrundfarbe - lesbar auf
   * hellen wie dunklen Bildern.
   */
  let {
    boards,
    active,
    onselect,
    onImage = false
  }: { boards: { id: string; name: string }[]; active: string; onselect: (id: string) => void; onImage?: boolean } = $props();
</script>

<nav class="relative flex max-w-full items-center gap-0.5 overflow-x-auto [scrollbar-width:none]">
  <SelectionPill {onImage} />
  {#each boards as b (b.id)}
    <button
      type="button"
      onclick={() => onselect(b.id)}
      aria-current={b.id === active ? 'page' : undefined}
      class="relative h-8 rounded-full px-3 text-sm font-medium whitespace-nowrap transition-colors duration-200 {b.id === active
        ? 'text-foreground'
        : onImage
          ? 'text-foreground/80 [text-shadow:0_0_6px_var(--background),0_0_2px_var(--background)] hover:text-foreground'
          : 'text-muted-foreground hover:text-foreground'}"
    >
      {b.name}
    </button>
  {/each}
</nav>
