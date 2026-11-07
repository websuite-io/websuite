<script lang="ts">
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { AppWindow, Pencil, Plus, Trash2 } from '@lucide/svelte';
  import Hint from '#core/design/Hint.svelte';
  import { Badge } from '#core/design/ui/badge/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
  import { icon } from '#core/shell/icons.ts';
  import { systemApps } from '#core/shell/systemApps.svelte.ts';
  import { deleteLink, type SystemApp } from '#core/api/apps.ts';
  import SettingsSection from '../SettingsSection.svelte';
  import LinkAppDialog from './LinkAppDialog.svelte';

  /**
   * Einstellungen → Module und Apps → Links, für jedes Konto: eigene Links und die für alle;
   * anlegen, Adresse und Fenster ändern, löschen - was man darf (`can_edit`).
   */
  let dialogOpen = $state(false);
  let editing = $state<SystemApp | null>(null);

  onMount(() => void systemApps.load());

  let links = $derived(systemApps.list.filter((app) => app.origin === 'link'));
  const plain = (id: string) => systemApps.plain.find((app) => app.id === id) ?? null;

  function add() {
    editing = null;
    dialogOpen = true;
  }

  function edit(id: string) {
    editing = plain(id);
    dialogOpen = true;
  }

  async function remove(id: string, label: string) {
    const confirmed = await confirmAction({
      title: t('looks.linkDelete'),
      description: t('looks.linkDeleteDescription'),
      confirmLabel: t('looks.linkDelete'),
      destructive: true
    });
    if (!confirmed) return;
    try {
      systemApps.set(await deleteLink(id.replace(/^link\./, '')));
      toast.success(t('looks.linkDeleted', { label }));
    } catch (e) {
      toast.error((e as Error).message);
    }
  }

  const host = (url: string) => {
    try {
      return new URL(url).host;
    } catch {
      return url;
    }
  };
</script>

<SettingsSection title={t('looks.links')} description={t('looks.linksHint')}>
  <div class="space-y-4">
    {#if links.length}
      <ul class="divide-y">
        {#each links as link (link.id)}
          {@const Symbol = icon(link.icon)}
          <li class="flex items-center gap-3 py-2">
            {#if link.image}
              <img src={link.image} alt="" class="size-8 shrink-0 rounded-md object-contain" />
            {:else}
              <span class="flex size-8 shrink-0 items-center justify-center rounded-md bg-muted"><Symbol class="size-4" /></span>
            {/if}
            <div class="min-w-0 flex-1">
              <p class="flex items-center gap-1.5 truncate text-sm font-medium">
                {link.label}
                <Badge variant="outline">{link.shared ? t('looks.linkShared') : t('looks.linkOwn')}</Badge>
              </p>
              <p class="truncate text-xs text-muted-foreground">{host(link.url)}</p>
            </div>
            {#if link.in_window}
              <Hint text={t('looks.inWindow')}><AppWindow class="size-4 text-muted-foreground" /></Hint>
            {/if}
            {#if link.can_edit}
              <Hint text={t('looks.editLink')}>
                <Button variant="ghost" size="icon" class="size-9" aria-label={t('looks.editLink')} onclick={() => edit(link.id)}>
                  <Pencil class="size-4" />
                </Button>
              </Hint>
              <Hint text={t('looks.linkDelete')}>
                <Button variant="ghost" size="icon" class="size-9" aria-label={t('looks.linkDelete')} onclick={() => remove(link.id, link.label)}>
                  <Trash2 class="size-4" />
                </Button>
              </Hint>
            {/if}
          </li>
        {/each}
      </ul>
    {:else}
      <p class="rounded-md border border-dashed bg-card p-3 text-sm text-muted-foreground">{t('looks.linksEmpty')}</p>
    {/if}
    <Button variant="outline" onclick={add}><Plus class="size-4" />{t('looks.addLink')}</Button>
  </div>
</SettingsSection>

<LinkAppDialog bind:open={dialogOpen} link={editing} onsaved={(apps) => systemApps.set(apps)} />
