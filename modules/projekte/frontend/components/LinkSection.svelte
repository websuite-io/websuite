<!--
  Ein Abschnitt unter „Verbindungen“ in der Seitenleiste eines Projekts (Platz `projekte.project.links`):
  kleine Überschrift mit Symbol, rechts wahlweise Knöpfe (`action`), darunter der Inhalt - meist eine Liste
  von Links. Das Modul nutzt ihn selbst (Organisation, Ordner), die Erweiterungen über `public/index.ts`.
  `data-link` sagt der Karte, dass es etwas zu zeigen gibt - ohne einen Abschnitt bleibt sie weg.
-->
<script lang="ts">
  import type { Snippet } from 'svelte';
  import type { LucideIcon } from '@lucide/svelte';

  let { title, icon: Icon, action, children }: { title: string; icon?: LucideIcon; action?: Snippet; children: Snippet } = $props();
</script>

<section data-link class="space-y-1.5">
  <div class="flex min-h-7 items-center justify-between gap-2">
    <h3 class="flex min-w-0 items-center gap-1.5 text-xs text-muted-foreground">
      {#if Icon}<Icon size={14} class="shrink-0" />{/if}<span class="truncate">{title}</span>
    </h3>
    {#if action}<div class="flex shrink-0 items-center gap-1">{@render action()}</div>{/if}
  </div>
  {@render children()}
</section>
