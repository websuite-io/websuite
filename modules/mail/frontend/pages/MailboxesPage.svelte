<script lang="ts">
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { Mailbox as MailboxIcon, Pencil, Plus, RefreshCw, ShieldCheck, Trash2 } from '@lucide/svelte';
  import { currentUser, requireUser } from '#core/auth/auth.ts';
  import { testConnection } from '#core/api/connections.ts';
  import Hint from '#core/design/Hint.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
  import PageShell from '#core/shell/PageShell.svelte';
  import { language, t } from '#core/i18n/i18n.svelte.ts';
  import { deleteMailbox, fetchNow, type Mailbox } from '../api';
  import MailboxDialog from '../components/MailboxDialog.svelte';
  import { mailboxes } from '../lib/mailboxes.svelte';

  /** Postfächer verwalten (Administratoren): anlegen, prüfen, abrufen, ändern, entfernen. */
  let editing = $state<Mailbox | null>(null);
  let dialog = $state(false);
  let busy = $state('');

  onMount(async () => {
    if (!(await requireUser())) return;
    await mailboxes.reload();
  });

  function edit(box: Mailbox | null) {
    editing = box;
    dialog = true;
  }

  async function check(box: Mailbox) {
    if (!box.connection_id) return;
    busy = `check-${box.id}`;
    try {
      const result = await testConnection(box.connection_id);
      if (result.ok) toast.success(result.detail || t('mail.mailboxes.checkOk'));
      else toast.error(result.detail || t('mail.mailboxes.checkFailed'));
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      busy = '';
    }
  }

  async function fetchBox(box: Mailbox) {
    busy = `fetch-${box.id}`;
    try {
      const result = await fetchNow(box.id);
      if (result.ok) toast.success(t(result.new === 1 ? 'mail.mailboxes.fetched.one' : 'mail.mailboxes.fetched', { count: result.new }));
      else toast.error(result.detail);
      await mailboxes.reload();
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      busy = '';
    }
  }

  async function remove(box: Mailbox) {
    const ok = await confirmAction({
      title: t('mail.mailboxes.deleteTitle'),
      description: t('mail.mailboxes.deleteText', { name: box.label }),
      confirmLabel: t('mail.mailboxes.delete'),
      destructive: true
    });
    if (!ok) return;
    try {
      await deleteMailbox(box.id);
      toast.success(t('mail.mailboxes.deleted'));
      await mailboxes.reload();
    } catch (e) {
      toast.error((e as Error).message);
    }
  }

  function status(box: Mailbox): { text: string; color: string } {
    if (!box.active) return { text: t('mail.mailboxes.off'), color: 'bg-muted-foreground/40' };
    if (box.last_fetch_ok === null || box.last_fetch_ok === undefined) return { text: t('mail.mailboxes.never'), color: 'bg-muted-foreground/40' };
    const at = box.last_fetch_at ? new Date(box.last_fetch_at).toLocaleString(language.locale) : '';
    return box.last_fetch_ok
      ? { text: t('mail.mailboxes.lastOk', { at }), color: 'bg-success' }
      : { text: t('mail.mailboxes.lastFailed', { at, detail: box.last_error ?? '' }), color: 'bg-destructive' };
  }
</script>

<svelte:head><title>{t('mail.mailboxes.title')} · {t('mail.title')}</title></svelte:head>

<PageShell>
  <div class="space-y-8">
    <div class="flex flex-wrap items-center justify-between gap-2">
      <h1 class="text-2xl font-bold tracking-tight">{t('mail.mailboxes.title')}</h1>
      {#if $currentUser?.is_staff}
        <Button onclick={() => edit(null)}><Plus size={16} class="mr-1" />{t('mail.mailboxes.add')}</Button>
      {/if}
    </div>
    {#if !$currentUser?.is_staff}
      <p class="text-sm text-muted-foreground">{t('mail.mailboxes.adminOnly')}</p>
    {:else if !mailboxes.loaded}
      <Skeleton class="h-32 w-full" />
    {:else if !mailboxes.list.length}
      <div class="flex items-center gap-3 rounded-lg border border-dashed bg-card p-4 text-sm text-muted-foreground sm:p-5">
        <MailboxIcon class="size-5 shrink-0" />{t('mail.mailboxes.empty')}
      </div>
    {:else}
      <ul class="divide-y rounded-lg border bg-card">
        {#each mailboxes.list as box (box.id)}
          {@const state = status(box)}
          <li class="flex flex-wrap items-center gap-3 p-4 sm:px-5">
            <Hint text={state.text}><span class="inline-block size-2 shrink-0 rounded-full {state.color}" role="img" aria-label={state.text}></span></Hint>
            <div class="min-w-0 flex-1 space-y-0.5">
              <p class="truncate text-sm font-medium">{box.label}</p>
              <p class="truncate text-xs text-muted-foreground">
                {box.address || box.connection}
                · {box.all_companies ? t('mail.mailboxes.forAll') : box.company_name}
                · {box.groups?.includes('*') ? t('mail.mailboxes.everyone') : (box.groups ?? []).join(', ') || t('mail.mailboxes.adminsOnly')}
                · {t(box.messages === 1 ? 'mail.mailboxes.count.one' : 'mail.mailboxes.count', { count: box.messages ?? 0 })}
              </p>
            </div>
            <div class="flex gap-2">
              <Hint text={t('mail.mailboxes.check')}>
                <Button size="icon" variant="ghost" aria-label={t('mail.mailboxes.check')} disabled={busy === `check-${box.id}`} onclick={() => check(box)}><ShieldCheck size={16} /></Button>
              </Hint>
              <Hint text={t('mail.mailboxes.fetch')}>
                <Button size="icon" variant="ghost" aria-label={t('mail.mailboxes.fetch')} disabled={busy === `fetch-${box.id}`} onclick={() => fetchBox(box)}><RefreshCw size={16} /></Button>
              </Hint>
              <Hint text={t('mail.mailboxes.edit')}>
                <Button size="icon" variant="ghost" aria-label={t('mail.mailboxes.edit')} onclick={() => edit(box)}><Pencil size={16} /></Button>
              </Hint>
              <Hint text={t('mail.mailboxes.delete')}>
                <Button size="icon" variant="ghost" aria-label={t('mail.mailboxes.delete')} onclick={() => remove(box)}><Trash2 size={16} /></Button>
              </Hint>
            </div>
          </li>
        {/each}
      </ul>
    {/if}
  </div>
</PageShell>

<MailboxDialog bind:open={dialog} mailbox={editing} onsaved={() => mailboxes.reload()} />
