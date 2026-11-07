<script lang="ts">
  import { toast } from 'svelte-sonner';
  import { ImageOff } from '@lucide/svelte';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { loadHtml, loadHtmlImages, type HtmlView } from '../api';

  /**
   * Die HTML-Ansicht einer Mail - nie als Teil der Seite: das Dokument (am Server bereinigt, mit eigener CSP) steht im
   * `iframe` mit `srcdoc` und `sandbox` ohne Skripte und ohne eigenen Ursprung. Nur Links dürfen einen neuen
   * Tab öffnen (`allow-popups`, der Tab läuft dann ohne Sandbox). Bilder von außen erst auf „Bilder laden“ -
   * der Server holt sie und bettet sie ein.
   */
  let { messageId, textLength = 0 }: { messageId: string; textLength?: number } = $props();
  let view = $state<HtmlView | null>(null);
  let failed = $state('');
  let loading = $state(false);

  $effect(() => {
    void load(messageId);
  });

  async function load(id: string) {
    view = null;
    try {
      view = await loadHtml(id);
      failed = '';
    } catch (e) {
      failed = (e as Error).message;
    }
  }

  async function images() {
    loading = true;
    try {
      view = await loadHtmlImages(messageId);
      if (view.blocked) toast.error(t('mail.html.imagesFailed'));
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      loading = false;
    }
  }

  /**
   * Ohne Skript kennt die Seite die Höhe des Inhalts nicht - geschätzt an Text und Blöcken (Absätze, Zeilen,
   * Bilder), ziehbar am Rand.
   */
  let height = $derived.by(() => {
    const blocks = view?.document.match(/<(p|div|tr|li|h[1-6]|br|hr|img|blockquote|pre)\b/g)?.length ?? 0;
    return Math.max(256, Math.min(1400, Math.ceil(textLength / 80) * 22 + blocks * 30 + 96));
  });
</script>

{#if failed}
  <p class="text-sm text-destructive">{failed}</p>
{:else if !view}
  <Skeleton class="h-64 w-full" />
{:else}
  <div class="space-y-2">
    {#if view.blocked > 0}
      <div class="flex flex-wrap items-center justify-between gap-2 rounded-md border bg-muted/40 p-3">
        <span class="inline-flex items-center gap-1.5 text-sm text-muted-foreground">
          <ImageOff size={14} class="shrink-0" />
          {view.blocked === 1 ? t('mail.html.blocked.one') : t('mail.html.blocked', { count: view.blocked })}
          <InfoHint text={t('mail.html.blocked.hint')} />
        </span>
        <Button size="sm" variant="outline" onclick={images} disabled={loading}>{t('mail.html.loadImages')}</Button>
      </div>
    {/if}
    <div class="resize-y overflow-hidden rounded-md border" style="height: min(70vh, {height}px)">
      <iframe
        title={t('mail.html.frame')}
        srcdoc={view.document}
        sandbox="allow-popups allow-popups-to-escape-sandbox"
        referrerpolicy="no-referrer"
        class="block h-full w-full"
      ></iframe>
    </div>
  </div>
{/if}
