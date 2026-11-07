<script lang="ts">
  import { onDestroy, onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { ArchiveRestore, ChevronRight, Download, File, Folder, Link2, LockKeyhole, Play, Search, X } from '@lucide/svelte';
  import ReauthDialog from '#core/auth/ReauthDialog.svelte';
  import Hint from '#core/design/Hint.svelte';
  import * as Attachment from '#core/design/ui/attachment/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from '#core/design/ui/dialog/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import * as Select from '#core/design/ui/select/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import {
    archiveLabel,
    BackupError,
    browse,
    fileUrl,
    formatSize,
    loadArchives,
    loadLog,
    loadOverview,
    restore,
    restoreStatus,
    search,
    startBackup,
    type AccessEntry,
    type BackupArchive,
    type BackupEntry,
    type BackupOverview
  } from '../lib/backups';

  /**
   * Die Sicherung von Libre Workspace: wie es um sie steht, und was darin ist.
   * Nur für Administratoren (das Modul Server ist es ohnehin); wer hineinsieht,
   * meldet sich vorher noch einmal an. Jeder Zugriff steht im Protokoll.
   */

  let overview = $state<BackupOverview | null>(null);
  let loadError = $state('');
  let archives = $state<BackupArchive[]>([]);
  let archive = $state('');
  let path = $state('');
  let entries = $state<BackupEntry[]>([]);
  let query = $state('');
  let hits = $state<BackupEntry[] | null>(null);
  let complete = $state(true);
  let busy = $state(false);
  let reauth = $state<null | (() => Promise<void>)>(null);
  let restoring = $state<BackupEntry | null>(null);
  let log = $state<AccessEntry[]>([]);
  let timer: ReturnType<typeof setInterval> | null = null;

  const crumbs = $derived(path ? path.split('/') : []);
  const shown = $derived(hits ?? entries);

  function message(e: unknown): string {
    if (e instanceof BackupError && e.code && t(`libreworkspace.backups.error.${e.code}`) !== `libreworkspace.backups.error.${e.code}`)
      return t(`libreworkspace.backups.error.${e.code}`);
    return e instanceof Error ? e.message : String(e);
  }

  /**
   * Fragt der Server nach frischer Anmeldung, zeigt `apiFetch` den Dialog und versucht es noch
   * einmal (`core/frontend/auth/reauthPrompt`). Kommt `reauth_required` trotzdem hier an, hat man
   * abgebrochen - dann still.
   */
  async function guarded(action: () => Promise<void>) {
    try {
      await action();
    } catch (e) {
      if (!(e instanceof BackupError && e.code === 'reauth_required')) toast.error(message(e));
    }
  }

  async function refresh() {
    try {
      overview = await loadOverview();
      log = await loadLog();
    } catch (e) {
      loadError = message(e);
    }
  }

  onMount(async () => {
    await refresh();
    if (!overview?.configured) return;
    try {
      archives = await loadArchives();
    } catch (e) {
      toast.error(message(e));
    }
  });

  onDestroy(() => timer && clearInterval(timer));

  async function open(name: string, folder = '') {
    busy = true;
    try {
      await guarded(async () => {
        const listing = await browse(name, folder);
        archive = name;
        path = listing.path;
        entries = listing.entries;
        hits = null;
        log = await loadLog();
      });
    } finally {
      busy = false;
    }
  }

  async function find(event: SubmitEvent) {
    event.preventDefault();
    if (!archive || query.trim().length < 2) return;
    busy = true;
    try {
      await guarded(async () => {
        const result = await search(archive, query.trim());
        hits = result.hits;
        complete = result.complete;
      });
    } finally {
      busy = false;
    }
  }

  async function runNow() {
    try {
      await startBackup();
      toast.success(t('libreworkspace.backups.started'));
      await refresh();
    } catch (e) {
      toast.error(message(e));
    }
  }

  async function confirmRestore() {
    const entry = restoring;
    restoring = null;
    if (!entry) return;
    await guarded(async () => {
      const job = await restore(archive, entry.path);
      toast.info(t('libreworkspace.backups.restoring', { name: entry.name }));
      timer = setInterval(async () => {
        try {
          const status = await restoreStatus(job.id);
          if (status.state === 'running') return;
          if (timer) clearInterval(timer);
          timer = null;
          if (status.state === 'done') toast.success(t('libreworkspace.backups.restored', { target: status.target }));
          else toast.error(t('libreworkspace.backups.restoreFailed'), { description: status.error });
        } catch (e) {
          if (timer) clearInterval(timer);
          timer = null;
          toast.error(message(e));
        }
      }, 2000);
      log = await loadLog();
    });
  }

  function download(entry: BackupEntry) {
    // Ein normaler Link: der Browser lädt selbst, auch sehr große Dateien. Fehlt die frische
    // Anmeldung, kommt erst der Dialog (die Übersicht weiß, wie lange sie noch gilt).
    if (overview && overview.fresh_until * 1000 < Date.now()) {
      reauth = async () => {
        await refresh();
        download(entry);
      };
      return;
    }
    window.location.href = fileUrl(archive, entry.path);
    setTimeout(async () => (log = await loadLog()), 1500);
  }

  function when(iso: string): string {
    return iso ? new Date(iso).toLocaleString() : '';
  }
