<script lang="ts">
  /**
   * Die Seitenleiste von Learn: je Akademie eine Gruppe mit ihren Kursen. Autoren ordnen die Kurse durch Ziehen
   * (Maus, Alt + Pfeil, Menü) - der Server schreibt die Reihenfolge (`/api/learn/courses/<id>/move`).
   */
  import type { Snippet } from 'svelte';
  import { onMount } from 'svelte';
  import { page } from '$app/state';
  import { toast } from 'svelte-sonner';
  import { BookOpen, GraduationCap } from '@lucide/svelte';
  import AppSidebarLayout from '#core/shell/AppSidebarLayout.svelte';
  import type { SideGroup } from '#core/shell/sideList.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { moveCourse } from '../api.ts';
  import { learn, refresh } from '../lib/state.svelte.ts';

  let { children }: { children: Snippet } = $props();

  onMount(() => void refresh());

  async function reorder(academyIndex: number, from: number, to: number) {
    const course = learn.academies[academyIndex]?.courses[from];
    if (!course) return;
    const courses = [...learn.academies[academyIndex].courses];
    courses.splice(to, 0, ...courses.splice(from, 1));
    learn.academies[academyIndex].courses = courses;
    try {
      await moveCourse(course.id, to);
    } catch (error) {
      toast.error(error instanceof Error ? error.message : String(error));
    }
    await refresh();
  }

  const groups: SideGroup[] = $derived([
    { items: [{ id: 'overview', label: t('learn.nav.overview'), href: '/learn', icon: GraduationCap }] },
    ...learn.academies
      .map((academy, index) => ({ academy, index }))
      .filter(({ academy }) => academy.courses.length)
      .map(({ academy, index }) => ({
        id: academy.id,
        label: academy.title,
        items: academy.courses.map((course) => ({
          id: course.id,
          label: course.title,
          href: `/learn/kurs/${course.id}`,
          icon: BookOpen
        })),
        onreorder: learn.author ? (from: number, to: number) => reorder(index, from, to) : undefined
      }))
  ]);
  const activeId = $derived(page.url.pathname.match(/^\/learn\/kurs\/([^/]+)/)?.[1] ?? (page.url.pathname === '/learn' ? 'overview' : null));
</script>

<AppSidebarLayout title={t('learn.title')} {groups} {activeId}>
  {@render children()}
</AppSidebarLayout>
