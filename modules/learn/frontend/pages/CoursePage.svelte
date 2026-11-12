<script lang="ts">
  /**
   * Ein Kurs (`docs/module/learn/roadmap/v0-1/bauplan.md#seiten`).
   *
   * - **Wer bearbeiten darf:** Kurs-Manager - Module mit ihren Lektionen, Ziehen zum Ordnen (Maus; Alt + Pfeil am
   *   Griff; Knöpfe hoch/runter am Handy), Lektion in ein anderes Modul, Status als Punkt, Teilen, Löschen mit
   *   Rückfrage. Die Reihenfolge schreibt der Server (`…/move`), danach wird der Baum neu geladen.
   * - **Lernende:** dieselbe Seite als Inhaltsverzeichnis mit Haken, ohne Bearbeiten.
   */
  import { onMount } from 'svelte';
  import { page } from '$app/state';
  import { goto } from '$app/navigation';
  import { toast } from 'svelte-sonner';
  import { ArrowDown, ArrowUp, Check, FolderInput, GripVertical, Pencil, Plus, Share2, Trash2 } from '@lucide/svelte';
  import { requireUser } from '#core/auth/auth.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { dropIndex, keyIndex } from '#core/design/reorder.ts';
  import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
  import ShareDialog from '#core/platform/sharing/ShareDialog.svelte';
  import Hint from '#design/Hint.svelte';
  import PageShell from '#design/PageShell.svelte';
  import { Button } from '#design/ui/button/index.ts';
  import { Input } from '#design/ui/input/index.ts';
  import * as DropdownMenu from '#design/ui/dropdown-menu/index.ts';
  import {
    LearnError, changeCourse, createLesson, createModule, deleteCourse, deleteLesson, deleteModule, loadTree,
    moveLesson, moveModule, renameModule, type LessonRow, type ModuleRow, type Tree
  } from '../api.ts';
  import NameDialog from '../components/NameDialog.svelte';
  import { refresh } from '../lib/state.svelte.ts';

  const courseId = $derived(page.params.id ?? '');

  let tree = $state<Tree | null>(null);
  let missing = $state(false);
  let query = $state('');
  let sharing = $state(false);
  let naming = $state<{ kind: 'course' | 'module' | 'renameModule' | 'lesson'; id?: string; value?: string } | null>(null);
  let dragging = $state<{ lesson: string; module: string; index: number } | null>(null);
  let dropAt = $state<{ module: string; index: number; after: boolean } | null>(null);
  let announcement = $state('');

  const editable = $derived(Boolean(tree?.course.editable));
  const needle = $derived(query.trim().toLowerCase());
  const shown = (lesson: LessonRow) => !needle || lesson.title.toLowerCase().includes(needle);

  onMount(() => void requireUser());

  async function load() {
    try {
      tree = await loadTree(courseId);
      missing = false;
    } catch (error) {
      if (error instanceof LearnError && error.status === 404) missing = true;
      else toast.error(error instanceof Error ? error.message : String(error));
    }
  }

  $effect(() => {
    if (courseId) void load();
  });

  async function run(action: () => Promise<unknown>, after?: () => Promise<void>): Promise<boolean> {
    try {
      await action();
      await load();
      await after?.();
      return true;
    } catch (error) {
      toast.error(error instanceof Error ? error.message : String(error));
      await load();
      return false;
    }
  }

  async function removeCourse() {
    if (!tree) return;
    const ok = await confirmAction({
      title: t('learn.course.delete'), description: t('learn.course.deleteHint', { title: tree.course.title }),
      confirmLabel: t('common.delete'), destructive: true
    });
    if (ok && (await run(() => deleteCourse(courseId), refresh))) await goto('/learn');
  }

  async function removeModule(module: ModuleRow) {
    const ok = await confirmAction({
      title: t('learn.module.delete'), description: t('learn.module.deleteHint', { title: module.title }),
      confirmLabel: t('common.delete'), destructive: true
    });
    if (ok) await run(() => deleteModule(module.id));
  }

  async function removeLesson(lesson: LessonRow) {
    const ok = await confirmAction({
      title: t('learn.lesson.delete'), description: t('learn.lesson.deleteHint', { title: lesson.title }),
      confirmLabel: t('common.delete'), destructive: true
    });
    if (ok) await run(() => deleteLesson(lesson.id));
  }

  async function shiftModule(index: number, to: number) {
    if (!tree || to < 0 || to >= tree.modules.length) return;
    const module = tree.modules[index];
    if (await run(() => moveModule(module.id, to))) announcement = t('learn.moved', { n: to + 1, count: tree?.modules.length ?? 0 });
  }

  async function shiftLesson(lesson: LessonRow, to: number, module = lesson.module) {
    const target = tree?.modules.find((m) => m.id === module);
    if (!target || to < 0) return;
    if (await run(() => moveLesson(lesson.id, to, module === lesson.module ? undefined : module))) {
      announcement = t('learn.moved', { n: to + 1, count: target.lessons.length + (module === lesson.module ? 0 : 1) });
    }
  }

  function lessonKey(event: KeyboardEvent, lesson: LessonRow, index: number, count: number) {
    if (!event.altKey) return;
    const to = keyIndex(event.key, index, count);
    if (to === null) return;
    event.preventDefault();
    void shiftLesson(lesson, to);
  }

  function ondragover(event: DragEvent, module: string, index: number) {
    if (!dragging) return;
    event.preventDefault();
    const box = (event.currentTarget as HTMLElement).getBoundingClientRect();
    dropAt = { module, index, after: event.clientY > box.top + box.height / 2 };
  }

  function ondrop(event: DragEvent) {
    event.preventDefault();
    const from = dragging;
    const at = dropAt;
    dragging = null;
    dropAt = null;
    if (!from || !at || !tree) return;
    const lesson = tree.modules.flatMap((m) => m.lessons).find((l) => l.id === from.lesson);
    if (!lesson) return;
    if (at.module === from.module) {
      const to = dropIndex(from.index, at.index, at.after);
      if (to !== null) void shiftLesson(lesson, to);
    } else {
      void shiftLesson(lesson, at.index + (at.after ? 1 : 0), at.module);
    }
  }

  async function submitName(name: string): Promise<boolean> {
    const current = naming;
    if (!current || !tree) return false;
    if (current.kind === 'course') return run(() => changeCourse(courseId, { title: name }), refresh);
    if (current.kind === 'module') return run(() => createModule(courseId, name));
    if (current.kind === 'renameModule' && current.id) return run(() => renameModule(current.id!, name));
    if (current.kind === 'lesson' && current.id) {
      try {
        const lesson = await createLesson(current.id, name);
        await goto(`/learn/lektion/${lesson.id}/bearbeiten`);
        return true;
      } catch (error) {
        toast.error(error instanceof Error ? error.message : String(error));
        return false;
      }
    }
    return false;
  }

  const lessonHref = (lesson: LessonRow) => (editable ? `/learn/lektion/${lesson.id}/bearbeiten` : `/learn/lektion/${lesson.id}`);
