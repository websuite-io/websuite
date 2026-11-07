<script lang="ts">
  import { get } from 'svelte/store';
  import { toast } from 'svelte-sonner';
  import { Download, Eye, EyeOff, File as FileIcon, Paperclip, Trash2 } from '@lucide/svelte';
  import * as Attachment from '#core/design/ui/attachment/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { safeHref } from '#core/design/safeHref.ts';
  import { formatBytes } from '#core/api/account.ts';
  import { currentUser } from '#core/auth/auth.ts';
  import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { deleteAttachment, loadAttachments, setAttachmentPortal, uploadAttachments } from '../lib/api';
  import type { Task, TaskAttachment } from '../types';

  /**
   * Die Dateien einer Aufgabe (Projekt 0.9): hochladen, öffnen, herunterladen, entfernen (wer hochlud
   * oder ein Administrator) und je Datei fürs Portal freigeben. Eine Datei erscheint beim Kunden nur,
   * wenn die Aufgabe im Portal steht **und** die Datei freigegeben ist - Vorgabe aus.
   */
  let { task, taskInPortal = false }: { task: Task; taskInPortal?: boolean } = $props();

  let items = $state<TaskAttachment[]>([]);
  let busy = $state(false);
  let input = $state<HTMLInputElement>();
  let me = $derived(Number(get(currentUser)?.id));
  let staff = $derived(Boolean(get(currentUser)?.is_staff));

  $effect(() => {
    void refresh(task.id);
  });

  async function refresh(id: string) {
    items = await loadAttachments(id).catch(() => []);
  }

  async function choose(event: Event) {
    const files = [...((event.currentTarget as HTMLInputElement).files ?? [])];
    if (!files.length) return;
    busy = true;
    try {
      await uploadAttachments(task.id, files);
      toast.success(t('projekte.attachments.uploaded', { count: files.length }));
      await refresh(task.id);
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      busy = false;
      if (input) input.value = '';
    }
  }

  async function togglePortal(item: TaskAttachment) {
    try {
      const updated = await setAttachmentPortal(item.id, !item.portal_visible);
      items = items.map((x) => (x.id === item.id ? updated : x));
      toast.success(updated.portal_visible ? t('projekte.attachments.shared') : t('projekte.attachments.unshared'));
    } catch (e) {
      toast.error((e as Error).message);
    }
  }

  async function remove(item: TaskAttachment) {
    const ok = await confirmAction({
      title: t('projekte.attachments.deleteTitle'),
      description: t('projekte.attachments.deleteDescription', { name: item.name }),
      confirmLabel: t('common.delete'),
      destructive: true
    });
    if (!ok) return;
    try {
      await deleteAttachment(item.id);
      items = items.filter((x) => x.id !== item.id);
      toast.success(t('projekte.attachments.deleted'));
    } catch (e) {
      toast.error((e as Error).message);
    }
  }
</script>

<section class="space-y-4">
  <div class="flex items-center justify-between gap-2">
    <h2 class="flex items-center gap-1 text-sm font-medium">
      {t('projekte.attachments.title')}<InfoHint text={t('projekte.attachments.hint')} />
    </h2>
    <input bind:this={input} type="file" multiple class="sr-only" id="task-files" onchange={choose} />
    <Button variant="outline" size="sm" disabled={busy} onclick={() => input?.click()}><Paperclip />{t('projekte.attachments.add')}</Button>
  </div>
  {#if items.length}
    <Attachment.Group class="flex flex-col gap-2">
      {#each items as item (item.id)}
        <Attachment.Root size="sm" class="w-full">
          <Attachment.Media variant="icon"><FileIcon /></Attachment.Media>
          <Attachment.Content class="min-w-0">
            <Attachment.Title class="truncate">
              <a href={safeHref(item.url)} target="_blank" rel="noopener noreferrer" class="hover:underline">{item.name}</a>
            </Attachment.Title>
            <Attachment.Description>
              {formatBytes(item.size)}{#if item.portal_visible}{' · '}{t('projekte.attachments.inPortal')}{/if}
            </Attachment.Description>
          </Attachment.Content>
          <Attachment.Actions class="relative z-10">
            <Hint text={item.portal_visible ? t('projekte.attachments.unshare') : taskInPortal ? t('projekte.attachments.share') : t('projekte.attachments.shareOff')}>
              <Button variant="ghost" size="icon-sm" aria-label={item.portal_visible ? t('projekte.attachments.unshare') : t('projekte.attachments.share')} onclick={() => togglePortal(item)}>
                {#if item.portal_visible}<Eye />{:else}<EyeOff />{/if}
              </Button>
            </Hint>
            <Hint text={t('projekte.attachments.download', { name: item.name })}>
              <a
                href={safeHref(`${item.url}?download=true`)}
                class="inline-flex size-7 items-center justify-center rounded-md hover:bg-muted"
                aria-label={t('projekte.attachments.download', { name: item.name })}><Download size={14} /></a
              >
            </Hint>
            {#if item.user_id === me || staff}
              <Hint text={t('projekte.attachments.delete')}>
                <Button variant="ghost" size="icon-sm" aria-label={t('projekte.attachments.delete')} onclick={() => remove(item)}><Trash2 /></Button>
              </Hint>
            {/if}
          </Attachment.Actions>
        </Attachment.Root>
      {/each}
    </Attachment.Group>
  {/if}
</section>
