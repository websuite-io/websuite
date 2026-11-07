<!-- Lesezeichen bearbeiten: Gruppen und Links hinzufügen, verschieben, entfernen. -->
<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
  import * as Dialog from '#core/design/ui/dialog/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { ArrowDown, ArrowUp, Plus, Trash2 } from '@lucide/svelte';
  import { cleanGroups, move, type BookmarkGroup } from './bookmarks';

  interface Props {
    open: boolean;
    groups: BookmarkGroup[];
    onsave: (groups: BookmarkGroup[]) => void;
  }

  let { open = $bindable(), groups, onsave }: Props = $props();
  let draft = $state<BookmarkGroup[]>([]);

  $effect(() => {
    if (open) draft = groups.length ? structuredClone($state.snapshot(groups)) : [{ title: '', links: [{ title: '', url: '' }] }];
  });

  function save(event: SubmitEvent) {
    event.preventDefault();
    onsave(cleanGroups($state.snapshot(draft)));
    open = false;
  }
</script>

{#snippet iconButton(label: string, onclick: () => void, Icon: typeof Plus, disabled = false)}
  <Hint text={label}>
    <Button variant="ghost" size="icon-xs" aria-label={label} {disabled} {onclick}><Icon /></Button>
  </Hint>
{/snippet}

<Dialog.Root bind:open>
  <Dialog.Content class="max-h-[85vh] overflow-y-auto sm:max-w-2xl">
    <Dialog.Header>
      <Dialog.Title>{t('dashboard.links.dialog.title')}</Dialog.Title>
    </Dialog.Header>
    <form class="space-y-4" onsubmit={save}>
      {#each draft as group, g (g)}
        <div class="space-y-3 rounded-md border bg-muted/40 p-3">
          <div class="flex items-center gap-2">
            <Input bind:value={group.title} placeholder={t('dashboard.links.group')} aria-label={t('dashboard.links.group')} class="h-8 font-medium" />
            {@render iconButton(t('dashboard.links.group.up'), () => (draft = move(draft, g, g - 1)), ArrowUp, g === 0)}
            {@render iconButton(t('dashboard.links.group.down'), () => (draft = move(draft, g, g + 1)), ArrowDown, g === draft.length - 1)}
            {@render iconButton(t('dashboard.links.group.remove', { title: group.title }), () => (draft = draft.filter((_, i) => i !== g)), Trash2)}
          </div>
          {#each group.links as link, l (l)}
            <div class="grid grid-cols-[1fr_auto] items-center gap-2 sm:grid-cols-[12rem_1fr_auto]">
              <Input bind:value={link.title} placeholder={t('dashboard.links.link.title')} aria-label={t('dashboard.links.link.title')} class="h-8" />
              <Input bind:value={link.url} type="url" placeholder="https://" aria-label={t('dashboard.links.link.url')} class="col-start-1 h-8 sm:col-start-auto" />
              <div class="col-start-2 row-span-2 row-start-1 flex items-center sm:col-start-auto sm:row-span-1 sm:row-start-auto">
                {@render iconButton(t('dashboard.links.link.up'), () => (group.links = move(group.links, l, l - 1)), ArrowUp, l === 0)}
                {@render iconButton(t('dashboard.links.link.down'), () => (group.links = move(group.links, l, l + 1)), ArrowDown, l === group.links.length - 1)}
                {@render iconButton(t('dashboard.links.link.remove'), () => (group.links = group.links.filter((_, i) => i !== l)), Trash2)}
              </div>
            </div>
          {/each}
          <Button type="button" variant="ghost" size="sm" onclick={() => group.links.push({ title: '', url: '' })}>
            <Plus />{t('dashboard.links.link.add')}
          </Button>
        </div>
      {/each}
      <Dialog.Footer class="gap-2 sm:justify-between">
        <Button type="button" variant="outline" onclick={() => draft.push({ title: '', links: [{ title: '', url: '' }] })}>
          <Plus />{t('dashboard.links.group.add')}
        </Button>
        <div class="flex gap-2">
          <Button type="button" variant="outline" onclick={() => (open = false)}>{t('common.cancel')}</Button>
          <Button type="submit">{t('common.save')}</Button>
        </div>
      </Dialog.Footer>
    </form>
  </Dialog.Content>
</Dialog.Root>
