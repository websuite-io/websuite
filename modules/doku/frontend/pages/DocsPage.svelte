<script lang="ts">
  import { page } from '$app/state';
  import { BRAND } from '#core/design/brand/brand.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { ExternalLink, House } from '@lucide/svelte';
  import { DOCS_ROOT, docsStart, tabHref } from '../lib/docsUrl.ts';

  /**
   * Die Doku im iFrame - genau die Website, die `mkdocs build` baut, ohne eigene
   * Navigation in Svelte. `?seite=module/crm/` öffnet eine bestimmte Seite (für
   * Verweise aus den Apps), nie eine Seite ausserhalb der Doku (`docsStart`). Die Leiste
   * oben bleibt schmal: Startseite, neuer Tab.
   */
  let start = $derived(docsStart(page.url.searchParams.get('seite')));
  let frame = $state<HTMLIFrameElement | null>(null);
  /** Wo man im iFrame gerade ist - für „In neuem Tab öffnen“. */
  let current = $state('');

  function track() {
    try {
      current = frame?.contentWindow?.location.pathname ?? '';
    } catch {
      current = '';
    }
  }

  function home() {
    if (frame) frame.src = DOCS_ROOT;
  }
</script>

<svelte:head>
  <title>{t('doku.title')} - {BRAND.name}</title>
</svelte:head>

<!-- Die ganze Fläche unter der Kopfzeile; die Leiste schwebt oben rechts über der Doku. -->
<div class="relative h-[calc(100dvh-3rem)] w-full">
  <iframe bind:this={frame} src={start} title={t('doku.title')} class="h-full w-full border-0 bg-background" onload={track}></iframe>
  <div class="absolute top-2 right-4 flex gap-1 rounded-lg border bg-background/80 p-1 backdrop-blur">
    <Hint text={t('doku.home')}>
      <Button variant="ghost" size="icon" class="size-8" onclick={home} aria-label={t('doku.home')}><House size={16} /></Button>
    </Hint>
    <Hint text={t('doku.openTab')}>
      <Button variant="ghost" size="icon" class="size-8" href={tabHref(current, start)} target="_blank" rel="noopener" aria-label={t('doku.openTab')}>
        <ExternalLink size={16} />
      </Button>
    </Hint>
  </div>
</div>
