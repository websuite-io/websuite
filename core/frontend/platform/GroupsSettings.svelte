<script lang="ts">
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { Bot, KeyRound, Pencil, Plus, Power, Trash2 } from '@lucide/svelte';
  import Hint from '#design/Hint.svelte';
  import { Alert, AlertDescription } from '#design/ui/alert/index.ts';
  import { Badge } from '#design/ui/badge/index.ts';
  import { Button } from '#design/ui/button/index.ts';
  import { Checkbox } from '#design/ui/checkbox/index.ts';
  import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from '#design/ui/dialog/index.ts';
  import { Input } from '#design/ui/input/index.ts';
  import { Skeleton } from '#design/ui/skeleton/index.ts';
  import {
    createGroup,
    createServiceAccount,
    deleteGroup,
    removeServiceAccount,
    loadGroups,
    setAccountGroups,
    setAccountRights,
    setGroupRights,
    type AccountInfo,
    type GroupsOverview
  } from '#core/api/groups.ts';
  import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import RightsDialog from './RightsDialog.svelte';
  import ServiceKeysDialog from './ServiceKeysDialog.svelte';
  import SettingsSection from './SettingsSection.svelte';

  /**
   * Gruppen und wer darin ist - nur für Administratoren. Wofür eine Gruppe gut
   * ist, steht an den Modulen (Einstellungen → Module, „Freigabe“).
   *
   * Konten aus Libre Workspace (OIDC) bekommen ihre Gruppen bei jeder Anmeldung
   * von dort; sie stehen hier zum Ansehen.
   *
   * Zwei Unterseiten unter Einstellungen → Organisation (`part`): „Gruppen und Rechte“ und
   * „Konten“ - dieselben Daten und Dialoge, je ein Abschnitt.
   */
  interface Props {
    part: 'groups' | 'accounts';
  }

  let { part }: Props = $props();

  let data = $state<GroupsOverview | null>(null);
  let error = $state('');
  let newName = $state('');
  let busy = $state(false);

  let editing = $state<AccountInfo | null>(null);
  let chosen = $state<string[]>([]);
  /** Wessen Rechte gerade im Dialog stehen - eine Gruppe oder ein Konto. */
  let rightsFor = $state<{ kind: 'group' | 'account'; key: string; name: string; rights: string[] } | null>(null);
  /** Dienstkonten (Core 1.3.8): Name für ein neues, und wessen Schlüssel gerade im Dialog stehen. */
  let serviceLabel = $state('');
  let keysFor = $state<AccountInfo | null>(null);

  onMount(async () => {
    try {
      data = await loadGroups();
    } catch (e) {
      error = e instanceof Error ? e.message : String(e);
    }
  });

  async function run(action: () => Promise<GroupsOverview>, done: string) {
    busy = true;
    try {
      data = await action();
      toast.success(done);
      return true;
    } catch (e) {
      toast.error(t('groups.notChanged'), { description: e instanceof Error ? e.message : String(e) });
      return false;
    } finally {
      busy = false;
    }
  }

  async function add(event: SubmitEvent) {
    event.preventDefault();
    const name = newName.trim();
    if (!name) return;
    if (await run(() => createGroup(name), t('groups.created', { name }))) newName = '';
  }

  async function remove(name: string) {
    const ok = await confirmAction({
      title: t('groups.delete.title', { name }),
      description: t('groups.delete.text'),
      confirmLabel: t('common.delete'),
      destructive: true
    });
    if (ok) await run(() => deleteGroup(name), t('groups.deleted', { name }));
  }

  function openAccount(account: AccountInfo) {
    editing = account;
    chosen = [...account.groups];
  }

  async function saveRights(rights: string[]) {
    if (!rightsFor) return;
    const target = rightsFor;
    const action = target.kind === 'group' ? () => setGroupRights(target.key, rights) : () => setAccountRights(target.key, rights);
    if (await run(action, t('groups.rights.saved', { name: target.name }))) rightsFor = null;
  }

  async function addService(event: SubmitEvent) {
    event.preventDefault();
    const label = serviceLabel.trim();
    if (!label) return;
    if (await run(() => createServiceAccount(label), t('groups.service.created', { name: label }))) serviceLabel = '';
  }

  async function removeService(account: AccountInfo) {
    const name = account.service ?? account.username;
    const ok = await confirmAction({
      title: t('groups.service.remove.title', { name }),
      description: t('groups.service.remove.text'),
      confirmLabel: t('groups.service.remove'),
      destructive: true
    });
    if (ok) await run(() => removeServiceAccount(account.id), t('groups.service.removed', { name }));
  }

  async function saveAccount() {
    if (!editing) return;
    const account = editing;
    if (await run(() => setAccountGroups(account.id, chosen), t('groups.account.saved', { name: account.username }))) editing = null;
  }
</script>

