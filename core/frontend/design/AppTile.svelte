<!--
  Eine Kachel zum Öffnen einer App - für Module, Links und die Apps von Libre
  Workspace dieselbe. Gestaltet wie eine Kurskarte: oben eine grosse Bildfläche
  mit etwas Rand in der Karte, darunter zentriert und gross der Name.

  - **flach** (eine Zeile hoch): Logo und Name in einer Leiste
  - **sonst**: Bildfläche und Text

  Die Bildfläche zeigt ein Logo (`image`, etwa das einer Server-App) gross auf
  heller Fläche - oder, ohne Logo, das Symbol (`icon`) weiss auf einem ruhigen
  Verlauf in einer der Diagrammfarben (`tone`). So bleibt es bei jedem Design
  und in Hell und Dunkel stimmig.

  Die ganze Kachel ist der Link (ein Überzug), „Im Fenster öffnen“ ein eigener
  Knopf darüber. Alles Sichtbare liegt über dem Überzug und lässt Klicks deshalb
  durch (`pointer-events-none`) - sonst führte nur der Rand der Kachel in die App.
-->
<script lang="ts">
  import type { Component } from 'svelte';
  import { AppWindow } from '@lucide/svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';

  interface Props {
    href: string;
    title: string;
    subtitle?: string;
    /** Ein Symbol (Komponente aus `icon()` im Core) - Ersatz, wenn `image` fehlt. */
    icon: Component<{ class?: string; strokeWidth?: number }> | (new (...args: never[]) => unknown);
    /** Ein Logo als Bild - geht vor `icon`. */
    image?: string;
    /** 1 bis 5 - welche Diagrammfarbe das Symbol trägt. */
    tone?: number;
    size: { w: number; h: number };
    external?: boolean;
    /** Im Bearbeitungsmodus führt die Kachel nirgends hin. */
    editing?: boolean;
    /** Statt dem Link zu folgen (etwa: im Fenster öffnen). `preventDefault` liegt beim Aufrufer. */
    onopen?: (event: MouseEvent) => void;
    /** Im Fenster öffnen - nur, wenn ein Modul Fenster zeichnet. */
    onwindow?: () => void;
  }

  let {
    href,
    title,
    subtitle = '',
    icon,
    image,
    tone = 1,
    size,
    external = false,
    editing = false,
    onopen,
    onwindow
  }: Props = $props();

  const Icon = $derived(icon as Component<{ class?: string; strokeWidth?: number }>);
  const color = $derived(`var(--chart-${((tone - 1) % 5) + 1})`);
  const flat = $derived(size.h <= 1);
  const big = $derived(size.h >= 3 && size.w >= 4);
  // Wie ein Titelbild: dunkel, nur leicht in der App-Farbe getönt, mit einem
  // weichen Lichtschein von oben links - ruhig in Hell und Dunkel.
  const fill = $derived(
    `radial-gradient(120% 90% at 20% 0%, color-mix(in oklch, ${color} 38%, transparent) 0%, transparent 60%), ` +
      `linear-gradient(160deg, color-mix(in oklch, ${color} 22%, #14161c) 0%, #0f1115 100%)`
  );
  let broken = $state(false);
  const showImage = $derived(Boolean(image) && !broken);
</script>

