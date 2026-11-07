<script lang="ts">
  import { onMount } from 'svelte';
  import { requireUser } from '#core/auth/auth.ts';
  import PageShell from '#core/shell/PageShell.svelte';
  import Hint from '#core/design/Hint.svelte';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { Badge } from '#core/design/ui/badge/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import * as Sheet from '#core/design/ui/sheet/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
  import { t, language } from '#core/i18n/i18n.svelte.ts';
  import { ChevronRight, Lock, LockOpen, Mail, Plus, Trash2 } from '@lucide/svelte';
  import { toast } from 'svelte-sonner';
  import RightsFields from '../components/RightsFields.svelte';
  import {
    createPortalAccess,
    deletePortalAccess,
    loadPortalAccesses,
    reinvitePortalAccess,
    updatePortalAccess,
    type PortalAccessList
  } from '../lib/api';
  import { capped, covers, defaultRights } from '../lib/rights';
  import { rightsLine } from '../lib/rightsText';
  import type { PortalAccessEntry, PortalRights } from '../types';

  /**
   * Zugänge der eigenen Organisation (Kunden-Portal 0.5) - für Portal-Admins und Zugänge mit
   * „Zugänge verwalten“. Der Eintrag in der Seitenleiste steht nur für sie (`PortalLayout`); der
   * Server lehnt alle anderen ohnehin ab.
   */

  let data = $state<PortalAccessList | null>(null);
  let failed = $state('');
  let open = $state(false);
  /** Der Zugang im Sheet - `null`: ein neuer. */
  let editing = $state<PortalAccessEntry | null>(null);
  let draft = $state({ first_name: '', last_name: '', email: '' });
  let rights = $state<PortalRights>(defaultRights());
  let saving = $state(false);
  let error = $state('');

  const me = $derived(data?.me ?? null);
  const isSelf = $derived(editing !== null && editing.id === me?.id);
  /** Ein Zugang, der mehr darf als man selbst (oder ein Admin, wenn man keiner ist), lässt sich nur ansehen. */
  const locked = $derived(editing !== null && !!me && !covers(me.rights, editing.rights));

  onMount(async () => {
    if (!(await requireUser())) return;
    await reload();
  });

  async function reload() {
    try {
      data = await loadPortalAccesses();
      failed = '';
    } catch (e) {
      failed = (e as Error).message;
    }
  }

  function openNew() {
    editing = null;
    draft = { first_name: '', last_name: '', email: '' };
    rights = capped(defaultRights(), me?.rights ?? null);
    error = '';
    open = true;
  }

  function openEdit(entry: PortalAccessEntry) {
    editing = entry;
    draft = { first_name: entry.first_name, last_name: entry.last_name, email: entry.email };
    rights = structuredClone($state.snapshot(entry.rights));
    error = '';
    open = true;
  }

  async function submit(event: SubmitEvent) {
    event.preventDefault();
    saving = true;
    error = '';
    try {
      if (editing) {
        await updatePortalAccess(editing.id, $state.snapshot(rights));
        toast.success(t('kundenportal.access.saved'));
      } else {
        const result = await createPortalAccess({ ...draft, ...$state.snapshot(rights) });
        toast.success(result.invited ? t('kundenportal.access.created', { email: result.account.email }) : t('kundenportal.access.createdNoMail'));
      }
      open = false;
      await reload();
    } catch (e) {
      error = (e as Error).message;
    } finally {
      saving = false;
    }
  }

  async function toggleLock(entry: PortalAccessEntry) {
    try {
      await updatePortalAccess(entry.id, { active: !entry.active });
      toast.success(entry.active ? t('kundenportal.access.lockedDone') : t('kundenportal.access.unlockedDone'));
      open = false;
      await reload();
    } catch (e) {
      toast.error((e as Error).message);
    }
  }

  /** Ein neuer Anmeldelink per Mail an die Person (Stufe 2) - frisch angemeldet; man sieht ihn nie. */
  async function reinvite(entry: PortalAccessEntry) {
    try {
      await reinvitePortalAccess(entry.id);
      toast.success(t('kundenportal.access.reinvited', { email: entry.email }));
    } catch (e) {
      toast.error((e as Error).message);
    }
  }

  async function remove(entry: PortalAccessEntry) {
    const ok = await confirmAction({
      title: t('kundenportal.access.deleteTitle', { name: name(entry) }),
      description: t('kundenportal.access.deleteDescription'),
      confirmLabel: t('kundenportal.access.delete'),
      destructive: true
    });
    if (!ok) return;
    try {
      await deletePortalAccess(entry.id);
      toast.success(t('kundenportal.access.deleted'));
      open = false;
      await reload();
    } catch (e) {
      toast.error((e as Error).message);
    }
  }

  const name = (entry: PortalAccessEntry) => [entry.first_name, entry.last_name].filter(Boolean).join(' ') || entry.email;
  const login = (entry: PortalAccessEntry) =>
    entry.last_login
      ? t('kundenportal.access.lastLogin', { date: new Date(entry.last_login).toLocaleDateString(language.locale) })
      : t('kundenportal.access.neverSignedIn');
</script>

