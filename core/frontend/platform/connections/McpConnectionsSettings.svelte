<script lang="ts">
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { Eye, PenLine, Pencil, Plug, Plus, RefreshCw, Trash2, UsersRound } from '@lucide/svelte';
  import Hint from '#core/design/Hint.svelte';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import * as DropdownMenu from '#core/design/ui/dropdown-menu/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { Switch } from '#core/design/ui/switch/index.ts';
  import { ToggleGroup, type ToggleOption } from '#core/design/ui/toggle-group/index.ts';
  import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
  import { language, t } from '#core/i18n/i18n.svelte.ts';
  import { deleteConnection, loadConnections, testConnection, type ConnectionKind } from '#core/api/connections.ts';
  import {
    EVERYONE,
    adoptMcpSuggestion,
    loadMcp,
    loadMcpCalls,
    updateMcpTool,
    type McpCallEntry,
    type McpConnection,
    type McpOverview,
    type McpSuggestion,
    type McpTool,
    type McpToolChange
  } from '#core/api/mcpConnections.ts';
  import SettingsSection from '../SettingsSection.svelte';
  import ConnectionDialog from './ConnectionDialog.svelte';
  import ConnectionStatus from './ConnectionStatus.svelte';

  /**
   * Einstellungen → Verbindungen → MCP-Server (Core 1.3.6): Verbindungen zu fremden MCP-Servern,
   * ihre Werkzeuge mit Freigabe (an/aus, lesend/ändernd, ohne Rückfrage, Gruppen) und das
   * Protokoll der Aufrufe. Anlegen und Prüfen wie jede Verbindung (Art `mcp`). Beschreibungen
   * fremder Werkzeuge sind Text eines fremden Servers - nur im Tooltip, nie als HTML.
   */

  let data = $state<McpOverview | null>(null);
  let kinds = $state<ConnectionKind[]>([]);
  let calls = $state<McpCallEntry[]>([]);
  let error = $state('');
  let selectedId = $state('');
  let dialogOpen = $state(false);
  let editing = $state<McpConnection | null>(null);
  let testing = $state('');
  let saving = $state('');
  let showAll = $state(false);

  let selected = $derived(data?.connections.find((c) => c.id === selectedId) ?? data?.connections[0] ?? null);
  let shownCalls = $derived(showAll ? calls : calls.slice(0, 20));

  onMount(async () => {
    try {
      const [overview, connections] = await Promise.all([loadMcp(), loadConnections()]);
      data = overview;
      kinds = connections.kinds.filter((k) => k.kind === 'mcp');
      await reloadCalls();
    } catch (e) {
      error = (e as Error).message;
    }
  });

  async function reload() {
    data = await loadMcp();
  }

  async function reloadCalls() {
    try {
      calls = (await loadMcpCalls()).calls;
    } catch (e) {
      toast.error((e as Error).message);
    }
  }

  async function test(id: string) {
    testing = id;
    try {
      const result = await testConnection(id);
      if (result.ok) toast.success(t('connections.mcp.tested', { detail: result.detail }));
      else toast.error(t('connections.testFailed', { detail: result.detail }));
      await reload();
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      testing = '';
    }
  }

  async function saved(id: string) {
    await reload();
    selectedId = id;
    // Gleich prüfen - erst dann gibt es die Werkzeugliste.
    if (id) await test(id);
  }

  async function remove(connection: McpConnection) {
    const ok = await confirmAction({
      title: t('connections.delete.title'),
      description: t('connections.mcp.deleteText'),
      confirmLabel: t('common.delete'),
      destructive: true
    });
    if (!ok) return;
    try {
      await deleteConnection(connection.id);
      await reload();
      toast.success(t('connections.deleted'));
    } catch (e) {
      toast.error((e as Error).message);
    }
  }

  async function adopt(suggestion: McpSuggestion) {
    try {
      const overview = await adoptMcpSuggestion(suggestion.source, suggestion.id);
      data = overview;
      toast.success(t('connections.mcp.adopted', { label: suggestion.label }));
      if (overview.id) await saved(overview.id);
    } catch (e) {
      toast.error((e as Error).message);
    }
  }

  async function change(connection: McpConnection, tool: McpTool, values: Omit<McpToolChange, 'name'>) {
    saving = `${connection.id}/${tool.name}`;
    try {
      data = await updateMcpTool(connection.id, { name: tool.name, ...values });
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      saving = '';
    }
  }

  /** Gruppen umschalten: „alle“ und „nur Admins“ stehen allein, Gruppen schliessen sie aus. */
  function toggleGroup(tool: McpTool, group: string): string[] {
    if (group === EVERYONE) return tool.groups.includes(EVERYONE) ? [] : [EVERYONE];
    const rest = tool.groups.filter((g) => g !== EVERYONE);
    return rest.includes(group) ? rest.filter((g) => g !== group) : [...rest, group];
  }

  function who(tool: McpTool): string {
    if (tool.groups.includes(EVERYONE)) return t('connections.mcp.groups.everyone');
    if (!tool.groups.length) return t('connections.mcp.groups.admins');
    return tool.groups.join(', ');
  }

  const modes: ToggleOption<'read' | 'write'>[] = [
    { value: 'read', label: t('connections.mcp.read'), icon: Eye, hint: t('connections.mcp.read.hint') },
    { value: 'write', label: t('connections.mcp.write'), icon: PenLine, hint: t('connections.mcp.write.hint') }
  ];

  function when(iso: string): string {
    return new Date(iso).toLocaleString(language.locale, { dateStyle: 'short', timeStyle: 'short' });
  }

  function via(entry: McpCallEntry): string {
    return entry.via === 'mcp' ? t('connections.mcp.via.mcp') : entry.via;
  }
