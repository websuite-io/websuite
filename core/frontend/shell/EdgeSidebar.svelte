<script lang="ts">
  import type { Snippet } from 'svelte';
  import { sidebar } from './sidebarState.svelte';
  import { isEmbedded } from '#core/shell/windowManager.svelte.ts';

  /**
   * Die Seitenleiste am Rand des Bildschirms - für `AppSidebarLayout` und die Einstellungen.
   *
   * Ab `breakpoint` steht sie fest links an der Kante, von der Kopfzeile (`h-12`) bis ganz unten,
   * und hat rechts einen Rand. Der Inhalt rückt um ihre Breite nach rechts und steht in
   * `page-shell`, wie jede Seite; den Lizenzhinweis der Hülle rückt `sidebar.edge` mit.
   * Eingeklappt wird nur die Leiste schmaler (animiert); ihr Inhalt behält seine Breite und wird
   * abgeschnitten - so bleiben die Symbole, wo sie sind.
   *
   * Im Fenster (iframe) gibt es keine Kopfzeile - dort beginnt die Leiste ganz oben.
   *
   * Darunter (Handy) gibt es keine Leiste: dort steht `mobile` über dem Inhalt, etwa die Seiten
   * als Reihe zum Wischen.
   *
   * Die Leiste ist eine Fläche wie die Tabellen (`md:bg-card` bzw. `lg:bg-card`, folgt
   * „durchsichtig“). Tailwind braucht die Klassen ausgeschrieben, nicht zusammengesetzt.
   */
  interface Props {
    breakpoint?: 'md' | 'lg';
    aside: Snippet;
    mobile?: Snippet;
    children: Snippet;
  }

  let { breakpoint = 'md', aside, mobile, children }: Props = $props();

  let embedded = $state(false);

  $effect(() => {
    embedded = isEmbedded();
  });

  $effect(() => {
    sidebar.edge = breakpoint;
    return () => {
      sidebar.edge = null;
    };
  });

  const C = {
    md: {
      aside:
        'max-md:hidden md:fixed md:bottom-0 md:left-0 md:z-30 md:overflow-x-hidden md:overflow-y-auto md:border-r md:bg-card md:transition-[width] md:duration-200 md:ease-out motion-reduce:transition-none',
      top: 'md:top-12',
      topEmbedded: 'md:top-0',
      open: 'md:w-64',
      closed: 'md:w-16',
      content: 'md:transition-[padding] md:duration-200 md:ease-out motion-reduce:transition-none',
      pad: 'md:pl-64',
      padClosed: 'md:pl-16',
      mobile: 'md:hidden'
    },
    lg: {
      aside:
        'max-lg:hidden lg:fixed lg:bottom-0 lg:left-0 lg:z-30 lg:overflow-x-hidden lg:overflow-y-auto lg:border-r lg:bg-card lg:transition-[width] lg:duration-200 lg:ease-out motion-reduce:transition-none',
      top: 'lg:top-12',
      topEmbedded: 'lg:top-0',
      open: 'lg:w-64',
      closed: 'lg:w-16',
      content: 'lg:transition-[padding] lg:duration-200 lg:ease-out motion-reduce:transition-none',
      pad: 'lg:pl-64',
      padClosed: 'lg:pl-16',
      mobile: 'lg:hidden'
    }
  } as const;
  const c = $derived(C[breakpoint]);
</script>

<aside class="{c.aside} {embedded ? c.topEmbedded : c.top} {sidebar.collapsed ? c.closed : c.open}">
  <!-- Volle Höhe als Spalte: was `mt-auto` trägt, steht unten (`AppSidebarLayout`, `footer`). -->
  <div class="flex min-h-full w-64 flex-col px-3 py-5">
    {@render aside()}
  </div>
</aside>

<div class="min-w-0 {c.content} {sidebar.collapsed ? c.padClosed : c.pad}">
  <div class="page-shell">
    {#if mobile}<div class={c.mobile}>{@render mobile()}</div>{/if}
    {@render children()}
  </div>
</div>
