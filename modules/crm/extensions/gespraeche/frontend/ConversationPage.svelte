<script lang="ts">
  import { ArrowLeft, ExternalLink, Link2, Paperclip, Pencil, Trash2 } from '@lucide/svelte';
  import { toast } from 'svelte-sonner';
  import { goto } from '$app/navigation';
  import { page } from '$app/state';
  import { requireUser } from '#core/auth/auth.ts';
  import { safeHref } from '#core/design/safeHref.ts';
  import FileAttachments from '#core/design/FileAttachments.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Progress } from '#core/design/ui/progress/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import InfoHint from '#core/design/InfoHint.svelte';
  import PageShell from '#core/shell/PageShell.svelte';
  import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
  import { t, language } from '#core/i18n/i18n.svelte.ts';
  import { onMount } from 'svelte';
  import ConversationSheet from './ConversationSheet.svelte';
  import TranscriptView from './TranscriptView.svelte';
  import { deleteConversation, deleteFile, loadConversation, loadOptions, uploadFiles, type Conversation, type ConversationFile } from './api';
  import { ACCEPT, rejected, toneClass } from './logic';

  /**
   * Ein Gespräch: Notizen, Ergebnis, Teilnehmer, Aufnahmen zum Abspielen (die Quelle ist der
   * geschützte Download - Byte-Ranges zum Spulen), Transkripte zum Durchsuchen und alle Dateien.
   * Ein Suchwort aus der Liste (`?q=`) steht schon im Transkript.
   */
  const id = $derived(page.params.id ?? '');
  let item = $state<Conversation | null>(null);
  let loading = $state(true);
  let editing = $state(false);
  let maxMb = $state(500);
  let progress = $state<number | null>(null);
  let input = $state<HTMLInputElement | null>(null);
  let query = $state(page.url.searchParams.get('q') ?? '');

  onMount(async () => {
    if (!(await requireUser())) return;
    maxMb = (await loadOptions().catch(() => null))?.max_mb ?? 500;
  });

  $effect(() => {
    if (id) void load(id);
  });

  async function load(conversationId: string) {
    loading = true;
    try {
      item = await loadConversation(conversationId);
    } catch (e) {
      item = null;
      toast.error(t('crm.gespraeche.notLoaded', { error: (e as Error).message }));
    } finally {
      loading = false;
    }
  }

  const media = $derived((item?.files ?? []).filter((f) => f.kind === 'video' || f.kind === 'audio'));
  const transcripts = $derived((item?.files ?? []).filter((f) => f.kind === 'transcript' && f.has_text));
  const shown = $derived((item?.files ?? []).map((f) => ({ ...f })));

  function when(iso: string) {
    return new Date(iso).toLocaleString(language.locale, { dateStyle: 'full', timeStyle: 'short' });
  }

  async function remove() {
    if (!item) return;
    const ok = await confirmAction({
      title: t('crm.gespraeche.delete.title'),
      description: t('crm.gespraeche.delete.description'),
      confirmLabel: t('common.delete'),
      destructive: true
    });
    if (!ok) return;
    try {
      await deleteConversation(item.id);
      toast.success(t('crm.gespraeche.deleted'));
      goto(`/crm/organisation/${item.organization_id}`);
    } catch (e) {
      toast.error((e as Error).message);
    }
  }

  async function removeFile(file: { id: string; name: string }) {
    const found = item?.files.find((f) => f.id === file.id);
    const ok = await confirmAction({
      title: t('crm.gespraeche.files.delete.title', { name: file.name }),
      description: t(found?.storage === 'nextcloud' ? 'crm.gespraeche.files.delete.nextcloud' : 'crm.gespraeche.files.delete.local'),
      confirmLabel: t('common.delete'),
      destructive: true
    });
    if (!ok) return;
    try {
      await deleteFile(file.id);
      await load(id);
    } catch (e) {
      toast.error((e as Error).message);
    }
  }

  async function picked(event: Event) {
    const chosen = Array.from((event.currentTarget as HTMLInputElement).files ?? []);
    if (input) input.value = '';
    const bad = rejected(chosen, maxMb);
    for (const { file, reason } of bad) toast.error(t(`crm.gespraeche.files.rejected.${reason}`, { name: file.name, mb: maxMb }));
    const good = chosen.filter((f) => !bad.some((b) => b.file === f));
    if (!good.length || !item) return;
    progress = 0;
    try {
      await uploadFiles(item.id, good, (share) => (progress = share));
      toast.success(t('crm.gespraeche.files.uploaded', { count: good.length }));
      await load(id);
    } catch (e) {
      const message = (e as Error).message;
      toast.error(t('crm.gespraeche.files.uploadFailed', { error: message === 'network' ? t('crm.gespraeche.offline') : message }));
    } finally {
      progress = null;
    }
  }

  const isNextcloud = (file: ConversationFile) => file.storage === 'nextcloud' && file.nextcloud_url;
