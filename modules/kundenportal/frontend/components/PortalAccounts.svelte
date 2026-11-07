<script lang="ts">
  import { currentUser } from '#core/auth/auth.ts';
  import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
  import Hint from '#core/design/Hint.svelte';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Card, CardContent, CardHeader, CardTitle } from '#core/design/ui/card/index.ts';
  import * as Dialog from '#core/design/ui/dialog/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import * as Sheet from '#core/design/ui/sheet/index.ts';
  import { t, language } from '#core/i18n/i18n.svelte.ts';
  import { Switch } from '#core/design/ui/switch/index.ts';
  import { KeyRound, Link, Link2, Lock, LockOpen, Mail, Plus, ShieldCheck, ShieldOff, Trash2, X } from '@lucide/svelte';
  import { toast } from 'svelte-sonner';
  import CompanyField from '#core/shell/CompanyField.svelte';
  import { companies } from '#core/shell/companies.svelte.ts';
  import {
    createAccount,
    createInvitation,
    deleteAccount,
    invite,
    loadAccounts,
    newLink,
    resetPassword,
    resetTwoFactor,
    revokeInvitation,
    setActive,
    setRights
  } from '../lib/api';
  import { defaultRights } from '../lib/rights';
  import { rightsLine } from '../lib/rightsText';
  import type { PortalAccount, PortalInvitation, PortalInvitee, PortalProjectChoice, PortalRights, PortalState } from '../types';
  import RightsFields from './RightsFields.svelte';

  /**
   * Die Portal-Zugänge einer Organisation - ein Beitrag zur Seite der Organisation im CRM
   * (`contributions['crm.organization']`). Nur für Admins; alle anderen sehen nichts, und der
   * Server lehnt sie ohnehin ab.
   *
   * Je Unternehmen (Core 1.3.5, Stufe 4): die Liste zeigt die Zugänge der Unternehmen, die das Konto
   * sieht (bei mehreren mit Kurzzeichen); neue entstehen im gewählten, unter „Alle“ in dem, das man
   * beim Anlegen wählt. „Der Erste wird Portal-Admin“ gilt je Unternehmen.
   */
  let { organizationId }: { organizationId: string } = $props();

  let accounts = $state<PortalAccount[]>([]);
  /** Die Projekte, die man einem Zugang geben kann (0.5). */
  let projects = $state<PortalProjectChoice[]>([]);
  /** Der Zugang, dessen Rechte im Sheet stehen. */
  let rightsOf = $state<PortalAccount | null>(null);
  let rightsDraft = $state<PortalRights | null>(null);
  let rightsOpen = $state(false);
  let rightsError = $state('');
  /** Ist ein SMTP-Server eingestellt? Nur dann gibt es Einladungen per E-Mail. */
  let mailReady = $state(false);
  let inviting = $state(true);
  let creating = $state(false);
  let draft = $state({ username: '', email: '', first_name: '', last_name: '' });
  let saving = $state(false);
  let error = $state('');
  /** Rechte schon beim Anlegen (Stufe 2) - nur, wenn es schon einen Zugang gibt; der erste wird Portal-Admin. */
  let createRights = $state<PortalRights>(defaultRights());
  /** Anmeldelink, Passwort oder Einladungslink - genau einmal zu sehen (wenn das Kopieren nicht ging). */
  let shown = $state<{ username: string; value: string; kind: 'link' | 'password' | 'invite' } | null>(null);

  // --- Einladungslinks (Stufe 2) ---
  let invitations = $state<PortalInvitation[]>([]);
  /** Wen ein neuer Link vorschlägt: Ansprechpartner, sonst die Mail der Organisation. */
  let invitee = $state<PortalInvitee | null>(null);
  let portalState = $state<PortalState>('');
  let inviteOpen = $state(false);
  let inviteDraft = $state({ email: '', first_name: '', last_name: '', contact_id: '', send: false });
  let inviteWithRights = $state(false);
  let inviteRights = $state<PortalRights>(defaultRights());
  let inviteError = $state('');

  const admin = $derived(Boolean($currentUser?.is_staff));
  /** Unter „Alle“: in welchem Unternehmen neue Zugänge entstehen - leer: das gewählte. */
  let companyId = $state('');
  /** Das Unternehmen, in dem der Server gerade anlegt (aus `loadAccounts`). */
  let creatingIn = $state('');
  /** Zugänge im Unternehmen, in dem angelegt wird - davon hängt ab, ob der Neue Portal-Admin wird. */
  const sameCompany = $derived(accounts.filter((account) => !account.company_id || account.company_id === creatingIn));

  $effect(() => {
    companies.ensure();
  });

  $effect(() => {
    const id = organizationId;
    void companyId;
    if (admin) void reload(id);
  });

  async function reload(id = organizationId) {
    const result = await loadAccounts(id, companyId).catch(() => null);
    creatingIn = result?.company_id ?? '';
    accounts = result?.accounts ?? [];
    mailReady = result?.mail_ready ?? false;
    projects = result?.projects ?? [];
    invitations = result?.invitations ?? [];
    invitee = result?.invitee ?? null;
    portalState = result?.portal_state ?? '';
  }

  function openInvite() {
    inviteDraft = {
      email: invitee?.email ?? '',
      first_name: invitee?.first_name ?? '',
      last_name: invitee?.last_name ?? '',
      contact_id: invitee?.contact_id ?? '',
      send: false
    };
    inviteWithRights = false;
    inviteRights = defaultRights();
    inviteError = '';
    inviteOpen = true;
  }

  /** Den Link gleich in die Zwischenablage - geht das nicht, zeigt ihn der Dialog genau einmal. */
  async function copyToClipboard(value: string): Promise<boolean> {
    try {
      await navigator.clipboard.writeText(value);
      return true;
    } catch {
      return false;
    }
  }

  async function submitInvite(event: SubmitEvent) {
    event.preventDefault();
    saving = true;
    inviteError = '';
    try {
      const values = { ...$state.snapshot(inviteDraft), send: inviteDraft.send && mailReady && !!inviteDraft.email.trim() };
      const result = await createInvitation(
        organizationId,
        inviteWithRights ? { ...values, ...$state.snapshot(inviteRights) } : values,
        companyId
      );
      inviteOpen = false;
      const copied = await copyToClipboard(result.link);
      if (!copied) shown = { username: '', value: result.link, kind: 'invite' };
      if (values.send && !result.sent) toast.warning(t('kundenportal.invitations.notSent'));
      else if (copied)
        toast.success(
          result.sent ? t('kundenportal.invitations.copiedSent', { email: result.invitation.email }) : t('kundenportal.invitations.copied')
        );
      await reload();
    } catch (e) {
      inviteError = (e as Error).message;
    } finally {
      saving = false;
    }
  }

  async function revoke(invitation: PortalInvitation) {
    const ok = await confirmAction({
      title: t('kundenportal.invitations.revokeTitle'),
      description: t('kundenportal.invitations.revokeDescription'),
      confirmLabel: t('kundenportal.invitations.revoke'),
      destructive: true
    });
    if (ok)
      await act(async () => {
        await revokeInvitation(invitation.id);
        toast.success(t('kundenportal.invitations.revoked'));
      });
  }

  const stateLabel = $derived(
    portalState === 'registered'
      ? t('kundenportal.state.registered')
      : portalState === 'invited'
        ? t('kundenportal.state.invited')
        : t('kundenportal.state.none')
  );
  const stateDot = $derived(portalState === 'registered' ? 'bg-success' : portalState === 'invited' ? 'bg-warning' : 'bg-muted-foreground/40');
  const day = (iso: string) => new Date(iso).toLocaleDateString(language.locale);

  function openCreate() {
    draft = { username: '', email: '', first_name: '', last_name: '' };
    createRights = defaultRights();
    error = '';
    inviting = mailReady;
    creating = true;
  }

  async function submit(event: SubmitEvent) {
    event.preventDefault();
    saving = true;
    error = '';
    try {
      // Ohne Passwort angelegt (25.10.2026): der Kunde meldet sich über seinen Anmeldelink an.
      // Rechte gleich mit (Stufe 2) - ohne Zugang wird der erste ohnehin Portal-Admin.
      const result = await createAccount(
        organizationId,
        sameCompany.length ? { ...draft, ...$state.snapshot(createRights) } : { ...draft },
        companyId
      );
      creating = false;
      if (inviting && mailReady && result.account.email) {
        // Die Mail bringt einen neuen Link; der eben erzeugte gilt dann nicht mehr.
        await invite(result.account.id);
        toast.success(t('kundenportal.accounts.invited', { email: result.account.email }));
      } else {
        shown = { username: result.account.username, value: result.link, kind: 'link' };
      }
      await reload();
    } catch (e) {
      error = (e as Error).message;
    } finally {
      saving = false;
    }
  }

  async function act(action: () => Promise<unknown>) {
    try {
      await action();
      await reload();
    } catch (e) {
      toast.error((e as Error).message);
    }
  }

  const newPassword = (account: PortalAccount) =>
    act(async () => {
      const result = await resetPassword(account.id);
      shown = { username: account.username, value: result.password, kind: 'password' };
    });

  async function renewLink(account: PortalAccount) {
    if (account.link_active) {
      const ok = await confirmAction({
        title: t('kundenportal.accounts.link.renewTitle', { username: account.username }),
        description: t('kundenportal.accounts.link.renewDescription'),
        confirmLabel: t('kundenportal.accounts.link.renew')
      });
      if (!ok) return;
    }
    await act(async () => {
      const result = await newLink(account.id);
      shown = { username: account.username, value: result.link, kind: 'link' };
    });
  }

  /** Zweiter Faktor weg (Handy verloren) - die Sitzungen des Zugangs enden; frisch angemeldet. */
  async function resetSecondFactor(account: PortalAccount) {
    const ok = await confirmAction({
      title: t('kundenportal.accounts.twoFactor.resetTitle', { username: account.username }),
      description: t('kundenportal.accounts.twoFactor.resetDescription'),
      confirmLabel: t('kundenportal.accounts.twoFactor.reset')
    });
    if (!ok) return;
    await act(async () => {
      await resetTwoFactor(account.id);
      toast.success(t('kundenportal.accounts.twoFactor.wasReset'));
    });
  }

  async function remove(account: PortalAccount) {
    const ok = await confirmAction({
      title: t('kundenportal.accounts.delete.title', { username: account.username }),
      description: t('kundenportal.accounts.delete.description'),
      confirmLabel: t('common.delete'),
      destructive: true
    });
    if (ok) await act(async () => {
      await deleteAccount(account.id);
      toast.success(t('kundenportal.accounts.deleted'));
    });
  }

  function openRights(account: PortalAccount) {
    // Die Projekte zur Wahl kommen aus dem Unternehmen des Zugangs (Stufe 4).
    if (account.company_id && account.company_id !== creatingIn) companyId = account.company_id;
    rightsOf = account;
    rightsDraft = structuredClone($state.snapshot(account.rights));
    rightsError = '';
    rightsOpen = true;
  }

  async function saveRights(event: SubmitEvent) {
    event.preventDefault();
    if (!rightsOf || !rightsDraft) return;
    saving = true;
    rightsError = '';
    try {
      await setRights(rightsOf.id, $state.snapshot(rightsDraft));
      rightsOpen = false;
      toast.success(t('kundenportal.accounts.rightsSaved'));
      await reload();
    } catch (e) {
      rightsError = (e as Error).message;
    } finally {
      saving = false;
    }
  }

  async function copy() {
    if (!shown) return;
    const copied = await copyToClipboard(shown.value);
    toast.success(t(shown.kind === 'invite' && copied ? 'kundenportal.invitations.copied' : 'kundenportal.accounts.password.copied'));
  }

  const name = (a: PortalAccount) => [a.first_name, a.last_name].filter(Boolean).join(' ') || a.username;
  const login = (a: PortalAccount) =>
    a.last_login
      ? t('kundenportal.accounts.lastLogin', { date: new Date(a.last_login).toLocaleDateString(language.locale) })
      : t('kundenportal.accounts.neverSignedIn');