<PageShell>
  <div class="space-y-8">
    <div class="flex flex-wrap items-center justify-between gap-3">
      <h1 class="text-2xl font-bold tracking-tight">{t('kundenportal.access.title')}</h1>
      {#if data}<Button onclick={openNew}><Plus size={16} class="mr-1" />{t('kundenportal.access.create')}</Button>{/if}
    </div>

    {#if failed}
      <p class="text-sm text-destructive">{t('kundenportal.portal.notLoaded', { error: failed })}</p>
    {:else if !data}
      <div class="space-y-2"><Skeleton class="h-16 w-full" /><Skeleton class="h-16 w-full" /></div>
    {:else}
      <ul class="divide-y overflow-hidden rounded-lg border bg-card">
        {#each data.accounts as entry (entry.id)}
          {@const state = entry.active ? t('kundenportal.accounts.active') : t('kundenportal.accounts.locked')}
          <li>
            <button type="button" class="flex w-full items-center gap-3 p-4 text-left transition-colors hover:bg-muted/40" onclick={() => openEdit(entry)}>
              <Hint text={state}>
                <span class="size-2 shrink-0 rounded-full {entry.active ? 'bg-success' : 'bg-muted-foreground/40'}" role="img" aria-label={state}></span>
              </Hint>
              <div class="min-w-0 flex-1">
                <div class="flex items-center gap-2 font-medium">
                  <span class="truncate">{name(entry)}</span>
                  {#if entry.id === data.me.id}<Badge variant="secondary">{t('kundenportal.access.you')}</Badge>{/if}
                </div>
                <div class="mt-1 truncate text-xs text-muted-foreground">{entry.email}</div>
                <div class="mt-1 text-xs text-muted-foreground">{rightsLine(entry.rights, data.projects)} · {login(entry)}</div>
              </div>
              <ChevronRight size={16} class="shrink-0 text-muted-foreground" />
            </button>
          </li>
        {/each}
      </ul>
      {#if data.accounts.length <= 1}
        <div class="rounded-lg border border-dashed bg-card p-4 text-sm text-muted-foreground sm:p-5">{t('kundenportal.access.empty')}</div>
      {/if}
    {/if}
  </div>
</PageShell>

<Sheet.Root bind:open>
  <Sheet.Content side="right" class="w-full overflow-y-auto sm:max-w-md">
    <Sheet.Header>
      <Sheet.Title>{editing ? name(editing) : t('kundenportal.access.create')}</Sheet.Title>
      {#if editing}<Sheet.Description>{editing.email}</Sheet.Description>{/if}
    </Sheet.Header>
    <form class="space-y-4 px-4 pb-6" onsubmit={submit}>
      {#if !editing}
        <div class="grid gap-4 sm:grid-cols-2">
          <div class="space-y-1.5">
            <Label for="pz-first">{t('kundenportal.accounts.firstName')}</Label>
            <Input id="pz-first" bind:value={draft.first_name} autocomplete="off" />
          </div>
          <div class="space-y-1.5">
            <Label for="pz-last">{t('kundenportal.accounts.lastName')}</Label>
            <Input id="pz-last" bind:value={draft.last_name} autocomplete="off" />
          </div>
        </div>
        <div class="space-y-1.5">
          <div class="flex items-center gap-1.5">
            <Label for="pz-email">{t('kundenportal.accounts.email')}</Label>
            <InfoHint text={t('kundenportal.access.emailHint')} />
          </div>
          <Input id="pz-email" type="email" bind:value={draft.email} required autocomplete="off" />
        </div>
      {/if}
      {#if data}
        <RightsFields
          bind:rights
          projects={data.projects}
          limit={me?.rights ?? null}
          showAdmin={!!me?.rights.admin}
          disabled={locked || (isSelf && !me?.rights.admin)}
          idPrefix="pz"
        />
      {/if}
      {#if error}<p class="text-sm text-destructive">{error}</p>{/if}
      <div class="flex flex-wrap items-center gap-2">
        {#if !locked}
          <Button type="submit" disabled={saving || (!editing && !draft.email.trim())}>
            {editing ? t('kundenportal.access.save') : t('kundenportal.access.create')}
          </Button>
        {/if}
        <!-- Beim Bearbeiten schließt das X; so passen Sperren und Löschen auch am Handy in die Zeile. -->
        {#if !editing || isSelf || locked}<Button type="button" variant="ghost" onclick={() => (open = false)}>{t('common.cancel')}</Button>{/if}
        {#if editing && !isSelf && !locked}
          {@const entry = editing}
          <div class="ml-auto flex gap-1">
            {#if entry.active && entry.email && data?.mail_ready}
              <Hint text={t('kundenportal.access.reinvite')}>
                <Button type="button" size="icon" variant="ghost" onclick={() => reinvite(entry)} aria-label={t('kundenportal.access.reinvite')}><Mail size={14} /></Button>
              </Hint>
            {/if}
            <Hint text={entry.active ? t('kundenportal.access.lock') : t('kundenportal.access.unlock')}>
              <Button type="button" size="icon" variant="ghost" onclick={() => toggleLock(entry)} aria-label={entry.active ? t('kundenportal.access.lock') : t('kundenportal.access.unlock')}>
                {#if entry.active}<Lock size={14} />{:else}<LockOpen size={14} />{/if}
              </Button>
            </Hint>
            <Hint text={t('kundenportal.access.delete')}>
              <Button type="button" size="icon" variant="ghost" onclick={() => remove(entry)} aria-label={t('kundenportal.access.delete')}><Trash2 size={14} /></Button>
            </Hint>
          </div>
        {/if}
      </div>
    </form>
  </Sheet.Content>
</Sheet.Root>
