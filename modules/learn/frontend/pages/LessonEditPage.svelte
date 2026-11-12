<script lang="ts">
  /**
   * Eine Lektion bearbeiten (`docs/module/learn/roadmap/v0-1/bauplan.md#seiten`): Titel, Kurztext, Blockeditor des
   * Core mit Palette (am Handy als Sheet) und Medien in der Ablage des Core (Ort `learn.lesson:<id>`).
   *
   * Gespeichert wird automatisch (`lib/saver.ts`): nach einer Pause, höchstens einmal gleichzeitig, vor einem
   * Seitenwechsel abgewartet, beim Schließen per `keepalive`. Bei 409 entscheidet ein Dialog: „Meine Fassung
   * behalten“ oder „Neu laden“. Fehler des Servers (zu groß, fremde Datei) kommen als Toast, die Fassung bleibt.
   */
  import { onDestroy, onMount } from 'svelte';
  import { beforeNavigate, goto } from '$app/navigation';
  import { page } from '$app/state';
  import { toast } from 'svelte-sonner';
  import { ArrowLeft, Blocks, Eye } from '@lucide/svelte';
  import { requireUser } from '#core/auth/auth.ts';
  import { csrfToken } from '#core/api/csrf.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import BlockEditor from '#core/editor/BlockEditor.svelte';
  import BlockPalette from '#core/editor/BlockPalette.svelte';
  import { coreMedia } from '#core/editor/media.ts';
  import { newBlock, type BlockDoc } from '#core/editor/schema.ts';
  import Hint from '#design/Hint.svelte';
  import PageShell from '#design/PageShell.svelte';
  import { Button } from '#design/ui/button/index.ts';
  import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '#design/ui/dialog/index.ts';
  import { Input } from '#design/ui/input/index.ts';
  import { Label } from '#design/ui/label/index.ts';
  import * as Sheet from '#design/ui/sheet/index.ts';
  import { LearnError, changeLesson, lessonPlace, loadLesson, saveContent, type Lesson } from '../api.ts';
  import { LessonSaver, type SaveState } from '../lib/saver.ts';

  const lessonId = $derived(page.params.id ?? '');

  let lesson = $state<Lesson | null>(null);
  let doc = $state<BlockDoc>({ schemaVersion: 1, content: [] });
  let missing = $state(false);
  let title = $state('');
  let summary = $state('');
  let saveState = $state<SaveState>('saved');
  let conflictOpen = $state(false);
  let paletteOpen = $state(false);
  let editor = $state<ReturnType<typeof BlockEditor> | null>(null);
  let saver = $state.raw<LessonSaver<BlockDoc> | null>(null);
  let conflictName = $state('');

  const media = $derived(lesson ? coreMedia(lessonPlace(lesson.id)) : undefined);

  onMount(() => void requireUser());

  async function load(id: string) {
    try {
      const loaded = await loadLesson(id);
      if (!loaded.editable) {
        missing = true;
        return;
      }
      lesson = loaded;
      // Eine leere Lektion beginnt mit einem leeren Absatz - man schreibt sofort los.
      doc = loaded.content.content.length ? loaded.content : { ...loaded.content, content: [newBlock('paragraph')] };
      title = loaded.title;
      summary = loaded.summary;
      saver = new LessonSaver<BlockDoc>(send, loaded.revision, loaded.content, onSaveState);
    } catch (error) {
      if (error instanceof LearnError && error.status === 404) missing = true;
      else toast.error(error instanceof Error ? error.message : String(error));
    }
  }

  $effect(() => {
    if (lessonId) void load(lessonId);
  });

  async function send(content: BlockDoc, revision: number) {
    try {
      const saved = await saveContent(lessonId, content, revision);
      return { ok: true, revision: saved.revision };
    } catch (error) {
      if (error instanceof LearnError && error.status === 409) {
        const data = error.data as { content: BlockDoc; revision: number; updated_by_name: string };
        return { ok: false, conflict: data };
      }
      const message = error instanceof Error ? error.message : String(error);
      // Einmal je Meldung als Toast mit dem Satz des Servers - die lokale Fassung bleibt.
      if (message !== lastError) toast.error(t('learn.save.failed'), { description: message });
      lastError = message;
      return { ok: false, error: message };
    }
  }

  let lastError = '';
  function onSaveState(state: SaveState) {
    saveState = state;
    if (state === 'conflict') {
      conflictName = saver?.conflict?.updated_by_name || '–';
      conflictOpen = true;
    }
    if (state === 'saved') lastError = '';
  }

  // Jede Änderung am Dokument: speichern nach der Pause.
  $effect(() => {
    const snapshot = $state.snapshot(doc) as BlockDoc;
    saver?.schedule(snapshot);
  });

  async function keepMine() {
    conflictOpen = false;
    await saver?.keepMine();
  }

  function takeTheirs() {
    const theirs = saver?.takeTheirs();
    if (theirs) doc = theirs;
    conflictOpen = false;
  }

  async function saveMeta(patch: { title?: string; summary?: string }) {
    if (!lesson) return;
    try {
      const changed = await changeLesson(lesson.id, patch);
      lesson.title = changed.title;
      lesson.summary = changed.summary;
    } catch (error) {
      toast.error(error instanceof Error ? error.message : String(error));
    }
  }

  async function setStatus(status: 'draft' | 'published') {
    if (!lesson) return;
    await saver?.flush();
    try {
      const changed = await changeLesson(lesson.id, { status });
      lesson.status = changed.status;
      toast.success(status === 'published' ? t('learn.status.publishedToast') : t('learn.status.draftToast'));
    } catch (error) {
      toast.error(error instanceof Error ? error.message : String(error));
    }
  }

  // Vor einem Seitenwechsel: erst speichern, dann gehen.
  beforeNavigate((navigation) => {
    if (!saver?.dirty || navigation.type === 'leave' || !navigation.to) return;
    navigation.cancel();
    const target = navigation.to.url;
    void saver.flush().then(() => {
      if (!saver?.dirty) void goto(target);
      else toast.error(t('learn.save.failed'));
    });
  });

  // Beim Schließen des Tabs: was noch fehlt, mit `keepalive` (bis 60 KB) - sonst fragt der Browser nach.
  function onpagehide() {
    if (!saver?.dirty || !lesson) return;
    const body = JSON.stringify({ content: $state.snapshot(doc), revision: saver.revision });
    if (body.length > 60_000) return;
    void fetch(`/api/learn/lessons/${lesson.id}/content`, {
      method: 'PUT', keepalive: true, credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() }, body
    });
  }

  function onbeforeunload(event: BeforeUnloadEvent) {
    if (!saver?.dirty) return;
    const size = JSON.stringify($state.snapshot(doc)).length;
    if (size > 60_000) event.preventDefault();
  }

  onDestroy(() => saver?.cancel());

  const stateLabel = $derived(
    {
      saved: t('learn.save.saved'),
      pending: t('learn.save.pending'),
      saving: t('learn.save.saving'),
      conflict: t('learn.save.conflict'),
      failed: t('learn.save.failedShort')
    }[saveState]
  );
  const stateDot = $derived(
    { saved: 'bg-success', pending: 'bg-muted-foreground/50', saving: 'bg-muted-foreground/50', conflict: 'bg-warning', failed: 'bg-destructive' }[saveState]
  );