</script>

{#if loadError}
  <p class="text-sm text-destructive">{loadError}</p>
{:else if overview && !overview.configured}
  <div class="rounded-lg border border-dashed bg-card p-8 text-center text-sm text-muted-foreground">
    {t('libreworkspace.backups.notConfigured')}
  </div>
{:else if overview}
  <div class="space-y-8">
    <section class="space-y-3">
      <div class="flex items-center justify-between gap-2">
        <h2 class="text-lg font-semibold tracking-tight">{t('libreworkspace.backups.state')}</h2>
        <Button size="sm" onclick={runNow} disabled={overview.running || !overview.enabled}>
          <Play />{overview.running ? t('libreworkspace.backups.running') : t('libreworkspace.backups.runNow')}
        </Button>
      </div>
      <div class="space-y-4 rounded-lg border bg-card p-4 sm:p-5">
        <dl class="grid grid-cols-2 gap-3 text-sm sm:grid-cols-4">
          <div class="space-y-0.5">
            <dt class="text-xs text-muted-foreground">{t('libreworkspace.backups.target')}</dt>
            <dd class="truncate">{overview.target}</dd>
          </div>
          <div class="space-y-0.5">
            <dt class="text-xs text-muted-foreground">{t('libreworkspace.backups.time')}</dt>
            <dd>{overview.enabled ? overview.time || '–' : t('libreworkspace.backups.disabled')}</dd>
          </div>
          <div class="space-y-0.5">
            <dt class="text-xs text-muted-foreground">{t('libreworkspace.backups.encryption')}</dt>
            <dd>{overview.encrypted ? t('libreworkspace.backups.encrypted') : t('libreworkspace.backups.notEncrypted')}</dd>
          </div>
          <div class="space-y-0.5">
            <dt class="text-xs text-muted-foreground">{t('libreworkspace.backups.last')}</dt>
            <dd>{overview.runs[0] ? archiveLabel(overview.runs[0].date).date : '–'}</dd>
          </div>
        </dl>
        {#if overview.runs.length}
          <ul class="flex flex-wrap gap-1.5" aria-label={t('libreworkspace.backups.runs')}>
            {#each overview.runs as run (run.date)}
              <li>
                <Hint text={run.status === 'success' ? t('libreworkspace.backups.ok') : `${t(run.status === 'warning' ? 'libreworkspace.backups.warning' : 'libreworkspace.backups.failed')}: ${run.errors.join(' · ')}`}>
                  <span class="inline-flex items-center gap-1.5 rounded-md border bg-muted/40 px-2 py-1 text-xs">
                    <span class="size-2 rounded-full {run.status === 'success' ? 'bg-success' : run.status === 'warning' ? 'bg-warning' : 'bg-destructive'}" aria-hidden="true"></span>
                    {archiveLabel(run.date).date.slice(0, 6)}
                  </span>
                </Hint>
              </li>
            {/each}
          </ul>
        {/if}
      </div>
    </section>

    <section class="space-y-3">
      <h2 class="text-lg font-semibold tracking-tight">{t('libreworkspace.backups.files')}</h2>
      <div class="space-y-4 rounded-lg border bg-card p-4 sm:p-5">
        <div class="flex flex-col gap-2 sm:flex-row">
          <Select.Root type="single" value={archive} onValueChange={(value) => value && open(value)}>
            <Select.Trigger class="w-full sm:w-64" aria-label={t('libreworkspace.backups.archive')}>
              {#if archive}{archiveLabel(archive).date} · {archiveLabel(archive).part}{:else}{t('libreworkspace.backups.chooseArchive')}{/if}
            </Select.Trigger>
            <Select.Content>
              {#each archives as item (item.name)}
                <Select.Item value={item.name}>{archiveLabel(item.name).date} · {archiveLabel(item.name).part}</Select.Item>
              {/each}
            </Select.Content>
          </Select.Root>
          <form class="flex flex-1 gap-2" onsubmit={find}>
            <Input bind:value={query} placeholder={t('libreworkspace.backups.searchPlaceholder')} disabled={!archive}
                   aria-label={t('libreworkspace.backups.search')} />
            <Hint text={t('libreworkspace.backups.search')}>
              <Button type="submit" variant="ghost" size="icon" disabled={!archive || busy || query.trim().length < 2}
                      aria-label={t('libreworkspace.backups.search')}><Search /></Button>
            </Hint>
          </form>
        </div>

        {#if !archive}
          <p class="flex items-center gap-2 text-sm text-muted-foreground">
            <LockKeyhole class="size-4" />{t('libreworkspace.backups.chooseHint')}
          </p>
        {:else}
          <nav class="flex flex-wrap items-center gap-1 text-sm" aria-label={t('libreworkspace.backups.where')}>
            {#if hits}
              <span class="text-muted-foreground">{t('libreworkspace.backups.hits', { count: hits.length, query })}</span>
              <Hint text={t('libreworkspace.backups.clearSearch')}>
                <Button variant="ghost" size="icon" class="size-7" onclick={() => (hits = null)}
                        aria-label={t('libreworkspace.backups.clearSearch')}><X /></Button>
              </Hint>
            {:else}
              <button class="hover:underline" onclick={() => open(archive, '')}>{archiveLabel(archive).date}</button>
              {#each crumbs as crumb, i (i)}
                <ChevronRight class="size-3.5 text-muted-foreground" />
                <button class="hover:underline" onclick={() => open(archive, crumbs.slice(0, i + 1).join('/'))}>{crumb}</button>
              {/each}
            {/if}
          </nav>
          {#if hits && !complete}
            <p class="text-xs text-muted-foreground">{t('libreworkspace.backups.incomplete')}</p>
          {/if}

          {#if shown.length === 0}
            <p class="text-sm text-muted-foreground">{busy ? t('libreworkspace.backups.loading') : t('libreworkspace.backups.empty')}</p>
          {:else}
            <div class="space-y-1.5">
              {#each shown as entry (entry.path)}
                <Attachment.Root size="sm" class="w-full">
                  <Attachment.Media variant="icon">
                    {#if entry.type === 'dir'}<Folder />{:else if entry.type === 'link'}<Link2 />{:else}<File />{/if}
                  </Attachment.Media>
                  <Attachment.Content class="min-w-0 flex-1">
                    <Attachment.Title class="truncate">{hits ? entry.path : entry.name}</Attachment.Title>
                    <Attachment.Description>
                      {[formatSize(entry.size), entry.mtime ? when(entry.mtime) : ''].filter(Boolean).join(' · ')}
                    </Attachment.Description>
                  </Attachment.Content>
                  {#if entry.type === 'dir'}
                    <Attachment.Trigger aria-label={t('libreworkspace.backups.openFolder', { name: entry.name })}>
                      {#snippet child({ props })}
                        <button {...props} onclick={() => open(archive, entry.path)}></button>
                      {/snippet}
                    </Attachment.Trigger>
                  {/if}
                  {#if entry.type !== 'link'}
                    <Attachment.Actions class="relative z-10">
                      <Attachment.Action onclick={() => download(entry)}
                                         aria-label={t('libreworkspace.backups.download', { name: entry.name })}>
                        <Download />
                      </Attachment.Action>
                      <Attachment.Action onclick={() => (restoring = entry)}
                                         aria-label={t('libreworkspace.backups.restore', { name: entry.name })}>
                        <ArchiveRestore />
                      </Attachment.Action>
                    </Attachment.Actions>
                  {/if}
                </Attachment.Root>
              {/each}
            </div>
          {/if}
        {/if}
      </div>
    </section>

    {#if log.length}
      <section class="space-y-3">
        <h2 class="text-lg font-semibold tracking-tight">{t('libreworkspace.backups.log')}</h2>
        <ul class="divide-y rounded-lg border bg-card text-sm">
          {#each log.slice(0, 20) as item, i (i)}
            <li class="flex flex-wrap items-baseline gap-x-2 px-4 py-2 sm:px-5">
              <span class="text-xs text-muted-foreground">{when(item.at)}</span>
              <span class="font-medium">{item.user}</span>
              <span>{t(`libreworkspace.backups.action.${item.action}`)}</span>
              <span class="min-w-0 truncate text-muted-foreground">
                {[item.archive && archiveLabel(item.archive).date, item.path, item.detail].filter(Boolean).join(' · ')}
              </span>
            </li>
          {/each}
        </ul>
      </section>
    {/if}
  </div>
{/if}

{#if reauth}
  <ReauthDialog
    onCancel={() => (reauth = null)}
    onDone={async () => {
      const again = reauth;
      reauth = null;
      await refresh();
      if (again) await guarded(again);
    }}
  />
{/if}

{#if restoring}
  <Dialog open onOpenChange={(open) => !open && (restoring = null)}>
    <DialogContent class="sm:max-w-md">
      <DialogHeader>
        <DialogTitle>{t('libreworkspace.backups.restoreTitle', { name: restoring.name })}</DialogTitle>
      </DialogHeader>
      <p class="text-sm text-muted-foreground">{t('libreworkspace.backups.restoreText', { path: `/${restoring.path}` })}</p>
      <DialogFooter>
        <Button variant="ghost" onclick={() => (restoring = null)}>{t('common.cancel')}</Button>
        <Button onclick={confirmRestore}><ArchiveRestore />{t('libreworkspace.backups.restoreConfirm')}</Button>
      </DialogFooter>
    </DialogContent>
  </Dialog>
{/if}