{#if error}
  <Alert variant="destructive"><AlertDescription>{t('groups.loadFailed', { error })}</AlertDescription></Alert>
{:else if !data}
  <div class="space-y-3"><Skeleton class="h-24 w-full" /><Skeleton class="h-40 w-full" /></div>
{:else}
  <div class="space-y-8">
    {#if part === 'groups'}
    <SettingsSection
      title={t('groups.title')}
      description={t('groups.description')}
    >
      <form class="flex gap-2" onsubmit={add}>
        <Input bind:value={newName} placeholder={t('groups.newPlaceholder')} aria-label={t('groups.newLabel')} />
        <Button type="submit" variant="outline" disabled={busy || !newName.trim()}><Plus />{t('groups.create')}</Button>
      </form>
      {#if data.groups.length === 0}
        <p class="text-muted-foreground text-sm">{t('groups.empty')}</p>
      {:else}
        <ul class="divide-y rounded-md border bg-muted/40">
          {#each data.groups as group (group.name)}
            <li class="flex items-center gap-3 px-3 py-2">
              <span class="min-w-0 flex-1 truncate text-sm font-medium">{group.name}</span>
              <span class="text-muted-foreground text-xs tabular-nums">{t(group.members === 1 ? 'groups.members.one' : 'groups.members.other', { count: group.members })}</span>
              <Hint text={t('groups.rights.button')}>
                <Button variant="ghost" size="sm" aria-label={t('groups.rights.title', { name: group.name })}
                        onclick={() => (rightsFor = { kind: 'group', key: group.name, name: group.name, rights: group.rights })}>
                  <KeyRound />{#if group.rights.length}<span class="tabular-nums">{group.rights.length}</span>{/if}
                </Button>
              </Hint>
              <Hint text={t('common.delete')}>
                <Button variant="ghost" size="sm" class="text-destructive" aria-label={t('groups.deleteLabel', { name: group.name })} onclick={() => remove(group.name)}><Trash2 /></Button>
              </Hint>
            </li>
          {/each}
        </ul>
      {/if}
    </SettingsSection>
    {:else}
    <SettingsSection
      title={t('groups.accounts.title')}
      description={t('groups.accounts.description')}
      card={false}
    >
      <form class="flex gap-2" onsubmit={addService}>
        <Input bind:value={serviceLabel} placeholder={t('groups.service.placeholder')} aria-label={t('groups.service.label')} maxlength={60} />
        <Button type="submit" variant="outline" disabled={busy || !serviceLabel.trim()}><Bot />{t('groups.service.create')}</Button>
      </form>
      <ul class="divide-y rounded-lg border bg-card">
        {#each data.accounts as account (account.id)}
          <li class="flex flex-wrap items-center gap-3 px-4 py-3">
            <div class="min-w-0 flex-1">
              <p class="flex flex-wrap items-center gap-2 text-sm font-medium">
                {account.username}
                {#if account.is_staff}<Badge variant="secondary">{t('groups.admin')}</Badge>{/if}
                {#if account.oidc}<Badge variant="outline">{t('auth.oidc.badge')}</Badge>{/if}
                {#if account.service}
                  <Hint text={t('groups.service.hint', { name: account.service })}>
                    <Badge variant="outline">{t('groups.service.badge')}</Badge>
                  </Hint>
                {/if}
              </p>
              <p class="text-muted-foreground truncate text-xs">
                {account.groups.length ? account.groups.join(', ') : t('groups.noGroup')}
              </p>
            </div>
            {#if account.is_staff}
              <span class="text-xs text-muted-foreground">{t('groups.rights.all')}</span>
            {:else}
              <Button variant="outline" size="sm"
                      onclick={() => (rightsFor = { kind: 'account', key: account.id, name: account.username, rights: account.rights })}>
                <KeyRound />{t('groups.rights.button')}
              </Button>
            {/if}
            {#if !account.oidc}
              <Button variant="outline" size="sm" onclick={() => openAccount(account)}><Pencil />{t('groups.title')}</Button>
            {/if}
            {#if account.service}
              <Button variant="outline" size="sm" onclick={() => (keysFor = account)}><KeyRound />{t('groups.service.keys')}</Button>
              <Hint text={t('groups.service.remove')}>
                <Button variant="ghost" size="sm" class="text-destructive" aria-label={t('groups.service.remove.title', { name: account.service })}
                        onclick={() => removeService(account)}><Power /></Button>
              </Hint>
            {/if}
          </li>
        {/each}
      </ul>
    </SettingsSection>
    {/if}
  </div>

  {#if keysFor}
    <ServiceKeysDialog account={keysFor} onClose={() => (keysFor = null)} />
  {/if}

  {#if rightsFor}
    <RightsDialog name={rightsFor.name} catalog={data.rights} rights={rightsFor.rights} {busy}
                  onSave={saveRights} onClose={() => (rightsFor = null)} />
  {/if}

  {#if editing}
    <Dialog open onOpenChange={(open) => !open && (editing = null)}>
      <DialogContent class="sm:max-w-sm">
        <DialogHeader>
          <DialogTitle>{t('groups.account.title', { name: editing.username })}</DialogTitle>
        </DialogHeader>
        {#if data.groups.length === 0}
          <p class="text-muted-foreground text-sm">{t('groups.account.createFirst')}</p>
        {:else}
          <ul class="max-h-64 space-y-0.5 overflow-y-auto rounded-md border bg-muted/40 p-1.5">
            {#each data.groups as group (group.name)}
              <li>
                <label class="hover:bg-accent flex cursor-pointer items-center gap-2 rounded px-1.5 py-1 text-sm">
                  <Checkbox
                    checked={chosen.includes(group.name)}
                    onCheckedChange={(v) =>
                      (chosen = v === true ? [...new Set([...chosen, group.name])] : chosen.filter((g) => g !== group.name))}
                  />
                  {group.name}
                </label>
              </li>
            {/each}
          </ul>
        {/if}
        <DialogFooter>
          <Button variant="ghost" onclick={() => (editing = null)}>{t('common.cancel')}</Button>
          <Button disabled={busy} onclick={saveAccount}>{t('common.save')}</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  {/if}
{/if}
