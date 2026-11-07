<!--
  Die Seite „Dokumente“ im Portal (Kunden-Portal 1.0): was das Team der Organisation freigibt, und -
  wenn das Unternehmen es erlaubt - eigene Dateien hochladen. Was der Zugang sehen darf, entscheidet
  der Server (Projekt, nur Portal-Admins).
-->
<script lang="ts">
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { Upload } from '@lucide/svelte';
  import { requireUser } from '#core/auth/auth.ts';
  import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
  import PageShell from '#core/shell/PageShell.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import DocumentList from './DocumentList.svelte';
  import { deleteOwnDocument, documentUrl, loadDocuments, uploadDocument, type PortalDocument } from './documents';

  let documents = $state<PortalDocument[]>([]);
  let upload = $state(false);
  let complete = $state(true);
  let loading = $state(true);
  let failed = $state(false);
  let busy = $state(false);
  let input = $state<HTMLInputElement | null>(null);

  async function load() {
    try {
      const answer = await loadDocuments();
      documents = answer.documents;
      upload = answer.upload;
      complete = answer.complete !== false;
      failed = false;
    } catch {
      failed = true;
    } finally {
      loading = false;
    }
  }

  onMount(async () => {
    if (!(await requireUser())) return;
    await load();
  });

  async function chosen(event: Event) {
    const field = event.currentTarget as HTMLInputElement;
    const files = [...(field.files ?? [])];
    field.value = '';
    if (files.length === 0) return;
    busy = true;
    try {
      for (const file of files) await uploadDocument(file);
      toast.success(t('kundenportal.dokumente.uploaded'));
      await load();
    } catch (e) {
      toast.error(t('kundenportal.dokumente.uploadFailed'), { description: (e as Error).message });
    } finally {
      busy = false;
    }
  }

  async function remove(document: PortalDocument) {
    const ok = await confirmAction({
      title: t('kundenportal.dokumente.deleteTitle', { name: document.title }),
      description: t('kundenportal.dokumente.deleteDescription'),
      confirmLabel: t('common.delete')
    });
    if (!ok) return;
    try {
      await deleteOwnDocument(document.id);
      toast.success(t('kundenportal.dokumente.deleted'));
      await load();
    } catch (e) {
      toast.error((e as Error).message);
    }
  }
</script>

<PageShell>
  <div class="space-y-8">
    <div class="flex flex-wrap items-center justify-between gap-3">
      <h1 class="text-2xl font-bold tracking-tight">{t('kundenportal.dokumente.title')}</h1>
      {#if upload}
        <input bind:this={input} type="file" multiple class="sr-only" tabindex="-1" aria-hidden="true" onchange={chosen} />
        <Button disabled={busy} onclick={() => input?.click()}>
          <Upload size={16} class="mr-1" />{busy ? t('kundenportal.dokumente.uploading') : t('kundenportal.dokumente.upload')}
        </Button>
      {/if}
    </div>
    {#if loading}
      <div class="space-y-2"><Skeleton class="h-14 w-full" /><Skeleton class="h-14 w-full" /></div>
    {:else if failed}
      <p class="text-sm text-destructive">{t('kundenportal.dokumente.notLoaded')}</p>
    {:else if documents.length === 0 && complete}
      <div class="rounded-lg border border-dashed bg-card p-4 text-sm text-muted-foreground sm:p-5">{t('kundenportal.dokumente.empty')}</div>
    {:else}
      <div class="space-y-4">
        {#if !complete}
          <p class="text-sm text-muted-foreground">{t('kundenportal.dokumente.incomplete')}</p>
        {/if}
        {#if documents.length > 0}
          <DocumentList {documents} url={documentUrl} deletable={(document) => Boolean(document.mine)} ondelete={remove} />
        {/if}
      </div>
    {/if}
  </div>
</PageShell>