</script>

<PageShell>
  {#if loading && !item}
    <div class="space-y-3"><Skeleton class="h-8 w-64" /><Skeleton class="h-40 w-full" /></div>
  {:else if !item}
    <p class="text-muted-foreground">{t('crm.gespraeche.notFound')} <a href="/crm/gespraeche" class="underline">{t('crm.gespraeche.all')}</a></p>
  {:else}
    <div class="space-y-8">
      <div class="space-y-3">
        <a href="/crm/organisation/{item.organization_id}" class="inline-flex items-center gap-1 text-sm text-muted-foreground hover:underline">
          <ArrowLeft size={14} />{item.organization_name}
        </a>
        <div class="flex flex-wrap items-start justify-between gap-3">
          <div class="space-y-1.5">
            <h1 class="flex items-center gap-2 text-2xl font-bold tracking-tight">
              <span class="size-3 shrink-0 rounded-full {toneClass(item.tone)}" aria-hidden="true"></span>{item.kind_label}
            </h1>
            <p class="text-sm text-muted-foreground">
              {when(item.occurred_at)}{item.duration_minutes ? ` · ${t('crm.gespraeche.minutes', { count: item.duration_minutes })}` : ''}{item.location ? ` · ${item.location}` : ''}
            </p>
          </div>
          <div class="flex flex-wrap items-center gap-2">
            {#if item.link}
              <Button variant="outline" href={safeHref(item.link)} target="_blank" rel="noopener noreferrer"><Link2 size={16} class="mr-1" />{t('crm.gespraeche.openLink')}</Button>
            {/if}
            <input bind:this={input} type="file" multiple accept={ACCEPT} class="hidden" onchange={picked} />
            <Button onclick={() => input?.click()} disabled={progress !== null}><Paperclip size={16} class="mr-1" />{t('crm.gespraeche.files.add')}</Button>
            <Hint text={t('crm.common.edit')}>
              <Button variant="ghost" size="icon" onclick={() => (editing = true)} aria-label={t('crm.common.edit')}><Pencil size={16} /></Button>
            </Hint>
            <Hint text={t('common.delete')}>
              <Button variant="ghost" size="icon" onclick={remove} aria-label={t('common.delete')}><Trash2 size={16} /></Button>
            </Hint>
          </div>
        </div>
        {#if progress !== null}
          <div class="space-y-1.5">
            <Progress value={Math.round(progress * 100)} max={100} />
            <p class="text-xs text-muted-foreground">{progress < 1 ? t('crm.gespraeche.files.uploading', { percent: Math.round(progress * 100) }) : t('crm.gespraeche.files.processing')}</p>
          </div>
        {/if}
      </div>

      <div class="grid grid-cols-[minmax(0,1fr)] gap-8 lg:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)]">
        <div class="space-y-8">
          <section class="space-y-4 rounded-lg border bg-card p-4 sm:p-5">
            <h3 class="text-sm font-medium">{t('crm.gespraeche.field.notes')}</h3>
            {#if item.notes}
              <p class="text-sm leading-relaxed whitespace-pre-wrap">{item.notes}</p>
            {:else}
              <p class="text-sm text-muted-foreground">{t('crm.gespraeche.noNotes')}</p>
            {/if}
            {#if item.outcome || item.next_step}
              <dl class="grid gap-3 rounded-md border bg-muted/40 p-3 text-sm sm:grid-cols-2">
                {#if item.outcome}<div class="space-y-0.5"><dt class="text-xs text-muted-foreground">{t('crm.gespraeche.field.outcome')}</dt><dd>{item.outcome}</dd></div>{/if}
                {#if item.next_step}<div class="space-y-0.5"><dt class="text-xs text-muted-foreground">{t('crm.gespraeche.field.nextStep')}</dt><dd>{item.next_step}</dd></div>{/if}
              </dl>
            {/if}
          </section>

          {#each transcripts as file (file.id)}
            <section class="space-y-4 rounded-lg border bg-card p-4 sm:p-5">
              <h3 class="truncate text-sm font-medium">{t('crm.gespraeche.transcript.title', { name: file.name })}</h3>
              <TranscriptView {file} bind:query />
            </section>
          {/each}
        </div>

        <div class="space-y-8">
          {#each media as file (file.id)}
            <section class="space-y-4 rounded-lg border bg-card p-4 sm:p-5">
              <h3 class="truncate text-sm font-medium">{file.name}</h3>
              {#if file.kind === 'video'}
                <!-- svelte-ignore a11y_media_has_caption -->
                <video controls preload="metadata" playsinline class="aspect-video w-full rounded-md bg-muted" src={file.url}></video>
              {:else}
                <audio controls preload="metadata" class="w-full" src={file.url}></audio>
              {/if}
            </section>
          {/each}

          <section class="space-y-4 rounded-lg border bg-card p-4 sm:p-5">
            <h3 class="inline-flex items-center gap-1 text-sm font-medium">
              {t('crm.gespraeche.files.title', { count: item.files.length })}
              <InfoHint text={t('crm.gespraeche.files.hintShort', { mb: maxMb })} />
            </h3>
            {#if item.files.length}
              <FileAttachments files={shown} onremove={removeFile} />
              {#each item.files.filter(isNextcloud) as file (file.id)}
                <a class="flex items-center gap-1 text-xs text-primary hover:underline" href={safeHref(file.nextcloud_url)} target="_blank" rel="noopener noreferrer">
                  <ExternalLink size={12} />{t('crm.gespraeche.files.inNextcloud', { name: file.name })}
                </a>
              {/each}
            {:else}
              <p class="text-sm text-muted-foreground">{t('crm.gespraeche.files.none')}</p>
            {/if}
          </section>

          <section class="space-y-4 rounded-lg border bg-card p-4 sm:p-5">
            <h3 class="text-sm font-medium">{t('crm.gespraeche.people')}</h3>
            <dl class="space-y-3 text-sm">
              {#if item.contacts.length}
                <div class="space-y-0.5">
                  <dt class="text-xs text-muted-foreground">{t('crm.gespraeche.field.contacts')}</dt>
                  <dd class="flex flex-wrap gap-x-3">{#each item.contacts as c (c.id)}<a class="hover:underline" href="/crm/kontakt/{c.id}">{c.name}{c.role ? ` · ${c.role}` : ''}</a>{/each}</dd>
                </div>
              {/if}
              {#if item.participants.length}
                <div class="space-y-0.5">
                  <dt class="text-xs text-muted-foreground">{t('crm.gespraeche.field.participants')}</dt>
                  <dd>{item.participants.map((p) => p.name).join(', ')}</dd>
                </div>
              {/if}
              <div class="space-y-0.5">
                <dt class="text-xs text-muted-foreground">{t('crm.gespraeche.createdBy')}</dt>
                <dd>{item.user_name || '–'}</dd>
              </div>
            </dl>
          </section>
        </div>
      </div>
    </div>
  {/if}
</PageShell>

{#if item}
  <ConversationSheet bind:open={editing} organizationId={item.organization_id} conversation={item} onsaved={() => load(id)} />
{/if}
