<script lang="ts">
  import { Download, RefreshCw } from '@lucide/svelte';
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { requireUser } from '#core/auth/auth.ts';
  import Hint from '#core/design/Hint.svelte';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import * as Select from '#core/design/ui/select/index.ts';
  import * as Sheet from '#core/design/ui/sheet/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import * as Table from '#core/design/ui/table/index.ts';
  import * as Tabs from '#core/design/ui/tabs/index.ts';
  import { language, t } from '#core/i18n/i18n.svelte.ts';
  import PageShell from '#core/shell/PageShell.svelte';
  import {
    download,
    loadCommands,
    loadLogins,
    loadSession,
    loadSessions,
    loadStatus,
    toCsv,
    type Command,
    type Kind,
    type Login,
    type ProtocolStatus,
    type Range,
    type Session,
    type SessionText
  } from './api';

  /**
   * Protokoll (Server 0.1.5, Stufe 3): Anmeldungen über SSH und Cockpit, jeder Befehl (auditd),
   * aufgezeichnete sudo-Sitzungen mit Wiedergabe als Text. Nur lesen; jeder Abruf mit frischer
   * Anmeldung (fragt `apiFetch`). Alles kommt geschwärzt vom Server; Ausgaben nur als Text.
   */
  type Tab = 'logins' | 'commands' | 'sessions';
  let tab = $state<Tab>('logins');
  let range = $state<Range>('today');
  let user = $state('');
  let kind = $state<Kind | ''>('');
  let status = $state<ProtocolStatus | null>(null);
  let logins = $state<Login[] | null>(null);
  let commands = $state<Command[] | null>(null);
  let sessions = $state<Session[] | null>(null);
  let available = $state(true);
  let truncated = $state(false);
  let error = $state('');
  let loading = $state(false);
  let open = $state(false);
  let replay = $state<SessionText | null>(null);
  let replayOf = $state<Session | null>(null);

  const RANGES: Range[] = ['today', 'yesterday', 'week', 'month'];
  const KINDS: (Kind | '')[] = ['', 'user', 'service', 'container'];
  const ALL = '-';
  const when = (iso: string) => new Date(iso).toLocaleString(language.locale);

  async function load() {
    loading = true;
    const who = user.trim();
    try {
      if (tab === 'logins') {
        const r = await loadLogins(range, who);
        logins = r.logins;
        available = r.available;
        truncated = !!r.truncated;
      } else if (tab === 'commands') {
        const r = await loadCommands(range, who, kind);
        commands = r.commands;
        available = r.available;
        truncated = !!r.truncated;
      } else {
        const r = await loadSessions(who);
        sessions = r.sessions;
        available = r.available;
        truncated = !!r.truncated;
      }
      error = '';
    } catch (e) {
      error = e instanceof Error ? e.message : String(e);
    } finally {
      loading = false;
    }
  }

  async function show(session: Session) {
    replayOf = session;
    replay = null;
    open = true;
    try {
      replay = await loadSession(session.id);
    } catch (e) {
      open = false;
      toast.error((e as Error).message);
    }
  }

  function exportCsv() {
    const stamp = new Date().toISOString().slice(0, 16).replace(/[:T]/g, '-');
    if (tab === 'logins' && logins) {
      download(`protokoll-anmeldungen-${stamp}.csv`, toCsv(
        ['time', 'via', 'ok', 'method', 'user', 'from'],
        logins.map((l) => [l.time, l.via, l.ok, l.method, l.user, l.from])
      ));
    } else if (tab === 'commands' && commands) {
      download(`protokoll-befehle-${stamp}.csv`, toCsv(
        ['time', 'user', 'as', 'kind', 'command', 'exe', 'cwd', 'tty', 'session', 'ok', 'exit'],
        commands.map((c) => [c.time, c.user, c.as, c.kind, c.command, c.exe, c.cwd, c.tty, c.session, c.ok, c.exit])
      ));
    } else if (tab === 'sessions' && sessions) {
      download(`protokoll-sitzungen-${stamp}.csv`, toCsv(
        ['time', 'user', 'as', 'tty', 'cwd', 'command', 'id'],
        sessions.map((s) => [s.time, s.user, s.as, s.tty, s.cwd, s.command, s.id])
      ));
    }
  }

  function setTab(value: string) {
    tab = value as Tab;
    void load();
  }

  onMount(async () => {
    if (!(await requireUser())) return;
    try {
      status = await loadStatus();
    } catch (e) {
      error = e instanceof Error ? e.message : String(e);
      return;
    }
    await load();
  });

  const rows = $derived(tab === 'logins' ? logins : tab === 'commands' ? commands : sessions);
  const kindLabel = (k: string) => t(`libreworkspace.protokoll.kind.${k || 'all'}`);