</script>

<PageShell>
  {#if missing}
    <div class="space-y-8">
      <h1 class="text-2xl font-bold tracking-tight">{t('learn.course.missing')}</h1>
      <div class="rounded-lg border border-dashed bg-card p-4 text-sm text-muted-foreground sm:p-5">{t('learn.course.missingHint')}</div>
    </div>
  {:else if tree}
    <div class="space-y-8" data-learn-course-page>
      <div class="flex flex-wrap items-start justify-between gap-2">
        <div class="min-w-0 space-y-1.5">
          <div class="flex items-center gap-1">
            <h1 class="text-2xl font-bold tracking-tight">{tree.course.title}</h1>
            {#if editable}
              <Hint text={t('learn.rename')}>
                <Button variant="ghost" size="icon-sm" aria-label={t('learn.rename')}
                        onclick={() => (naming = { kind: 'course', value: tree?.course.title })}><Pencil /></Button>
              </Hint>
            {/if}
          </div>
          {#if tree.course.summary}<p class="text-sm text-muted-foreground">{tree.course.summary}</p>{/if}
        </div>
        {#if editable}
          <div class="flex flex-wrap gap-2">
            {#if tree.course.owner}
              <Hint text={t('learn.course.share')}>
                <Button variant="ghost" size="icon" aria-label={t('learn.course.share')} onclick={() => (sharing = true)}><Share2 /></Button>
              </Hint>
              <Hint text={t('learn.course.delete')}>
                <Button variant="ghost" size="icon" aria-label={t('learn.course.delete')} onclick={removeCourse}><Trash2 /></Button>
              </Hint>
            {/if}
            <Button onclick={() => (naming = { kind: 'module' })} data-testid="learn-new-module"><Plus />{t('learn.module.new')}</Button>
          </div>
        {/if}
      </div>

      {#if tree.modules.length}
        <Input type="search" class="max-w-sm" bind:value={query} placeholder={t('learn.search')} aria-label={t('learn.search')} />
      {/if}

      {#if !tree.modules.length}
        <div class="rounded-lg border border-dashed bg-card p-4 text-sm text-muted-foreground sm:p-5">
          {editable ? t('learn.course.emptyAuthor') : t('learn.course.empty')}
        </div>
      {/if}

      {#each tree.modules as module, moduleIndex (module.id)}
        <section class="space-y-4 rounded-lg border bg-card p-4 sm:p-5" data-learn-module={module.id}>
          <div class="flex items-center justify-between gap-2">
            <h2 class="text-sm font-medium">{module.title}</h2>
            {#if editable}
              <div class="flex items-center">
                <Hint text={t('learn.moveUp')}>
                  <Button variant="ghost" size="icon-xs" aria-label={t('learn.moveUp')} disabled={moduleIndex === 0}
                          onclick={() => shiftModule(moduleIndex, moduleIndex - 1)}><ArrowUp /></Button>
                </Hint>
                <Hint text={t('learn.moveDown')}>
                  <Button variant="ghost" size="icon-xs" aria-label={t('learn.moveDown')} disabled={moduleIndex === tree.modules.length - 1}
                          onclick={() => shiftModule(moduleIndex, moduleIndex + 1)}><ArrowDown /></Button>
                </Hint>
                <Hint text={t('learn.rename')}>
                  <Button variant="ghost" size="icon-xs" aria-label={t('learn.rename')}
                          onclick={() => (naming = { kind: 'renameModule', id: module.id, value: module.title })}><Pencil /></Button>
                </Hint>
                <Hint text={t('learn.module.delete')}>
                  <Button variant="ghost" size="icon-xs" aria-label={t('learn.module.delete')} onclick={() => removeModule(module)}><Trash2 /></Button>
                </Hint>
              </div>
            {/if}
          </div>

          <ul class="divide-y" role="list" aria-label={module.title}
              ondragover={(event) => module.lessons.length === 0 && ondragover(event, module.id, 0)} {ondrop}>
            {#each module.lessons as lesson, index (lesson.id)}
              {#if shown(lesson)}
                <li
                  class="flex items-center gap-2 py-2 {dropAt?.module === module.id && dropAt.index === index ? (dropAt.after ? 'shadow-[0_2px_0_0_var(--color-primary)]' : 'shadow-[0_-2px_0_0_var(--color-primary)]') : ''} {dragging?.lesson === lesson.id ? 'opacity-50' : ''}"
                  data-learn-lesson={lesson.id}
                  draggable={dragging?.lesson === lesson.id}
                  ondragover={(event) => ondragover(event, module.id, index)}
                  {ondrop}
                  ondragend={() => ((dragging = null), (dropAt = null))}
                >
                  {#if editable}
                    <Hint text={t('learn.handle')}>
                      <Button variant="ghost" size="icon-xs" class="cursor-grab max-sm:hidden" aria-label={t('learn.handle')}
                              onpointerdown={() => (dragging = { lesson: lesson.id, module: module.id, index })}
                              onpointerup={() => dropAt === null && (dragging = null)}
                              onkeydown={(event: KeyboardEvent) => lessonKey(event, lesson, index, module.lessons.length)}>
                        <GripVertical />
                      </Button>
                    </Hint>
                    <span class="flex sm:hidden">
                      <Button variant="ghost" size="icon-xs" aria-label={t('learn.moveUp')} disabled={index === 0} onclick={() => shiftLesson(lesson, index - 1)}><ArrowUp /></Button>
                      <Button variant="ghost" size="icon-xs" aria-label={t('learn.moveDown')} disabled={index === module.lessons.length - 1} onclick={() => shiftLesson(lesson, index + 1)}><ArrowDown /></Button>
                    </span>
                    <Hint text={lesson.status === 'published' ? t('learn.status.published') : t('learn.status.draft')}>
                      <span class="size-2 shrink-0 rounded-full {lesson.status === 'published' ? 'bg-success' : 'bg-muted-foreground/40'}"
                            role="img" aria-label={lesson.status === 'published' ? t('learn.status.published') : t('learn.status.draft')}></span>
                    </Hint>
                  {:else}
                    <span class="grid size-4 shrink-0 place-items-center rounded-full border {lesson.done ? 'border-primary bg-primary text-primary-foreground' : ''}"
                          role="img" aria-label={lesson.done ? t('learn.done') : t('learn.open')}>
                      {#if lesson.done}<Check class="size-3" />{/if}
                    </span>
                  {/if}
                  <a href={lessonHref(lesson)} class="min-w-0 flex-1 truncate text-sm hover:underline">{lesson.title}</a>
                  {#if editable}
                    <DropdownMenu.Root>
                      <DropdownMenu.Trigger>
                        {#snippet child({ props })}
                          <Button {...props} variant="ghost" size="icon-xs" aria-label={t('learn.lesson.moveTo')}><FolderInput /></Button>
                        {/snippet}
                      </DropdownMenu.Trigger>
                      <DropdownMenu.Content align="end">
                        {#each tree.modules.filter((m) => m.id !== module.id) as other (other.id)}
                          <DropdownMenu.Item onclick={() => shiftLesson(lesson, other.lessons.length, other.id)}>{other.title}</DropdownMenu.Item>
                        {:else}
                          <DropdownMenu.Item disabled>{t('learn.lesson.noOtherModule')}</DropdownMenu.Item>
                        {/each}
                      </DropdownMenu.Content>
                    </DropdownMenu.Root>
                    <Hint text={t('learn.lesson.delete')}>
                      <Button variant="ghost" size="icon-xs" aria-label={t('learn.lesson.delete')} onclick={() => removeLesson(lesson)}><Trash2 /></Button>
                    </Hint>
                  {/if}
                </li>
              {/if}
            {:else}
              <li class="py-2 text-sm text-muted-foreground">{t('learn.module.empty')}</li>
            {/each}
          </ul>

          {#if editable}
            <Button variant="ghost" size="sm" class="text-muted-foreground" onclick={() => (naming = { kind: 'lesson', id: module.id })}>
              <Plus />{t('learn.lesson.new')}
            </Button>
          {/if}
        </section>
      {/each}
      <div class="sr-only" aria-live="polite">{announcement}</div>
    </div>
  {/if}
</PageShell>

{#if sharing && tree}
  <ShareDialog table="learn_course" id={tree.course.id} name={tree.course.title} onClose={() => (sharing = false)} />
{/if}

{#if naming}
  <NameDialog
    title={naming.kind === 'module' ? t('learn.module.new') : naming.kind === 'lesson' ? t('learn.lesson.new') : t('learn.rename')}
    label={t('learn.field.title')}
    confirm={naming.kind === 'module' || naming.kind === 'lesson' ? t('learn.create') : t('common.save')}
    value={naming.value ?? ''}
    onsubmit={(name) => submitName(name)}
    onclose={() => (naming = null)}
  />
{/if}
