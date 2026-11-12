<script lang="ts">
  /**
   * Eine Lektion lernen - nach dem verbindlichen Wireframe (`docs/module/learn/index.md#lektion-lernen`):
   * links Titel und Blöcke (`BlockView`), rechts das Modul mit einer Karte je Lektion (Vorschaubild = erstes Bild),
   * die aktuelle hervorgehoben, darunter voriges/nächstes Modul; die rechte Spalte läuft mit. Am Handy steht die
   * Navigation unter dem Inhalt. „Als erledigt markieren“ gilt für das eigene Konto.
   */
  import { onMount } from 'svelte';
  import { page } from '$app/state';
  import { toast } from 'svelte-sonner';
  import { ArrowLeft, ArrowRight, Check, ImageIcon, Pencil } from '@lucide/svelte';
  import { requireUser } from '#core/auth/auth.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import BlockView from '#core/editor/BlockView.svelte';
  import { coreMedia } from '#core/editor/media.ts';
  import Hint from '#design/Hint.svelte';
  import PageShell from '#design/PageShell.svelte';
  import { Button } from '#design/ui/button/index.ts';
  import { LearnError, lessonPlace, loadLesson, loadTree, markDone, type Lesson, type ModuleRow } from '../api.ts';
  import { refresh } from '../lib/state.svelte.ts';

  const lessonId = $derived(page.params.id ?? '');

  let lesson = $state<Lesson | null>(null);
  let module = $state<ModuleRow | null>(null);
  let missing = $state(false);
  let busy = $state(false);

  onMount(() => void requireUser());

  async function load(id: string) {
    try {
      lesson = await loadLesson(id);
      missing = false;
      const tree = await loadTree(lesson.course.id);
      module = tree.modules.find((m) => m.id === lesson?.module.id) ?? null;
    } catch (error) {
      if (error instanceof LearnError && error.status === 404) missing = true;
      else toast.error(error instanceof Error ? error.message : String(error));
    }
  }

  $effect(() => {
    if (lessonId) void load(lessonId);
  });

  const media = $derived(lesson ? coreMedia(lessonPlace(lesson.id)) : undefined);
  const thumb = (id: string, image: string | null) => (image ? coreMedia(lessonPlace(id)).url(image) : null);

  async function toggleDone() {
    if (!lesson || busy) return;
    busy = true;
    const done = !lesson.done;
    try {
      await markDone(lesson.id, done);
      lesson.done = done;
      if (module) module.lessons = module.lessons.map((l) => (l.id === lesson?.id ? { ...l, done } : l));
      void refresh();
    } catch (error) {
      toast.error(error instanceof Error ? error.message : String(error));
    } finally {
      busy = false;
    }
  }
</script>

<PageShell width="xl">
  {#if missing}
    <div class="space-y-8">
      <h1 class="text-2xl font-bold tracking-tight">{t('learn.lesson.missing')}</h1>
      <div class="rounded-lg border border-dashed bg-card p-4 text-sm text-muted-foreground sm:p-5">{t('learn.lesson.missingLearner')}</div>
    </div>
  {:else if lesson}
    <div class="grid items-start gap-8 lg:grid-cols-[minmax(0,1fr)_18rem]" data-learn-lesson-page>
      <article class="space-y-8">
        <div class="flex flex-wrap items-start justify-between gap-2">
          <div class="min-w-0 space-y-1.5">
            <a href="/learn/kurs/{lesson.course.id}" class="text-sm text-muted-foreground hover:underline">{lesson.course.title}</a>
            <h1 class="text-2xl font-bold tracking-tight">{lesson.title}</h1>
          </div>
          {#if lesson.editable}
            <Hint text={t('learn.edit')}>
              <Button variant="ghost" size="icon" href="/learn/lektion/{lesson.id}/bearbeiten" aria-label={t('learn.edit')}><Pencil /></Button>
            </Hint>
          {/if}
        </div>
        <section class="rounded-lg border bg-card p-4 sm:p-5">
          <BlockView doc={lesson.content} {media} />
        </section>
        <div class="flex flex-wrap items-center justify-between gap-2">
          <Button variant={lesson.done ? 'outline' : 'default'} onclick={toggleDone} disabled={busy} data-testid="learn-done">
            <Check />{lesson.done ? t('learn.markOpen') : t('learn.markDone')}
          </Button>
          <div class="flex gap-2">
            {#if lesson.previous}
              <Button variant="outline" href="/learn/lektion/{lesson.previous.id}"><ArrowLeft />{t('learn.previous')}</Button>
            {/if}
            {#if lesson.next}
              <Button variant="outline" href="/learn/lektion/{lesson.next.id}" data-testid="learn-next">{t('learn.next')}<ArrowRight /></Button>
            {/if}
          </div>
        </div>
      </article>

      <aside class="space-y-4 rounded-lg border bg-card p-4 sm:p-5 lg:sticky lg:top-4" aria-label={t('learn.module.lessons')}>
        <h2 class="text-sm font-medium">{lesson.module.title}</h2>
        <ul class="space-y-2" role="list">
          {#each module?.lessons ?? [] as item (item.id)}
            {@const image = thumb(item.id, item.image)}
            <li>
              <a href="/learn/lektion/{item.id}" aria-current={item.id === lesson.id ? 'page' : undefined}
                 class="flex items-center gap-3 rounded-md border p-2 transition-colors hover:bg-accent/40 {item.id === lesson.id ? 'border-primary bg-primary/5' : 'bg-muted/40'}">
                <span class="grid size-12 shrink-0 place-items-center overflow-hidden rounded bg-muted text-muted-foreground">
                  {#if image}<img src={image} alt="" class="size-full object-cover" loading="lazy" />{:else}<ImageIcon class="size-4" />{/if}
                </span>
                <span class="min-w-0 flex-1">
                  <span class="block truncate text-sm">{item.title}</span>
                  {#if item.summary}<span class="block truncate text-xs text-muted-foreground">{item.summary}</span>{/if}
                </span>
                {#if item.done}
                  <Check class="size-4 shrink-0 text-primary" aria-label={t('learn.done')} />
                {/if}
              </a>
            </li>
          {/each}
        </ul>
        <div class="flex flex-wrap justify-between gap-2">
          {#if lesson.previous_module}
            <Button variant="ghost" size="sm" href={lesson.previous_module.lesson ? `/learn/lektion/${lesson.previous_module.lesson}` : `/learn/kurs/${lesson.course.id}`}><ArrowLeft />{t('learn.previousModule')}</Button>
          {:else}<span></span>{/if}
          {#if lesson.next_module}
            <Button variant="ghost" size="sm" href={lesson.next_module.lesson ? `/learn/lektion/${lesson.next_module.lesson}` : `/learn/kurs/${lesson.course.id}`} data-testid="learn-next-module">{t('learn.nextModule')}<ArrowRight /></Button>
          {/if}
        </div>
      </aside>
    </div>
  {/if}
</PageShell>