</script>

<svelte:head><title>{t('libreworkspace.protokoll.title')}</title></svelte:head>

<PageShell>
  <div class="space-y-8">
    <div class="space-y-1.5">
      <div class="flex items-center justify-between gap-2">
        <h1 class="flex items-center gap-1.5 text-2xl font-bold tracking-tight">
          {t('libreworkspace.protokoll.title')}
          <InfoHint text={t('libreworkspace.protokoll.hint')} />
        </h1>
        <div class="flex items-center gap-2">
          <Hint text={t('libreworkspace.protokoll.export')}>
            <Button variant="ghost" size="icon" onclick={exportCsv} disabled={!rows?.length} aria-label={t('libreworkspace.protokoll.export')}>
              <Download />
            </Button>
          </Hint>
          <Hint text={t('libreworkspace.protokoll.refresh')}>
            <Button variant="ghost" size="icon" onclick={load} disabled={loading} aria-label={t('libreworkspace.protokoll.refresh')}>
              <RefreshCw class={loading ? 'animate-spin' : ''} />
            </Button>
          </Hint>
        </div>
      </div>
      {#if status}
        <p class="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-muted-foreground">
          {#each [['audit', status.audit], ['locked', status.locked], ['sudo', status.sudo_io]] as [key, on] (key)}
            <Hint text={t(`libreworkspace.protokoll.status.${key}${on ? '' : 'Off'}`)}>
              <span class="inline-flex items-center gap-1.5">
                <span class="size-2 rounded-full {on ? 'bg-success' : 'bg-muted-foreground/40'}" aria-hidden="true"></span>
                {t(`libreworkspace.protokoll.status.${key}Short`)}
              </span>
            </Hint>
          {/each}
          {#if status.days}<span>{t('libreworkspace.protokoll.days', { days: status.days })}</span>{/if}
        </p>
      {/if}
    </div>

    {#if status && !status.configured}
      <div class="flex items-center gap-1.5 rounded-lg border border-dashed bg-card p-4 text-sm text-muted-foreground sm:p-5">
        {t('libreworkspace.protokoll.notSetUp')}
        <InfoHint text={t('libreworkspace.protokoll.setupHint')} />
      </div>
    {/if}

    <Tabs.Root value={tab} onValueChange={setTab} class="space-y-4">
      <div class="flex flex-wrap items-center justify-between gap-2">
        <Tabs.List>
          <Tabs.Trigger value="logins">{t('libreworkspace.protokoll.logins')}</Tabs.Trigger>
          <Tabs.Trigger value="commands">{t('libreworkspace.protokoll.commands')}</Tabs.Trigger>
          <Tabs.Trigger value="sessions">{t('libreworkspace.protokoll.sessions')}</Tabs.Trigger>
        </Tabs.List>
        <form class="flex flex-wrap items-center gap-2" onsubmit={(e) => { e.preventDefault(); void load(); }}>
          <Input class="w-36" bind:value={user} placeholder={t('libreworkspace.protokoll.user')} aria-label={t('libreworkspace.protokoll.user')} autocomplete="off" />
          {#if tab !== 'sessions'}
            <Select.Root type="single" value={range} onValueChange={(v) => { if (v) { range = v as Range; void load(); } }}>
              <Select.Trigger class="w-36" aria-label={t('libreworkspace.protokoll.range')}>{t(`libreworkspace.protokoll.range.${range}`)}</Select.Trigger>
              <Select.Content>
                {#each RANGES as r (r)}<Select.Item value={r}>{t(`libreworkspace.protokoll.range.${r}`)}</Select.Item>{/each}
              </Select.Content>
            </Select.Root>
          {/if}
          {#if tab === 'commands'}
            <Select.Root type="single" value={kind || ALL} onValueChange={(v) => { if (v) { kind = (v === ALL ? '' : v) as Kind | ''; void load(); } }}>
              <Select.Trigger class="w-40" aria-label={t('libreworkspace.protokoll.kind')}>{kindLabel(kind)}</Select.Trigger>
              <Select.Content>
                {#each KINDS as k (k || ALL)}<Select.Item value={k || ALL}>{kindLabel(k)}</Select.Item>{/each}
              </Select.Content>
            </Select.Root>
          {/if}
          <Button type="submit" variant="outline" disabled={loading}>{t('libreworkspace.protokoll.filter')}</Button>
        </form>
      </div>

      {#if error}
        <div class="rounded-lg border border-dashed bg-card p-4 text-sm text-muted-foreground sm:p-5">{error}</div>
      {:else if rows === null}
        <Skeleton class="h-48 w-full" />
      {:else if !available}
        <div class="rounded-lg border border-dashed bg-card p-4 text-sm text-muted-foreground sm:p-5">{t(`libreworkspace.protokoll.unavailable.${tab}`)}</div>
      {:else if !rows.length}
        <div class="rounded-lg border border-dashed bg-card p-4 text-sm text-muted-foreground sm:p-5">{t('libreworkspace.protokoll.empty')}</div>
      {:else}
        <div class="space-y-2">
          <div class="overflow-x-auto rounded-lg border bg-card">
            <Table.Root>
              {#if tab === 'logins' && logins}
                <Table.Header>
                  <Table.Row>
                    <Table.Head>{t('libreworkspace.protokoll.col.time')}</Table.Head>
                    <Table.Head>{t('libreworkspace.protokoll.col.user')}</Table.Head>
                    <Table.Head>{t('libreworkspace.protokoll.col.via')}</Table.Head>
                    <Table.Head>{t('libreworkspace.protokoll.col.from')}</Table.Head>
                  </Table.Row>
                </Table.Header>
                <Table.Body>
                  {#each logins as row, i (i)}
                    <Table.Row>
                      <Table.Cell class="whitespace-nowrap tabular-nums">
                        <span class="inline-flex items-center gap-2">
                          <Hint text={t(row.ok ? 'libreworkspace.protokoll.ok' : 'libreworkspace.protokoll.failed')}>
                            <span class="size-2 shrink-0 rounded-full {row.ok ? 'bg-success' : 'bg-destructive'}" role="img" aria-label={t(row.ok ? 'libreworkspace.protokoll.ok' : 'libreworkspace.protokoll.failed')}></span>
                          </Hint>
                          {when(row.time)}
                        </span>
                      </Table.Cell>
                      <Table.Cell class="font-medium">{row.user}</Table.Cell>
                      <Table.Cell>{row.via === 'ssh' ? 'SSH' : 'Cockpit'} <span class="text-xs text-muted-foreground">{row.method}</span></Table.Cell>
                      <Table.Cell class="tabular-nums">{row.from || '–'}</Table.Cell>
                    </Table.Row>
                  {/each}
                </Table.Body>
              {:else if tab === 'commands' && commands}
                <Table.Header>
                  <Table.Row>
                    <Table.Head>{t('libreworkspace.protokoll.col.time')}</Table.Head>
                    <Table.Head>{t('libreworkspace.protokoll.col.user')}</Table.Head>
                    <Table.Head>{t('libreworkspace.protokoll.col.command')}</Table.Head>
                  </Table.Row>
                </Table.Header>
                <Table.Body>
                  {#each commands as row, i (i)}
                    <Table.Row>
                      <Table.Cell class="whitespace-nowrap tabular-nums">
                        <span class="inline-flex items-center gap-2">
                          <Hint text={t(row.ok ? 'libreworkspace.protokoll.started' : 'libreworkspace.protokoll.notStarted', { exit: row.exit })}>
                            <span class="size-2 shrink-0 rounded-full {row.ok ? 'bg-success' : 'bg-destructive'}" role="img" aria-label={t(row.ok ? 'libreworkspace.protokoll.started' : 'libreworkspace.protokoll.notStarted', { exit: row.exit })}></span>
                          </Hint>
                          {when(row.time)}
                        </span>
                      </Table.Cell>
                      <Table.Cell class="whitespace-nowrap">
                        <span class="font-medium">{row.user || row.as}</span>
                        {#if row.user && row.as && row.as !== row.user}<span class="text-xs text-muted-foreground"> → {row.as}</span>{/if}
                        <span class="block text-xs text-muted-foreground">{kindLabel(row.kind)}</span>
                      </Table.Cell>
                      <Table.Cell class="max-w-xl">
                        <code class="block truncate font-mono text-xs" title={row.command}>{row.command}</code>
                        {#if row.cwd}<span class="block truncate text-xs text-muted-foreground">{row.cwd}</span>{/if}
                      </Table.Cell>
                    </Table.Row>
                  {/each}
                </Table.Body>
              {:else if tab === 'sessions' && sessions}
                <Table.Header>
                  <Table.Row>
                    <Table.Head>{t('libreworkspace.protokoll.col.time')}</Table.Head>
                    <Table.Head>{t('libreworkspace.protokoll.col.user')}</Table.Head>
                    <Table.Head>{t('libreworkspace.protokoll.col.command')}</Table.Head>
                    <Table.Head class="text-right">{t('libreworkspace.protokoll.col.replay')}</Table.Head>
                  </Table.Row>
                </Table.Header>
                <Table.Body>
                  {#each sessions as row (row.id)}
                    <Table.Row>
                      <Table.Cell class="whitespace-nowrap tabular-nums">{when(row.time)}</Table.Cell>
                      <Table.Cell class="whitespace-nowrap"><span class="font-medium">{row.user}</span> <span class="text-xs text-muted-foreground">→ {row.as}</span></Table.Cell>
                      <Table.Cell class="max-w-xl"><code class="block truncate font-mono text-xs">{row.command}</code></Table.Cell>
                      <Table.Cell class="text-right">
                        <Button variant="outline" size="sm" onclick={() => show(row)}>{t('libreworkspace.protokoll.show')}</Button>
                      </Table.Cell>
                    </Table.Row>
                  {/each}
                </Table.Body>
              {/if}
            </Table.Root>
          </div>
          {#if truncated}<p class="text-xs text-muted-foreground">{t('libreworkspace.protokoll.truncated')}</p>{/if}
        </div>
      {/if}
    </Tabs.Root>
  </div>
</PageShell>

<Sheet.Root bind:open>
  <Sheet.Content side="right" class="gap-0 data-[side=right]:w-full data-[side=right]:sm:max-w-3xl" onOpenAutoFocus={(event) => event.preventDefault()}>
    <Sheet.Header class="border-b">
      <Sheet.Title class="truncate pr-8">{replayOf ? `${replayOf.user} → ${replayOf.as} · ${when(replayOf.time)}` : ''}</Sheet.Title>
      <Sheet.Description class="flex items-center gap-1.5">
        <span class="truncate font-mono text-xs">{replayOf?.command ?? ''}</span>
        <InfoHint text={t('libreworkspace.protokoll.replayHint')} />
      </Sheet.Description>
    </Sheet.Header>
    <div class="min-h-0 flex-1 overflow-y-auto p-4">
      {#if !replay}
        <Skeleton class="h-64 w-full" />
      {:else}
        {#if replay.truncated}<p class="pb-2 text-xs text-muted-foreground">{t('libreworkspace.protokoll.replayTruncated')}</p>{/if}
        <pre class="rounded-md border bg-muted/40 p-3 font-mono text-xs whitespace-pre-wrap break-all">{replay.text}</pre>
      {/if}
    </div>
  </Sheet.Content>
</Sheet.Root>
