<!--
  Ein Bereich der Übersicht im Portal: Überschrift, daneben was der Bereich dazu sagt (ungelesen,
  offener Betrag), rechts „Alle anzeigen →“, wenn die Übersicht nicht alles zeigt. Für das Modul und
  seine Erweiterungen (`public/`) - so sehen Anliegen, Projekte und Rechnungen gleich aus.
-->
<script lang="ts">
  import type { Snippet } from 'svelte';
  import { ArrowRight } from '@lucide/svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';

  interface Props {
    title: string;
    /** Die Seite mit allem; ohne Angabe kein Link. */
    href?: string;
    /** Neben dem Titel, klein. */
    aside?: Snippet;
    children: Snippet;
  }

  let { title, href, aside, children }: Props = $props();
</script>

<section class="space-y-3">
  <div class="flex items-center gap-2">
    <h2 class="text-lg font-semibold tracking-tight">{title}</h2>
    {@render aside?.()}
    {#if href}
      <a href={href} class="ml-auto flex shrink-0 items-center gap-1 rounded-md text-sm font-medium text-foreground underline-offset-2 hover:underline focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none">
        {t('kundenportal.portal.showAll')} <ArrowRight size={14} />
      </a>
    {/if}
  </div>
  {@render children()}
</section>