</script>

{#if admin}
  <Card>
    <CardHeader class="flex flex-row items-center justify-between">
      <CardTitle class="flex items-center gap-1.5">
        <!-- Stand im Portal (Stufe 2) - dasselbe wie die Spalte „Portal“ in der Liste. -->
        <Hint text={stateLabel}>
          <span class="inline-block size-2 shrink-0 rounded-full {stateDot}" role="img" aria-label={stateLabel}></span>
        </Hint>
        {t('kundenportal.accounts.title', { count: accounts.length })}<InfoHint text={t('kundenportal.accounts.hint')} />
      </CardTitle>
      <div class="flex gap-2">
        <Hint text={t('kundenportal.invitations.create')}>
          <Button size="sm" variant="ghost" onclick={openInvite} aria-label={t('kundenportal.invitations.create')}><Link size={14} /></Button>
        </Hint>
        <Hint text={t('kundenportal.accounts.create')}>
          <Button size="sm" variant="ghost" onclick={openCreate} aria-label={t('kundenportal.accounts.create')}><Plus size={14} /></Button>
        </Hint>
      </div>
    </CardHeader>
    <CardContent>
      {#if accounts.length === 0}
        <p class="text-sm text-muted-foreground">{t('kundenportal.accounts.none')}</p>
      {:else}
        <ul class="divide-y text-sm">
          {#each accounts as account (account.id)}
            {@const state = account.active ? t('kundenportal.accounts.active') : t('kundenportal.accounts.locked')}
            <li class="flex items-center justify-between gap-2 py-2">
              <div class="flex min-w-0 items-center gap-2">
                <Hint text={state}>
                  <span class="inline-block size-2 shrink-0 rounded-full {account.active ? 'bg-success' : 'bg-muted-foreground/40'}" role="img" aria-label={state}></span>
                </Hint>
                <!-- Ein Klick auf den Zugang öffnet seine Rechte (0.5) - ohne weiteren Knopf in der vollen Zeile. -->
                <button type="button" class="min-w-0 rounded-md text-left hover:underline focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none" onclick={() => openRights(account)} title={t('kundenportal.accounts.rights')}>
                  <div class="truncate font-medium">{name(account)}</div>
                  <div class="truncate text-xs text-muted-foreground">
                    {#if companies.several && account.company_id}<span class="font-mono">{companies.byId(account.company_id)?.short ?? ''}</span> · {/if}{account.username} · {login(account)}{#if !account.password_set} · {t('kundenportal.accounts.linkOnly')}{/if}{#if account.two_factor} · <ShieldCheck size={12} class="inline align-[-2px]" aria-hidden="true" /> {t('kundenportal.accounts.twoFactor.on')}{/if}
                  </div>
                  {#if account.rights}<div class="truncate text-xs text-muted-foreground">{rightsLine(account.rights, projects)}</div>{/if}
                </button>
              </div>
              <div class="flex shrink-0">
                {#if mailReady && account.email}
                  <Hint text={t('kundenportal.accounts.reinvite')}>
                    <Button
                      size="icon"
                      variant="ghost"
                      onclick={() => act(async () => {
                        await invite(account.id);
                        toast.success(t('kundenportal.accounts.invited', { email: account.email }));
                      })}
                      aria-label={t('kundenportal.accounts.reinvite')}><Mail size={14} /></Button
                    >
                  </Hint>
                {/if}
                {#if account.two_factor}
                  <Hint text={t('kundenportal.accounts.twoFactor.reset')}>
                    <Button size="icon" variant="ghost" onclick={() => resetSecondFactor(account)} aria-label={t('kundenportal.accounts.twoFactor.reset')}><ShieldOff size={14} /></Button>
                  </Hint>
                {/if}
                <Hint text={t('kundenportal.accounts.link.renew')}>
                  <Button size="icon" variant="ghost" onclick={() => renewLink(account)} aria-label={t('kundenportal.accounts.link.renew')}><Link2 size={14} /></Button>
                </Hint>
                <Hint text={t('kundenportal.accounts.password.reset')}>
                  <Button size="icon" variant="ghost" onclick={() => newPassword(account)} aria-label={t('kundenportal.accounts.password.reset')}><KeyRound size={14} /></Button>
                </Hint>
                {#if account.active}
                  <Hint text={t('kundenportal.accounts.lock')}>
                    <Button size="icon" variant="ghost" onclick={() => act(() => setActive(account.id, false))} aria-label={t('kundenportal.accounts.lock')}><Lock size={14} /></Button>
                  </Hint>
                {:else}
                  <Hint text={t('kundenportal.accounts.unlock')}>
                    <Button size="icon" variant="ghost" onclick={() => act(() => setActive(account.id, true))} aria-label={t('kundenportal.accounts.unlock')}><LockOpen size={14} /></Button>
                  </Hint>
                {/if}
                <Hint text={t('common.delete')}>
                  <Button size="icon" variant="ghost" onclick={() => remove(account)} aria-label={t('common.delete')}><Trash2 size={14} /></Button>
                </Hint>
              </div>
            </li>
          {/each}
        </ul>
      {/if}
      {#if invitations.length}
        <!-- Offene Einladungslinks (Stufe 2): wer, bis wann, von wem - widerrufen. -->
        <div class="mt-4 space-y-1.5">
          <div class="flex items-center gap-1 text-sm font-medium">
            {t('kundenportal.invitations.title')}<InfoHint text={t('kundenportal.invitations.hint')} />
          </div>
          <ul class="divide-y rounded-md border bg-muted/40 px-3 text-sm">
            {#each invitations as invitation (invitation.id)}
              <li class="flex items-center justify-between gap-2 py-2">
                <div class="min-w-0">
                  <div class="truncate">{invitation.email || t('kundenportal.invitations.noEmail')}</div>
                  <div class="truncate text-xs text-muted-foreground">
                    {[t('kundenportal.invitations.validUntil', { date: day(invitation.expires_at) }), invitation.created_by ? t('kundenportal.invitations.by', { name: invitation.created_by }) : ''].filter(Boolean).join(' · ')}
                  </div>
                </div>
                <Hint text={t('kundenportal.invitations.revoke')}>
                  <Button size="icon" variant="ghost" onclick={() => revoke(invitation)} aria-label={t('kundenportal.invitations.revoke')}><X size={14} /></Button>
                </Hint>
              </li>
            {/each}
          </ul>
        </div>
      {/if}
    </CardContent>
  </Card>

  <Sheet.Root bind:open={inviteOpen}>
    <Sheet.Content side="right" class="w-full overflow-y-auto sm:max-w-md">
      <Sheet.Header>
        <Sheet.Title class="flex items-center gap-1">{t('kundenportal.invitations.create')}<InfoHint text={t('kundenportal.invitations.hint')} /></Sheet.Title>
      </Sheet.Header>
      <form class="space-y-4 px-4 pb-6" onsubmit={submitInvite}>
        <CompanyField bind:value={companyId} id="pi-company" />
        <div class="grid gap-4 sm:grid-cols-2">
          <div class="space-y-1.5">
            <Label for="pi-first">{t('kundenportal.accounts.firstName')}</Label>
            <Input id="pi-first" bind:value={inviteDraft.first_name} autocomplete="off" />
          </div>
          <div class="space-y-1.5">
            <Label for="pi-last">{t('kundenportal.accounts.lastName')}</Label>
            <Input id="pi-last" bind:value={inviteDraft.last_name} autocomplete="off" />
          </div>
        </div>
        <div class="space-y-1.5">
          <div class="flex items-center gap-1.5">
            <Label for="pi-email">{t('kundenportal.invitations.email')}</Label>
            <InfoHint text={t('kundenportal.invitations.emailHint')} />
          </div>
          <Input id="pi-email" type="email" bind:value={inviteDraft.email} autocomplete="off" />
        </div>
        {#if mailReady}
          <div class="flex items-center gap-1.5">
            <Switch id="pi-send" bind:checked={inviteDraft.send} disabled={!inviteDraft.email.trim()} />
            <Label for="pi-send" class="font-normal">{t('kundenportal.invitations.send')}</Label>
          </div>
        {/if}
        {#if sameCompany.length}
          <div class="flex items-center gap-1.5">
            <Switch id="pi-rights" bind:checked={inviteWithRights} />
            <Label for="pi-rights" class="font-normal">{t('kundenportal.invitations.rights')}</Label>
            <InfoHint text={t('kundenportal.invitations.rightsHint')} />
          </div>
          {#if inviteWithRights}<RightsFields bind:rights={inviteRights} {projects} idPrefix="pi-r" />{/if}
        {/if}
        {#if inviteError}<p class="text-sm text-destructive">{inviteError}</p>{/if}
        <div class="flex gap-2">
          <Button type="submit" disabled={saving}>{t('kundenportal.invitations.create')}</Button>
          <Button type="button" variant="ghost" onclick={() => (inviteOpen = false)}>{t('common.cancel')}</Button>
        </div>
      </form>
    </Sheet.Content>
  </Sheet.Root>

  <Sheet.Root bind:open={creating}>
    <Sheet.Content side="right" class="w-full overflow-y-auto sm:max-w-md">
      <Sheet.Header><Sheet.Title>{t('kundenportal.accounts.create')}</Sheet.Title></Sheet.Header>
      <form class="space-y-4 px-4 pb-6" onsubmit={submit}>
        <CompanyField bind:value={companyId} id="pa-company" />
        <div class="grid gap-4 sm:grid-cols-2">
          <div class="space-y-1.5">
            <Label for="pa-first">{t('kundenportal.accounts.firstName')}</Label>
            <Input id="pa-first" bind:value={draft.first_name} />
          </div>
          <div class="space-y-1.5">
            <Label for="pa-last">{t('kundenportal.accounts.lastName')}</Label>
            <Input id="pa-last" bind:value={draft.last_name} />
          </div>
        </div>
        <div class="space-y-1.5">
          <Label for="pa-email">{t('kundenportal.accounts.email')}</Label>
          <Input id="pa-email" type="email" bind:value={draft.email} />
        </div>
        <div class="space-y-1.5">
          <Label for="pa-username">{t('kundenportal.accounts.username')}</Label>
          <Input id="pa-username" bind:value={draft.username} required autocomplete="off" />
        </div>
        {#if mailReady}
          <div class="flex items-center gap-1.5">
            <Switch id="pa-invite" bind:checked={inviting} disabled={!draft.email.trim()} />
            <Label for="pa-invite" class="font-normal">{t('kundenportal.accounts.invite')}</Label>
            <InfoHint text={t('kundenportal.accounts.inviteHint')} />
          </div>
        {/if}
        <!-- Rechte gleich beim Anlegen (Stufe 2); der erste Zugang wird ohnehin Portal-Admin. -->
        {#if sameCompany.length}
          <RightsFields bind:rights={createRights} {projects} idPrefix="pa-new" />
        {:else}
          <p class="flex items-center gap-1 text-sm text-muted-foreground">{t('kundenportal.rights.admin')}<InfoHint text={t('kundenportal.accounts.firstIsAdmin')} /></p>
        {/if}
        {#if error}<p class="text-sm text-destructive">{error}</p>{/if}
        <div class="flex gap-2">
          <Button type="submit" disabled={saving || !draft.username.trim()}>{t('kundenportal.accounts.create')}</Button>
          <Button type="button" variant="ghost" onclick={() => (creating = false)}>{t('common.cancel')}</Button>
        </div>
      </form>
    </Sheet.Content>
  </Sheet.Root>

  <Sheet.Root bind:open={rightsOpen}>
    <Sheet.Content side="right" class="w-full overflow-y-auto sm:max-w-md">
      <Sheet.Header>
        <Sheet.Title>{rightsOf ? t('kundenportal.accounts.rightsTitle', { name: name(rightsOf) }) : ''}</Sheet.Title>
      </Sheet.Header>
      {#if rightsDraft}
        <form class="space-y-4 px-4 pb-6" onsubmit={saveRights}>
          <RightsFields bind:rights={rightsDraft} {projects} idPrefix="pa-rights" />
          {#if rightsError}<p class="text-sm text-destructive">{rightsError}</p>{/if}
          <div class="flex gap-2">
            <Button type="submit" disabled={saving}>{t('kundenportal.access.save')}</Button>
            <Button type="button" variant="ghost" onclick={() => (rightsOpen = false)}>{t('common.cancel')}</Button>
          </div>
        </form>
      {/if}
    </Sheet.Content>
  </Sheet.Root>

  <Dialog.Root open={shown !== null} onOpenChange={(open) => !open && (shown = null)}>
    <Dialog.Content>
      <Dialog.Header>
        <Dialog.Title>{t(shown?.kind === 'invite' ? 'kundenportal.invitations.linkTitle' : shown?.kind === 'link' ? 'kundenportal.accounts.link.title' : 'kundenportal.accounts.password.title', { username: shown?.username ?? '' })}</Dialog.Title>
        <Dialog.Description>{t(shown?.kind === 'invite' ? 'kundenportal.invitations.linkHint' : shown?.kind === 'link' ? 'kundenportal.accounts.link.hint' : 'kundenportal.accounts.password.hint')}</Dialog.Description>
      </Dialog.Header>
      <div class="flex gap-2">
        <Input readonly value={shown?.value ?? ''} class="font-mono" aria-label={t('kundenportal.accounts.password.copy')} />
        <Button onclick={copy}>{t('kundenportal.accounts.password.copy')}</Button>
      </div>
    </Dialog.Content>
  </Dialog.Root>
{/if}