{#snippet logo(cls: string)}
  {#if showImage}
    <img src={image} alt="" class="shrink-0 object-contain {cls}" loading="lazy" onerror={() => (broken = true)} />
  {:else}
    <!-- App-Symbol: abgerundetes Quadrat im Verlauf der App-Farbe, das Symbol weiss
         und kräftig, oben ein leichter Glanz - wie ein App-Icon, damit es neben
         den Logos der Server-Apps bestehen kann. -->
    <span
      class="relative flex shrink-0 items-center justify-center overflow-hidden text-white shadow-md {cls}"
      style="background: linear-gradient(145deg, color-mix(in oklch, {color} 90%, black) 0%, color-mix(in oklch, {color} 72%, black) 100%); box-shadow: 0 4px 12px -6px color-mix(in oklch, {color} 50%, transparent), inset 0 1px 0 rgb(255 255 255 / 0.1)"
      aria-hidden="true"
    >
      <span class="pointer-events-none absolute inset-x-0 top-0 h-1/2 bg-gradient-to-b from-white/5 to-transparent"></span>
      <Icon class="relative size-[52%] drop-shadow-sm" strokeWidth={2.1} />
    </span>
  {/if}
{/snippet}

{#snippet chip(cls: string)}
  <!-- Im Fenster öffnen: nur das Symbol, ohne Fläche - erst beim Überfahren sichtbar (am Finger
       immer, denn dort gibt es kein Überfahren). -->
  {#if onwindow && !editing}
    <div class="pointer-events-none z-10 flex items-center {cls}">
      <button
        type="button"
        onclick={onwindow}
        class="pointer-events-auto flex size-7 items-center justify-center rounded-md opacity-0 transition-[opacity,transform] group-hover/tile:opacity-100 hover:scale-110 focus-visible:opacity-100 focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none pointer-coarse:opacity-100"
        aria-label={t('ui.openInWindowNamed', { name: title })}
        title={t('ui.openInWindow')}
      >
        <AppWindow class="size-4" />
      </button>
    </div>
  {/if}
{/snippet}

<div class="group/tile relative flex h-full overflow-hidden {flat ? 'items-center gap-3 px-3.5' : 'flex-col gap-2 p-2.5'}">
  <a
    {href}
    target={external ? '_blank' : undefined}
    rel={external ? 'noopener noreferrer' : undefined}
    onclick={(event) => (editing ? event.preventDefault() : onopen?.(event))}
    class="absolute inset-0 z-0 rounded-[inherit] focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none focus-visible:ring-inset"
    aria-label={t(external ? 'ui.openNamedExternal' : 'ui.openNamed', { name: title })}
    tabindex={editing ? -1 : undefined}
  ></a>

  {#if flat}
    {@render logo('pointer-events-none size-8 rounded-[28%]')}
    <span class="pointer-events-none relative min-w-0 flex-1 truncate text-base font-semibold">{title}</span>
    {@render chip('relative text-muted-foreground')}
  {:else}
    <!-- Die Bildfläche: Logo auf heller Fläche oder Symbol auf dem Verlauf. -->
    <div
      class="pointer-events-none relative flex min-h-0 flex-1 items-center justify-center overflow-hidden rounded-lg border {showImage ? 'bg-muted/60' : ''}"
      style={showImage ? '' : `background: ${fill}`}
    >
      {#if showImage}
        <img
          src={image}
          alt=""
          class="max-h-[62%] max-w-[55%] object-contain transition-transform duration-300 group-hover/tile:scale-[1.05]"
          loading="lazy"
          onerror={() => (broken = true)}
        />
      {:else}
        <!-- Das Symbol gross und blass angeschnitten - wie ein Motiv im Titelbild. -->
        <span class="pointer-events-none absolute -right-6 -bottom-8 size-40 opacity-[0.10]" style="color: {color}">
          <Icon class="size-full" strokeWidth={1.25} />
        </span>
        <span
          class="relative flex items-center justify-center rounded-2xl ring-1 transition-transform duration-300 group-hover/tile:scale-[1.06] {big ? 'size-24' : 'size-16'}"
          style="background: color-mix(in oklch, {color} 16%, transparent); --tw-ring-color: color-mix(in oklch, {color} 35%, transparent); color: {color}"
        >
          <Icon class={big ? 'size-12' : 'size-8'} strokeWidth={1.75} />
        </span>
      {/if}
      {@render chip(`absolute top-2 right-2 ${showImage ? 'text-muted-foreground' : 'text-white/90 drop-shadow-sm'}`)}
    </div>

    <div class="pointer-events-none relative min-w-0 px-1 pb-1 text-center">
      <p class="truncate font-semibold tracking-tight {big ? 'text-2xl' : 'text-xl'}">{title}</p>
    </div>
  {/if}
</div>
