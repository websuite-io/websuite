<script lang="ts">
  import { FileText, UserRound } from '@lucide/svelte';
  import { toast } from 'svelte-sonner';
  import * as Popover from '#core/design/ui/popover/index.ts';
  import { buttonVariants } from '#core/design/ui/button/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { loadTicketTemplates, renderTemplate, type TicketTemplate } from '../lib/api';
  import { matchTemplates, shortcutQuery } from '../lib/templates';
  import PersonalTemplates from './PersonalTemplates.svelte';

  /**
   * Textbausteine im Antwortfeld (Ticket 0.6): der Knopf öffnet die Liste mit Suche; wer im Feld
   * „/kürzel“ tippt, sieht sie gleich gefiltert. Der gewählte Baustein kommt mit den Werten des
   * Tickets (am Server eingesetzt) ins Feld - geschickt wird erst, was man abschickt.
   *
   * Ticket 0.7: dahinter die eigenen Bausteine (Symbol Person), unten „Eigene Textbausteine“ zum
   * Bearbeiten; spricht der Kontakt Englisch, steht das oben, und eingesetzt wird der englische Text.
   */
  let { ticketId, value, setValue }: { ticketId: string; value: string; setValue: (text: string) => void } = $props();

  let open = $state(false);
  let query = $state('');
  let items = $state<TicketTemplate[] | null>(null);
  let language = $state('');
  let active = $state(0);
  let editing = $state(false);

  async function ensure(force = false) {
    if (items !== null && !force) return;
    const found = await loadTicketTemplates(ticketId).catch(() => ({ items: [], language: '' }));
    items = found.items;
    language = found.language;
  }

  function editOwn() {
    open = false;
    editing = true;
  }

  // „/kürzel“ allein im Feld öffnet die Liste mit genau dieser Suche.
  let typed = $derived(shortcutQuery(value));
  $effect(() => {
    if (typed === null) return;
    void ensure();
    query = typed;
    active = 0;
    open = true;
  });

  let found = $derived(matchTemplates(items ?? [], query));

  async function choose(item: TicketTemplate) {
    try {
      const text = await renderTemplate(ticketId, item.id);
      const keep = typed === null ? value.trimEnd() : '';
      setValue(keep ? `${keep}\n\n${text}` : text);
      open = false;
      query = '';
    } catch (e) {
      toast.error((e as Error).message);
    }
  }

  function keydown(event: KeyboardEvent) {
    if (event.key === 'ArrowDown') active = Math.min(active + 1, found.length - 1);
    else if (event.key === 'ArrowUp') active = Math.max(active - 1, 0);
    else if (event.key === 'Enter' && found[active]) void choose(found[active]);
    else return;
    event.preventDefault();
  }
</script>

<Popover.Root bind:open onOpenChange={(next) => next && void ensure()}>
  <Popover.Trigger class={buttonVariants({ variant: 'ghost', size: 'icon' })} aria-label={t('tickets.templates.insert')} title={t('tickets.templates.insert')}>
    <FileText size={16} />
  </Popover.Trigger>
  <Popover.Content align="start" sideOffset={6} class="w-[min(22rem,calc(100vw-2rem))] space-y-2 p-2">
    <Input
      bind:value={query}
      placeholder={t('tickets.templates.search')}
      aria-label={t('tickets.templates.search')}
      onkeydown={keydown}
      oninput={() => (active = 0)}
    />
    {#if language === 'en'}
      <p class="px-2 text-xs text-muted-foreground">{t('tickets.templates.english')}</p>
    {/if}
    {#if items === null}
      <p class="px-2 py-1.5 text-sm text-muted-foreground">…</p>
    {:else if !found.length}
      <p class="px-2 py-1.5 text-sm text-muted-foreground">{items.length ? t('tickets.templates.noMatch') : t('tickets.templates.none')}</p>
    {:else}
      <ul class="max-h-64 overflow-y-auto" role="listbox" aria-label={t('tickets.templates.title')}>
        {#each found as item, index (item.id)}
          <li role="option" aria-selected={index === active}>
            <button
              type="button"
              class="w-full rounded-md px-2 py-1.5 text-left text-sm hover:bg-accent {index === active ? 'bg-accent' : ''}"
              onclick={() => choose(item)}
              onmouseenter={() => (active = index)}
            >
              <span class="flex items-center gap-2">
                {#if item.personal}<UserRound size={14} class="shrink-0 text-muted-foreground" aria-label={t('tickets.templates.own')} />{/if}
                <span class="min-w-0 flex-1 truncate font-medium">{item.name}</span>
                {#if item.shortcut}<span class="shrink-0 font-mono text-xs text-muted-foreground">/{item.shortcut}</span>{/if}
              </span>
              <span class="line-clamp-1 text-xs text-muted-foreground">{language === 'en' && item.body_en ? item.body_en : item.body}</span>
            </button>
          </li>
        {/each}
      </ul>
    {/if}
    <div class="border-t pt-2">
      <button type="button" class="w-full rounded-md px-2 py-1.5 text-left text-sm text-muted-foreground hover:bg-accent" onclick={editOwn}>
        {t('tickets.templates.editOwn')}
      </button>
    </div>
  </Popover.Content>
</Popover.Root>

<PersonalTemplates bind:open={editing} onsaved={() => void ensure(true)} />