</script>

{#if error}
  <p class="text-sm text-destructive">{error}</p>
{:else if !data}
  <Skeleton class="h-24 w-full" />
{:else}
  <div class="space-y-8">
    <SettingsSection title={t('connections.mcp.title')} description={t('connections.mcp.hint')}>
      {#if data.connections.length}
        <ul class="divide-y rounded-md border">
          {#each data.connections as connection (connection.id)}
            {@const active = selected?.id === connection.id}
            <li class="flex flex-wrap items-center justify-between gap-2 p-3 text-sm {active ? 'bg-muted/40' : ''}">
              <button
                type="button"
                class="flex min-w-0 flex-1 items-center gap-2 text-left"
                aria-pressed={active}
                onclick={() => (selectedId = connection.id)}
              >
                <ConnectionStatus {connection} />
                <span class="min-w-0">
                  <span class="block truncate font-medium">{connection.label}</span>
                  <span class="block truncate text-xs text-muted-foreground">
                    <span class="font-mono">{connection.prefix}__</span> · {connection.url} · {t('connections.mcp.count', {
                      on: connection.tools.filter((tool) => tool.enabled).length,
                      all: connection.tools.length
                    })}
                  </span>
                </span>
              </button>
              <div class="flex gap-2">
                <Hint text={t('connections.test')}>
                  <Button variant="ghost" size="icon" disabled={testing === connection.id} onclick={() => test(connection.id)} aria-label={t('connections.test')}>
                    <Plug size={16} />
                  </Button>
                </Hint>
                <Hint text={t('connections.edit')}>
                  <Button variant="ghost" size="icon" onclick={() => { editing = connection; dialogOpen = true; }} aria-label={t('connections.edit')}>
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
        <p class="rounded-md border border-dashed bg-card p-3 text-sm text-muted-foreground">{t('connections.mcp.empty')}</p>
      {/if}
      {#if data.suggestions.length}
        <div class="space-y-1.5">
          <p class="flex items-center gap-1.5 text-sm font-medium">
            {t('connections.mcp.suggestions')}<InfoHint text={t('connections.mcp.suggestions.hint')} />
          </p>
          <ul class="divide-y rounded-md border bg-muted/40">
            {#each data.suggestions as suggestion (`${suggestion.source}:${suggestion.id}`)}
              <li class="flex flex-wrap items-center justify-between gap-2 p-3 text-sm">
                <div class="min-w-0">
                  <p class="truncate font-medium">{suggestion.label}</p>
                  <p class="truncate text-xs text-muted-foreground">{suggestion.url}</p>
                </div>
                <Button variant="outline" size="sm" onclick={() => adopt(suggestion)}>{t('connections.mcp.adopt')}</Button>
              </li>
            {/each}
          </ul>
        </div>
      {/if}
      {#if kinds.length}
        <Button onclick={() => { editing = null; dialogOpen = true; }}><Plus size={16} class="mr-1" />{t('connections.mcp.add')}</Button>
      {/if}
    </SettingsSection>

    {#if selected}
      {@const connection = selected}
      <SettingsSection title={t('connections.mcp.tools', { label: connection.label })} description={t('connections.mcp.tools.hint')}>
        {#if connection.tools.length}
          <ul class="divide-y rounded-md border">
            {#each connection.tools as tool (tool.name)}
              {@const busy = saving === `${connection.id}/${tool.name}`}
              <li class="space-y-2 p-3 text-sm">
                <div class="flex items-start justify-between gap-2">
                  <div class="min-w-0">
                    <p class="flex items-center gap-1.5">
                      <span class="truncate font-mono">{tool.name}</span>
                      {#if tool.description}<InfoHint text={tool.description} />{/if}
                    </p>
                    {#if tool.title}<p class="truncate text-xs text-muted-foreground">{tool.title}</p>{/if}
                  </div>
                  <Switch
                    checked={tool.enabled}
                    disabled={busy}
                    aria-label={t('connections.mcp.enabled', { name: tool.name })}
                    onCheckedChange={(checked) => change(connection, tool, { enabled: checked })}
                  />
                </div>
                <div class="flex flex-wrap items-center gap-2">
                  <ToggleGroup
                    options={modes}
                    value={tool.writes ? 'write' : 'read'}
                    disabled={busy}
                    label={t('connections.mcp.mode')}
                    onchange={(mode) => change(connection, tool, { writes: mode === 'write' })}
                  />
                  {#if tool.writes}
                    <span class="flex items-center gap-1.5 text-muted-foreground">
                      <Switch
                        checked={tool.direct}
                        disabled={busy}
                        aria-label={t('connections.mcp.direct')}
                        onCheckedChange={(checked) => change(connection, tool, { direct: checked })}
                      />
                      {t('connections.mcp.direct')}
                      <InfoHint text={t('connections.mcp.direct.hint')} />
                    </span>
                  {/if}
                  <DropdownMenu.Root>
                    <DropdownMenu.Trigger>
                      {#snippet child({ props })}
                        <Button {...props} variant="ghost" size="sm" disabled={busy} class="max-w-full text-muted-foreground">
                          <UsersRound size={14} /><span class="truncate">{who(tool)}</span>
                        </Button>
                      {/snippet}
                    </DropdownMenu.Trigger>
                    <DropdownMenu.Content align="start">
                      <DropdownMenu.Label class="text-xs font-normal text-muted-foreground">{t('connections.mcp.groups')}</DropdownMenu.Label>
                      <DropdownMenu.CheckboxItem
                        checked={tool.groups.includes(EVERYONE)}
                        onCheckedChange={() => change(connection, tool, { groups: toggleGroup(tool, EVERYONE) })}
                      >
                        {t('connections.mcp.groups.everyone')}
                      </DropdownMenu.CheckboxItem>
                      {#each data.groups as group (group)}
                        <DropdownMenu.CheckboxItem
                          checked={tool.groups.includes(group)}
                          onCheckedChange={() => change(connection, tool, { groups: toggleGroup(tool, group) })}
                        >
                          {group}
                        </DropdownMenu.CheckboxItem>
                      {/each}
                      <DropdownMenu.Separator />
                      <DropdownMenu.Label class="text-xs font-normal text-muted-foreground">{t('connections.mcp.groups.adminsAlways')}</DropdownMenu.Label>
                    </DropdownMenu.Content>
                  </DropdownMenu.Root>
                </div>
              </li>
            {/each}
          </ul>
        {:else}
          <p class="rounded-md border border-dashed bg-card p-3 text-sm text-muted-foreground">{t('connections.mcp.noTools')}</p>
        {/if}
      </SettingsSection>
    {/if}

    <SettingsSection title={t('connections.mcp.calls')} description={t('connections.mcp.calls.hint')}>
      {#if calls.length}
        <ul class="divide-y rounded-md border">
          {#each shownCalls as entry (entry.id)}
            {@const state = entry.ok ? t('connections.mcp.calls.ok') : t('connections.mcp.calls.failed', { reason: entry.error || '?' })}
            <li class="flex items-center gap-2 p-3 text-sm">
              <Hint text={state}>
                <span class="inline-block size-2 shrink-0 rounded-full {entry.ok ? 'bg-success' : 'bg-destructive'}" role="img" aria-label={state}></span>
              </Hint>
              <div class="min-w-0 flex-1">
                <p class="truncate"><span class="font-medium">{entry.connection}</span> · <span class="font-mono">{entry.tool}</span></p>
                <p class="text-xs text-muted-foreground">
                  {when(entry.at)} · {entry.user || '—'} · {via(entry)} · {entry.duration_ms} ms
                </p>
              </div>
            </li>
          {/each}
        </ul>
      {:else}
        <p class="rounded-md border border-dashed bg-card p-3 text-sm text-muted-foreground">{t('connections.mcp.calls.empty')}</p>
      {/if}
      <div class="flex flex-wrap gap-2">
        <Button variant="ghost" size="sm" onclick={reloadCalls}><RefreshCw size={14} />{t('connections.mcp.calls.reload')}</Button>
        {#if calls.length > shownCalls.length}
          <Button variant="ghost" size="sm" onclick={() => (showAll = true)}>{t('connections.mcp.calls.more', { count: calls.length })}</Button>
        {/if}
      </div>
    </SettingsSection>
  </div>

  <ConnectionDialog bind:open={dialogOpen} {kinds} kind="mcp" connection={editing} onsaved={(_overview, id) => saved(id)} />
{/if}
