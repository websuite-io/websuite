<!--
  Eine Liste von Adressen bearbeiten - für „Dienste“ (mit Name und Symbol) und „Neuigkeiten“
  (nur Feeds). Hinzufügen, verschieben, entfernen; gespeichert wird erst mit „Speichern“.
  „Adressen im eigenen Netz“ sieht nur ein Administrator - geprüft wird es trotzdem am Server.
-->
<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
  import * as Dialog from '#core/design/ui/dialog/index.ts';
  import * as Select from '#core/design/ui/select/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { Switch } from '#core/design/ui/switch/index.ts';
  import { ICON_NAMES } from '#core/shell/registry.ts';
  import { ArrowDown, ArrowUp, Plus, Trash2 } from '@lucide/svelte';
  import { move, normalizeSites, type Site } from './web';

  interface Props {
    open: boolean;
    title: string;
    items: Site[];
    limit: number;
    /** Name und Symbol je Eintrag (Dienste) - sonst nur die Adresse (Feeds). */
    named?: boolean;
    /** Den Schalter „Adressen im eigenen Netz“ zeigen (nur Administratoren). */
    showPrivate?: boolean;
    allowPrivate?: boolean;
    onsave: (items: Site[], allowPrivate: boolean) => void;
  }

  let { open = $bindable(), title, items, limit, named = false, showPrivate = false, allowPrivate = false, onsave }: Props = $props();
  let draft = $state<Site[]>([]);
  let priv = $state(false);

  $effect(() => {
    if (!open) return;
    draft = items.length ? structuredClone($state.snapshot(items)) : [{ title: '', url: '' }];
    priv = allowPrivate;
  });

  function save(event: SubmitEvent) {
    event.preventDefault();
    onsave(normalizeSites($state.snapshot(draft), limit), priv);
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
      <Dialog.Title>{title}</Dialog.Title>
    </Dialog.Header>
    <form class="space-y-4" onsubmit={save}>
      <div class="space-y-2">
        {#each draft as item, i (i)}
          <div class="grid grid-cols-[1fr_auto] items-center gap-2 {named ? 'sm:grid-cols-[10rem_1fr_8rem_auto]' : 'sm:grid-cols-[1fr_auto]'}">
            {#if named}
              <Input bind:value={item.title} placeholder={t('dashboard.web.list.name')} aria-label={t('dashboard.web.list.name')} class="h-8" />
            {/if}
            <Input bind:value={item.url} type="url" placeholder="https://" aria-label={t('dashboard.web.list.url')} class="col-start-1 h-8 sm:col-start-auto" />
            {#if named}
              <Select.Root type="single" value={item.icon ?? 'none'} onValueChange={(v) => (item.icon = v === 'none' ? undefined : v)}>
                <Select.Trigger size="sm" class="col-start-1 w-full sm:col-start-auto" aria-label={t('dashboard.web.list.icon')}>
                  {item.icon || t('dashboard.web.list.noIcon')}
                </Select.Trigger>
                <Select.Content>
                  <Select.Item value="none">{t('dashboard.web.list.noIcon')}</Select.Item>
                  {#each ICON_NAMES as name (name)}
                    <Select.Item value={name}>{name}</Select.Item>
                  {/each}
                </Select.Content>
              </Select.Root>
            {/if}
            <div class="col-start-2 row-start-1 flex items-center {named ? 'row-span-3 sm:row-span-1' : ''} sm:col-start-auto sm:row-start-auto">
              {@render iconButton(t('dashboard.web.list.up'), () => (draft = move(draft, i, i - 1)), ArrowUp, i === 0)}
              {@render iconButton(t('dashboard.web.list.down'), () => (draft = move(draft, i, i + 1)), ArrowDown, i === draft.length - 1)}
              {@render iconButton(t('dashboard.web.list.remove'), () => (draft = draft.filter((_, j) => j !== i)), Trash2)}
            </div>
          </div>
        {/each}
      </div>
      {#if showPrivate}
        <div class="flex items-center justify-between gap-3 rounded-md border bg-muted/40 p-3">
          <div class="flex items-center gap-1.5">
            <Label for="sites-private">{t('dashboard.web.monitor.private')}</Label>
            <InfoHint text={t('dashboard.web.monitor.privateHint')} />
          </div>
          <Switch id="sites-private" checked={priv} onCheckedChange={(v) => (priv = v)} />
        </div>
      {/if}
      <Dialog.Footer class="gap-2 sm:justify-between">
        <Button type="button" variant="outline" disabled={draft.length >= limit} onclick={() => draft.push({ title: '', url: '' })}>
          <Plus />{t('dashboard.web.list.add')}
        </Button>
        <div class="flex gap-2">
          <Button type="button" variant="outline" onclick={() => (open = false)}>{t('common.cancel')}</Button>
          <Button type="submit">{t('common.save')}</Button>
        </div>
      </Dialog.Footer>
    </form>
  </Dialog.Content>
</Dialog.Root>
