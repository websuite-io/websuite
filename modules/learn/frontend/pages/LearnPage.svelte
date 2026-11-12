<script lang="ts">
  /**
   * Learn – die Übersicht: Akademien mit den Kursen, die das Konto sieht, und dem eigenen Fortschritt
   * (`docs/module/learn/roadmap/v0-1/bauplan.md#seiten`). Autoren legen hier Akademien und Kurse an.
   */
  import { onMount } from 'svelte';
  import { goto } from '$app/navigation';
  import { toast } from 'svelte-sonner';
  import { Plus } from '@lucide/svelte';
  import { requireUser } from '#core/auth/auth.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import PageShell from '#design/PageShell.svelte';
  import { Button } from '#design/ui/button/index.ts';
  import { createAcademy, createCourse } from '../api.ts';
  import NameDialog from '../components/NameDialog.svelte';
  import { learn, refresh } from '../lib/state.svelte.ts';

  let dialog = $state<'academy' | 'course' | null>(null);

  onMount(() => void requireUser());

  const visible = $derived(learn.academies.filter((academy) => academy.courses.length || learn.author));

  async function newAcademy(title: string) {
    try {
      await createAcademy(title);
      await refresh();
      return true;
    } catch (error) {
      toast.error(error instanceof Error ? error.message : String(error));
      return false;
    }
  }

  async function newCourse(title: string, academy: string) {
    try {
      const course = await createCourse(academy, title);
      await refresh();
      await goto(`/learn/kurs/${course.id}`);
      return true;
    } catch (error) {
      toast.error(error instanceof Error ? error.message : String(error));
      return false;
    }
  }
</script>

<PageShell>
  <div class="space-y-8" data-learn-overview>
    <div class="flex flex-wrap items-center justify-between gap-2">
      <h1 class="text-2xl font-bold tracking-tight">{t('learn.title')}</h1>
      {#if learn.author}
        <div class="flex gap-2">
          {#if learn.academies.length}
            <Button variant="outline" onclick={() => (dialog = 'academy')}><Plus />{t('learn.academy.new')}</Button>
            <Button onclick={() => (dialog = 'course')} data-testid="learn-new-course"><Plus />{t('learn.course.new')}</Button>
          {:else}
            <Button onclick={() => (dialog = 'academy')} data-testid="learn-new-academy"><Plus />{t('learn.academy.new')}</Button>
          {/if}
        </div>
      {/if}
    </div>

    {#if learn.error}
      <p class="text-sm text-destructive" role="alert">{t('learn.loadFailed')} {learn.error}</p>
    {:else if learn.loaded && !visible.length}
      <div class="rounded-lg border border-dashed bg-card p-4 text-sm text-muted-foreground sm:p-5">
        {learn.author ? t('learn.emptyAuthor') : t('learn.empty')}
      </div>
    {:else}
      {#each visible as academy (academy.id)}
        <section class="space-y-4">
          <h2 class="text-lg font-semibold tracking-tight">{academy.title}</h2>
          {#if academy.courses.length}
            <div class="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {#each academy.courses as course (course.id)}
                <a href="/learn/kurs/{course.id}" data-learn-course={course.id}
                   class="block space-y-1.5 rounded-lg border bg-card p-4 transition-colors hover:bg-accent/40 sm:p-5">
                  <h3 class="text-sm font-medium">{course.title}</h3>
                  {#if course.summary}<p class="line-clamp-2 text-sm text-muted-foreground">{course.summary}</p>{/if}
                  <p class="text-xs text-muted-foreground">
                    {course.lessons ? t('learn.course.lessons', { done: course.done, count: course.lessons }) : t('learn.course.noLessons')}
                  </p>
                </a>
              {/each}
            </div>
          {:else}
            <div class="rounded-lg border border-dashed bg-card p-4 text-sm text-muted-foreground sm:p-5">{t('learn.academy.empty')}</div>
          {/if}
        </section>
      {/each}
    {/if}
  </div>
</PageShell>

{#if dialog === 'academy'}
  <NameDialog title={t('learn.academy.new')} label={t('learn.field.title')} confirm={t('learn.create')}
              onsubmit={(name) => newAcademy(name)} onclose={() => (dialog = null)} />
{:else if dialog === 'course'}
  <NameDialog title={t('learn.course.new')} label={t('learn.field.title')} confirm={t('learn.create')}
              choices={learn.academies.map((a) => ({ value: a.id, label: a.title }))} choiceLabel={t('learn.academy.label')}
              onsubmit={(name, academy) => newCourse(name, academy)} onclose={() => (dialog = null)} />
{/if}
