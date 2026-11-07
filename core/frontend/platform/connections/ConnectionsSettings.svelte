<script lang="ts">
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { Pencil, Plug, Plus, Trash2 } from '@lucide/svelte';
  import Hint from '#core/design/Hint.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import {
    deleteConnection,
    loadConnections,
    testConnection,
    type Connection,
    type ConnectionsOverview
  } from '#core/api/connections.ts';
  import SettingsSection from '../SettingsSection.svelte';
  import ConnectionDialog from './ConnectionDialog.svelte';
  import ConnectionStatus from './ConnectionStatus.svelte';

  /**
   * Einstellungen → Verbindungen: alle Zugänge zu anderen Diensten, gemeinsam
   * fürs Team. Welche Arten es gibt, melden die Module an; welche Verbindung
   * eine App nutzt, wählt man in deren Einstellungen (`ConnectionPicker`).
   */

  let data = $state<ConnectionsOverview | null>(null);
  let error = $state('');
  let dialogOpen = $state(false);
  let editing = $state<Connection | null>(null);
  let testing = $state('');

  onMount(async () => {
    try {
      data = await loadConnections();
    } catch (e) {
      error = (e as Error).message;
    }
  });

  /** MCP-Server haben ihre eigene Seite mit Werkzeugen und Protokoll (Verbindungen → MCP-Server). */
  const OWN_PAGE = 'mcp';
  let listed = $derived(data?.connections.filter((c) => c.kind !== OWN_PAGE) ?? []);
  let kinds = $derived(data?.kinds.filter((k) => k.kind !== OWN_PAGE) ?? []);

  function kindLabel(kind: string) {
    const found = data?.kinds.find((k) => k.kind === kind);
    return found ? t(found.label) : kind;
  }

  async function test(connection: Connection) {
    testing = connection.id;
    try {
      const result = await testConnection(connection.id);
      if (result.ok) toast.success(t('connections.testOk'));
      else toast.error(t('connections.testFailed', { detail: result.detail }));
      data = await loadConnections();
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      testing = '';
    }
  }

  async function remove(connection: Connection) {
    const apps = connection.in_use.map((key) => t(key)).join(', ');
    const ok = await confirmAction({
      title: t('connections.delete.title'),
      description: apps ? t('connections.delete.inUse', { apps }) : t('connections.delete.description'),
      confirmLabel: t('common.delete'),
      destructive: true
    });
    if (!ok) return;
    try {
      data = await deleteConnection(connection.id);
      toast.success(t('connections.deleted'));
    } catch (e) {
      toast.error((e as Error).message);
    }
  }
</script>

<SettingsSection title={t('connections.title')} description={t('connections.hint')}>
  {#if error}
    <p class="text-sm text-destructive">{error}</p>
  {:else if !data}
    <Skeleton class="h-24 w-full" />
  {:else}
    <div class="space-y-4">
      {#if listed.length}
        <ul class="divide-y rounded-md border">
          {#each listed as connection (connection.id)}
            <li class="flex flex-wrap items-center justify-between gap-2 p-3 text-sm">
              <div class="flex min-w-0 items-center gap-2">
                <ConnectionStatus {connection} />
                <div class="min-w-0">
                  <p class="truncate font-medium">{connection.label}</p>
                  <p class="truncate text-xs text-muted-foreground">
                    {kindLabel(connection.kind)} · {connection.url}{#if connection.in_use.length}
                      · {t('connections.inUse', { apps: connection.in_use.map((key) => t(key)).join(', ') })}{/if}
                  </p>
                </div>
              </div>
              <div class="flex gap-2">
                <Hint text={t('connections.test')}>
                  <Button variant="ghost" size="icon" disabled={testing === connection.id || !connection.available} onclick={() => test(connection)} aria-label={t('connections.test')}>
                    <Plug size={16} />
                  </Button>
                </Hint>
                <Hint text={t('connections.edit')}>
                  <Button variant="ghost" size="icon" disabled={!connection.available} onclick={() => { editing = connection; dialogOpen = true; }} aria-label={t('connections.edit')}>
                    <Pencil size={16} />
                  </Button>
                </Hint>
                <Hint text={t('common.delete')}>
                  <Button variant="ghost" size="icon" onclick={() => remove(connection)} aria-label={t('common.delete')}><Trash2 size={16} /></Button>
                </Hint>
              </div>
            </li>
          {/each}
        </ul>
      {:else}
        <p class="rounded-md border border-dashed bg-card p-3 text-sm text-muted-foreground">{t('connections.empty')}</p>
      {/if}
      {#if kinds.length}
        <Button variant="outline" onclick={() => { editing = null; dialogOpen = true; }}><Plus size={16} class="mr-1" />{t('connections.add')}</Button>
      {:else}
        <p class="text-sm text-muted-foreground">{t('connections.noKinds')}</p>
      {/if}
    </div>
  {/if}
</SettingsSection>

{#if data}
  <ConnectionDialog bind:open={dialogOpen} {kinds} connection={editing} onsaved={(overview) => (data = overview)} />
{/if}
