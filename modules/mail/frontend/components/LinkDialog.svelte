<script lang="ts">
  import { toast } from 'svelte-sonner';
  import { Search } from '@lucide/svelte';
  import { Dialog, DialogContent, DialogHeader, DialogTitle } from '#core/design/ui/dialog/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { addLink, searchTargets, type TargetGroup } from '../api';

  /**
   * Eine Unterhaltung von Hand zuordnen - an Ziele, die Erweiterungen anbieten (Organisation,
   * Kontakt, Ticket …). Ohne Erweiterung gibt es keine Ziele, und der Dialog sagt das.
   */
  let { open = $bindable(false), messageId, onlinked }: { open?: boolean; messageId: string; onlinked: () => void } = $props();

  let query = $state('');
  let groups = $state<TargetGroup[] | null>(null);
  let timer: ReturnType<typeof setTimeout> | undefined;

  $effect(() => {
    if (!open) return;
    const q = query;
    clearTimeout(timer);
    timer = setTimeout(async () => {
      groups = await searchTargets(q).catch(() => []);
    }, 200);
  });

  async function choose(target: string, id: string) {
    try {
      await addLink(messageId, target, id);
      toast.success(t('mail.links.added'));
      open = false;
      onlinked();
    } catch (e) {
      toast.error((e as Error).message);
    }
  }
</script>

<Dialog bind:open>
  <DialogContent class="sm:max-w-md">
    <DialogHeader><DialogTitle>{t('mail.links.add')}</DialogTitle></DialogHeader>
    <div class="space-y-4">
      <div class="relative">
        <Search size={16} class="pointer-events-none absolute top-1/2 left-3 -translate-y-1/2 text-muted-foreground" />
        <Input class="pl-9" type="search" bind:value={query} placeholder={t('mail.links.search')} aria-label={t('mail.links.search')} />
      </div>
      {#if groups && !groups.length}
        <p class="text-sm text-muted-foreground">{t('mail.links.noTargets')}</p>
      {:else if groups}
        <div class="max-h-80 space-y-4 overflow-y-auto">
          {#each groups as group (group.target)}
            <div class="space-y-1.5">
              <h3 class="text-sm font-medium">{t(group.kind)}</h3>
              {#if group.results.length}
                <ul class="divide-y rounded-md border">
                  {#each group.results as result (result.id)}
                    <li>
                      <button type="button" class="w-full px-3 py-2 text-left text-sm hover:bg-muted/50" onclick={() => choose(group.target, result.id)}>
                        <span class="block truncate">{result.label}</span>
                        {#if result.detail}<span class="block truncate text-xs text-muted-foreground">{result.detail}</span>{/if}
                      </button>
                    </li>
                  {/each}
                </ul>
              {:else}
                <p class="text-xs text-muted-foreground">{t('mail.links.noHits')}</p>
              {/if}
            </div>
          {/each}
        </div>
      {/if}
    </div>
  </DialogContent>
</Dialog>
