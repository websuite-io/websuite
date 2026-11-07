<script lang="ts">
  import { Button } from '#core/design/ui/button/index.ts';
  import { Collapsible, CollapsibleContent, CollapsibleTrigger } from '#core/design/ui/collapsible/index.ts';
  import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from '#core/design/ui/dialog/index.ts';
  import { BRAND } from '#core/design/brand/brand.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { modules } from '#core/shell/registry.svelte.ts';
  import { ChevronDown } from '@lucide/svelte';
  import { toast } from 'svelte-sonner';
  import ChangeList from './ChangeList.svelte';
  import { splitArea, splitTitle, type ChangeItem } from './whatsNew.ts';
  import { markSeen, setWhatsNewEnabled, whatsNew } from './whatsNewState.svelte';

  /**
   * „Neu in {brand}“ - je Teil (Core, jedes Modul) und Version eine Zeile: Name, Version, die Zahl
   * der Neuerungen hervorgehoben und ihre Überschriften in Kurzform. Ein Klick klappt die Zeilen auf.
   * Die Texte kommen aus den Versionsseiten der Roadmap. „Mehr“ öffnet die Seite in der App, die die
   * Doku zeigt (`docsViewer` in der Registry) - ohne eine solche gibt es den Link nicht.
   */
  const docs = $derived(modules.all.find((m) => m.docsViewer));
  const single = $derived(whatsNew.entries.length === 1);

  function headlines(items: ChangeItem[]): string {
    return items.map((item) => splitTitle(item.text).title).filter(Boolean).join(' · ');
  }

  /** „Nicht mehr anzeigen“: abschalten, gesehen merken, sagen, wo es wieder angeht. */
  async function turnOff() {
    whatsNew.open = false;
    try {
      await setWhatsNewEnabled(false);
      toast.success(t('whatsnew.off.done'));
    } catch {
      toast.error(t('whatsnew.off.failed'));
    }
  }
</script>

<Dialog bind:open={whatsNew.open} onOpenChange={(open) => { if (!open) void markSeen(); }}>
  <DialogContent class="max-h-[85dvh] overflow-y-auto sm:max-w-lg">
    <DialogHeader>
      <DialogTitle>{t('whatsnew.title', { name: BRAND.name })}</DialogTitle>
    </DialogHeader>
    <div class="space-y-2">
      {#each whatsNew.entries as entry (entry.part + entry.version)}
        {@const parts = splitArea(entry.items)}
        {@const summary = headlines(parts.main)}
        <Collapsible open={single}>
          {#snippet children()}
            <div class="rounded-md border bg-muted/40 p-3">
              <CollapsibleTrigger>
                {#snippet child({ props })}
                  <button {...props} class="group flex w-full items-start gap-3 text-left">
                    <span class="min-w-0 flex-1 space-y-1">
                      <span class="flex flex-wrap items-baseline gap-x-2 gap-y-1">
                        <span class="text-sm font-medium">{whatsNew.labels[entry.part] ?? entry.part}</span>
                        <span class="font-mono text-xs text-muted-foreground">{entry.version}</span>
                        {#if parts.main.length}
                          <span class="rounded-full bg-info-subtle px-2 py-0.5 text-xs font-medium text-info-subtle-foreground">
                            {t(parts.main.length === 1 ? 'whatsnew.count.one' : 'whatsnew.count.other', { count: parts.main.length })}
                          </span>
                        {:else}
                          <span class="rounded-full bg-muted px-2 py-0.5 text-xs font-medium text-muted-foreground">
                            {t('whatsnew.backend', { count: parts.backend.length })}
                          </span>
                        {/if}
                      </span>
                      {#if summary}
                        <span class="line-clamp-2 block text-xs text-muted-foreground group-data-[state=open]:hidden">{summary}</span>
                      {/if}
                    </span>
                    <ChevronDown class="mt-0.5 size-4 shrink-0 text-muted-foreground transition-transform group-data-[state=open]:rotate-180" />
                  </button>
                {/snippet}
              </CollapsibleTrigger>
              <CollapsibleContent>
                {#snippet children()}
                  <div class="space-y-3 pt-3">
                    <ChangeList items={entry.items} />
                    {#if docs}
                      <a href="{docs.href}?seite={encodeURIComponent(entry.page)}" class="text-xs text-primary hover:underline" onclick={() => markSeen()}>{t('whatsnew.more')}</a>
                    {/if}
                  </div>
                {/snippet}
              </CollapsibleContent>
            </div>
          {/snippet}
        </Collapsible>
      {/each}
    </div>
    <DialogFooter class="gap-2">
      {#if whatsNew.auto}
        <Button variant="ghost" onclick={turnOff}>{t('whatsnew.off')}</Button>
      {/if}
      <Button onclick={markSeen}>{t('whatsnew.seen')}</Button>
    </DialogFooter>
  </DialogContent>
</Dialog>
