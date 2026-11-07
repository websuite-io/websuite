<!--
  „Nextcloud-Ordner“ an der Organisation (Platz `crm.organization`): der Pfad, davor ein Punkt mit
  dem Stand (vorhanden / fehlt) im Tooltip, „Anlegen“, wenn er fehlt, und „In Nextcloud öffnen“.
  Ohne Pfad steht gleich das Feld da. Mehr als eine Nextcloud-Verbindung: eine Auswahl dazu.
  Setzen, Ändern und Anlegen nur für Administratoren (der Server prüft es ebenso); andere sehen den
  Stand, ohne Pfad gar nichts.
-->
<script lang="ts">
  import { toast } from 'svelte-sonner';
  import { ExternalLink, Pencil } from '@lucide/svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { safeHref } from '#core/design/safeHref.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { currentUser } from '#core/auth/auth.ts';
  import { createFolder, loadFolder, saveFolder, type OrganizationFolder } from './api';

  let { organizationId }: { organizationId: string } = $props();

  let folder = $state<OrganizationFolder | null>(null);
  let editing = $state(false);
  let busy = $state(false);
  let draft = $state({ path: '', connection_id: '' });

  $effect(() => {
    const id = organizationId;
    folder = null;
    editing = false;
    loadFolder(id)
      .then((found) => {
        if (id !== organizationId) return;
        folder = found;
        reset(found);
      })
      .catch(() => (folder = null));
  });

  function reset(from: OrganizationFolder) {
    draft = { path: from.path, connection_id: from.connection_id };
  }

  async function run(action: () => Promise<OrganizationFolder>, message: (f: OrganizationFolder) => string) {
    busy = true;
    try {
      folder = await action();
      reset(folder);
      editing = false;
      toast.success(message(folder));
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      busy = false;
    }
  }

  const save = () =>
    run(
      () => saveFolder(organizationId, { path: draft.path.trim(), connection_id: draft.connection_id }),
      (f) => t(f.path ? 'crm.nextcloud.saved' : 'crm.nextcloud.removed')
    );
  const create = () => run(() => createFolder(organizationId), () => t('crm.nextcloud.created'));

  function cancel() {
    if (folder) reset(folder);
    editing = false;
  }

  const DOT: Record<string, string> = {
    folder: 'bg-success',
    missing: 'bg-warning',
    file: 'bg-destructive',
    error: 'bg-destructive',
    no_connection: 'bg-muted-foreground/40'
  };
  const selectClass = 'h-9 w-full rounded-md border border-input bg-background px-3 text-sm';

  let statusText = $derived(
    folder && folder.status !== 'none' ? t(`crm.nextcloud.status.${folder.status}`, { detail: folder.detail }) : ''
  );
  let openUrl = $derived(safeHref(folder?.url));
  let admin = $derived(Boolean($currentUser?.is_staff));
  let showForm = $derived(admin && (editing || (folder !== null && !folder.path)));
</script>

{#if folder && (admin || folder.path)}
  <div class="space-y-4 rounded-lg border bg-card p-4 sm:p-5">
    <div class="flex items-center justify-between gap-2">
      <h3 class="flex items-center gap-1 text-sm font-medium">
        {t('crm.nextcloud.title')}<InfoHint text={t('crm.nextcloud.hint')} />
      </h3>
      {#if folder.path && !editing}
        <div class="flex items-center gap-2">
          {#if admin && folder.status === 'missing'}
            <Button size="sm" variant="outline" onclick={create} disabled={busy}>{t('crm.nextcloud.create')}</Button>
          {/if}
          {#if openUrl && folder.status === 'folder'}
            <Hint text={t('crm.nextcloud.open')}>
              <Button variant="ghost" size="icon" href={openUrl} target="_blank" rel="noopener noreferrer" aria-label={t('crm.nextcloud.open')}>
                <ExternalLink size={16} />
              </Button>
            </Hint>
          {/if}
          {#if admin}
            <Hint text={t('crm.nextcloud.edit')}>
              <Button variant="ghost" size="icon" onclick={() => (editing = true)} aria-label={t('crm.nextcloud.edit')}><Pencil size={16} /></Button>
            </Hint>
          {/if}
        </div>
      {/if}
    </div>

    {#if showForm}
      <form class="space-y-4" onsubmit={(e) => (e.preventDefault(), save())}>
        <div class="space-y-1.5">
          <Label for="nextcloud-path-{organizationId}">{t('crm.nextcloud.path')}</Label>
          <Input id="nextcloud-path-{organizationId}" bind:value={draft.path} placeholder={t('crm.nextcloud.placeholder')} maxlength={400} />
        </div>
        {#if folder.connections.length > 1}
          <div class="space-y-1.5">
            <Label for="nextcloud-connection-{organizationId}">{t('crm.nextcloud.connection')}</Label>
            <select id="nextcloud-connection-{organizationId}" class={selectClass} bind:value={draft.connection_id}>
              <option value="">{t('crm.nextcloud.firstConnection')}</option>
              {#each folder.connections as connection (connection.id)}<option value={connection.id}>{connection.label}</option>{/each}
            </select>
          </div>
        {/if}
        <div class="flex justify-end gap-2">
          {#if editing}<Button type="button" variant="ghost" size="sm" onclick={cancel}>{t('common.cancel')}</Button>{/if}
          <Button type="submit" size="sm" variant="outline" disabled={busy || (!editing && !draft.path.trim())}>{t('common.save')}</Button>
        </div>
      </form>
    {:else}
      <p class="flex min-w-0 items-center gap-2 text-sm">
        <Hint text={statusText}>
          <span class="inline-block size-2 shrink-0 rounded-full {DOT[folder.status] ?? 'bg-muted-foreground/40'}" role="img" aria-label={statusText}></span>
        </Hint>
        <span class="truncate" title={folder.path}>{folder.path}</span>
      </p>
    {/if}
  </div>
{/if}