</script>

<svelte:window {onpagehide} {onbeforeunload} />

<PageShell width="xl">
  {#if missing}
    <div class="space-y-8">
      <h1 class="text-2xl font-bold tracking-tight">{t('learn.lesson.missing')}</h1>
      <div class="rounded-lg border border-dashed bg-card p-4 text-sm text-muted-foreground sm:p-5">{t('learn.lesson.missingHint')}</div>
    </div>
  {:else if lesson}
    <div class="space-y-8" data-learn-editor>
      <div class="flex flex-wrap items-center justify-between gap-2">
        <div class="flex min-w-0 items-center gap-2">
          <Hint text={t('learn.backToCourse')}>
            <Button variant="ghost" size="icon" href="/learn/kurs/{lesson.course.id}" aria-label={t('learn.backToCourse')}><ArrowLeft /></Button>
          </Hint>
          <h1 class="truncate text-2xl font-bold tracking-tight">{lesson.title}</h1>
          <Hint text={stateLabel}>
            <span class="size-2 shrink-0 rounded-full {stateDot}" role="img" aria-label={stateLabel} data-save-state={saveState}></span>
          </Hint>
        </div>
        <div class="flex flex-wrap items-center gap-2">
          <Hint text={t('learn.preview')}>
            <Button variant="ghost" size="icon" href="/learn/lektion/{lesson.id}" aria-label={t('learn.preview')}><Eye /></Button>
          </Hint>
          <Button variant="outline" class="lg:hidden" onclick={() => (paletteOpen = true)}><Blocks />{t('learn.palette')}</Button>
          {#if lesson.status === 'published'}
            <Button variant="outline" onclick={() => setStatus('draft')}>{t('learn.status.unpublish')}</Button>
          {:else}
            <Button onclick={() => setStatus('published')} data-testid="learn-publish">{t('learn.status.publish')}</Button>
          {/if}
        </div>
      </div>

      <div class="grid items-start gap-4 lg:grid-cols-[minmax(0,1fr)_16rem]">
        <div class="space-y-4">
          <section class="space-y-4 rounded-lg border bg-card p-4 sm:p-5">
            <div class="grid gap-4 sm:grid-cols-2">
              <div class="space-y-1.5">
                <Label for="learn-title">{t('learn.field.title')}</Label>
                <Input id="learn-title" bind:value={title} maxlength={200} onblur={() => title.trim() && title !== lesson?.title && saveMeta({ title: title.trim() })} />
              </div>
              <div class="space-y-1.5">
                <Label for="learn-summary">{t('learn.field.summary')}</Label>
                <Input id="learn-summary" bind:value={summary} maxlength={500} onblur={() => summary !== lesson?.summary && saveMeta({ summary })} />
              </div>
            </div>
          </section>
          <section class="rounded-lg border bg-card p-4 sm:p-5">
            <BlockEditor bind:this={editor} bind:doc {media} label={t('learn.lesson.content')} />
          </section>
        </div>
        <aside class="rounded-lg border bg-card p-4 max-lg:hidden sm:p-5 lg:sticky lg:top-4">
          <div class="space-y-4">
            <h2 class="text-sm font-medium">{t('learn.palette')}</h2>
            <BlockPalette {media} oninsert={(block) => editor?.insert(block)} />
          </div>
        </aside>
      </div>
    </div>
  {/if}
</PageShell>

<Sheet.Root bind:open={paletteOpen}>
  <Sheet.Content side="right" class="w-full overflow-y-auto sm:max-w-sm">
    <Sheet.Header><Sheet.Title>{t('learn.palette')}</Sheet.Title></Sheet.Header>
    <div class="px-4 pb-4">
      <BlockPalette {media} oninsert={(block) => ((paletteOpen = false), editor?.insert(block))} />
    </div>
  </Sheet.Content>
</Sheet.Root>

<Dialog bind:open={conflictOpen}>
  <DialogContent class="sm:max-w-md">
    <DialogHeader>
      <DialogTitle>{t('learn.conflict.title')}</DialogTitle>
      <DialogDescription>{t('learn.conflict.hint', { name: conflictName })}</DialogDescription>
    </DialogHeader>
    <DialogFooter>
      <Button variant="outline" onclick={takeTheirs}>{t('learn.conflict.reload')}</Button>
      <Button onclick={keepMine} data-testid="learn-keep-mine">{t('learn.conflict.keepMine')}</Button>
    </DialogFooter>
  </DialogContent>
</Dialog>
