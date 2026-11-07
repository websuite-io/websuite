<script lang="ts">
  import { loadLearning, saveLearning } from '#modules/scripts/frontend/lib/scriptLearning.ts';
  import { language, t } from '#core/i18n/i18n.svelte.ts';
  import { onMount } from 'svelte';
  import { page } from '$app/state';
  import { db } from '#core/api/db.ts';
  import { currentUser, requireUser } from '#core/auth/auth.ts';
  import { goto } from '$app/navigation';
  import { sectionName, type Script, type ScriptSection, type LearningProgress } from '#modules/scripts/frontend/types.ts';
  import { BookOpen, CheckCircle, AlertCircle, Clock, Keyboard, Mic, GitBranch } from '@lucide/svelte';
  import { buildTree, loadBranches } from '#modules/scripts/frontend/lib/scriptTree.ts';
  import { countVariants, formatVariantCount, type VariantCount } from '#modules/scripts/frontend/lib/variants.ts';
  import { loadProgressMap } from '#modules/scripts/frontend/lib/progressStore.ts';
  import {
    isMastered,
    levelFor,
    LEVEL_TONE,
    type LevelTone,
    type ProgressLevel,
    type SectionScores
  } from '#modules/scripts/frontend/lib/progressLevels.ts';
  import { isDue, overdueDays } from '#modules/scripts/frontend/lib/review.ts';
  import { loadStumblesForSections, type Stumble } from '#modules/scripts/frontend/lib/mistakes.ts';
  import RecordingsList from '#modules/scripts/frontend/components/RecordingsList.svelte';
  import ScriptVersions from '#modules/scripts/frontend/components/ScriptVersions.svelte';

  interface SectionWithProgress extends ScriptSection {
    reliability_score: number;
    speech_score: number;
    /** The weaker side - a passage is only as far along as that. */
    weakest: number;
    due: boolean;
    overdue: number;
  }

  let script: Script | null = null;
  let sections: SectionWithProgress[] = [];
  /** Words that went wrong more than once, per passage. */
  let stumbles = new Map<string, Stumble[]>();
  let loading = true;
  /** Wie viele Gesprächsverläufe das Skript hat - nur gezeigt, wenn es sich verzweigt. */
  let variantCount: VariantCount | null = null;

  $: scriptId = page.params.id;

  onMount(async () => {
    if (!(await requireUser())) return;

    await loadScript();
    loading = false;
  });

  async function loadScript() {
    const { data: scriptData, error: scriptError } = await db
      .from('scripts')
      .select('*')
      .eq('id', scriptId)
      .eq('user_id', $currentUser!.id)
      .maybeSingle();

    if (scriptError || !scriptData) {
      goto('/scripts');
      return;
    }

    script = scriptData;

    const { data: sectionsData } = await db
      .from('script_sections')
      .select('*')
      .eq('script_id', scriptId)
      .order('section_order');

    if (sectionsData) {
      // One request for the whole script instead of one per passage.
      const progressMap = await loadProgressMap(
        $currentUser!.id,
        sectionsData.map((section) => section.id)
      );
      const now = new Date();

      const sectionsWithProgress = sectionsData.map((section) => {
        const row = progressMap.get(section.id) ?? null;
        const typed = row?.reliability_score ?? 0;
        const spoken = row?.speech_score ?? 0;

        return {
          ...section,
          reliability_score: typed,
          speech_score: spoken,
          weakest: Math.min(typed, spoken),
          due: isDue(row ?? {}, now),
          overdue: overdueDays(row ?? {}, now)
        };
      });

      sections = sectionsWithProgress;
      stumbles = await loadStumblesForSections($currentUser!.id, sectionsData);

      const tree = buildTree(script, sectionsData, await loadBranches(scriptId!));
      variantCount = tree.hasForks ? countVariants(tree) : null;

      // Mastered now means both sides, not just the typed one. Being able to
      // write a script out is not the skill this app is for.
      const scores: SectionScores[] = sectionsWithProgress.map((s) => ({
        typed: s.reliability_score,
        spoken: s.speech_score
      }));
      const allSectionsMastered = isMastered(scores);

      // Je Konto (`script_learning`) - ein geteiltes Skript lernt jeder selbst.
      if (allSectionsMastered && !(await loadLearning(scriptId!)).mastery_achieved) {
        await saveLearning(scriptId!, { mastery_achieved: true });
        if (script) {
          script.mastery_achieved = true;
        }
      }
    }
  }

  /**
   * Die vier Bedeutungen als Punkt.
   *
   * Ausgeschrieben und nicht zusammengesetzt: Tailwind liest den Quelltext,
   * ein `bg-${tone}-subtle` stünde am Ende in keiner Stylesheet-Zeile.
   */
  const DOT_CLASS: Record<LevelTone, string> = {
    destructive: 'bg-destructive',
    warning: 'bg-warning',
    info: 'bg-info',
    success: 'bg-success'
  };

  function scoreDot(score: number): string {
    return DOT_CLASS[LEVEL_TONE[levelFor(score)]];
  }

  /**
   * Die vier Stufen als Liste.
   *
   * Vorher standen hier vier fast gleiche Karten untereinander im Markup -
   * und genau dort hatten sich vierundzwanzig feste Farbklassen eingenistet.
   * Die Schwellen kommen jetzt aus `levelFor`, also aus derselben Quelle wie
   * überall sonst.
   */
  const TIERS: { level: ProgressLevel; labelKey: string; icon: typeof CheckCircle }[] = [
    { level: 'mastered', labelKey: 'scripts.e.overview.tierMastered', icon: CheckCircle },
    { level: 'advanced', labelKey: 'scripts.e.overview.tierAdvanced', icon: CheckCircle },
    { level: 'started', labelKey: 'scripts.e.overview.tierStarted', icon: Clock },
    { level: 'new', labelKey: 'scripts.e.overview.tierNew', icon: AlertCircle }
  ];
</script>

<svelte:head>
  <title>{t('scripts.e.overview.pageTitle', { title: script?.title || t('scripts.ui.skript') })}</title>
</svelte:head>

<div class="space-y-8">
  {#if loading}
    <div class="flex min-h-[400px] items-center justify-center">
      <div class="size-12 animate-spin rounded-full border-4 border-muted border-t-primary"></div>
    </div>
  {:else if script}
    <h1 class="text-2xl font-bold tracking-tight">{t('scripts.e.overview.heading')}</h1>

    <!-- Eine Karte mit den Zahlen; die Stufe zeigt ein Punkt in ihrer Farbe, nicht die ganze Fläche. -->
    <div class="grid grid-cols-2 gap-4 rounded-lg border bg-card p-4 sm:grid-cols-3 sm:p-5 {variantCount ? 'lg:grid-cols-6' : 'lg:grid-cols-5'}">
      <div class="space-y-1">
        <div class="flex items-center gap-1.5 text-xs text-muted-foreground"><BookOpen size={12} />{t('scripts.e.overview.sections')}</div>
        <div class="text-2xl font-semibold tabular-nums">{sections.length}</div>
      </div>
      {#if variantCount}
        <div class="space-y-1" title={t('scripts.ui.jederWegVomEinstiegBis')}>
          <div class="flex items-center gap-1.5 text-xs text-muted-foreground"><GitBranch size={12} />{t('scripts.e.overview.variants')}</div>
          <div class="text-2xl font-semibold tabular-nums">{formatVariantCount(variantCount, { locale: language.locale, over: (n) => t('scripts.lib.variantsOver', { n }) })}</div>
        </div>
      {/if}
      {#each TIERS as tier (tier.level)}
        <div class="space-y-1">
          <div class="flex items-center gap-1.5 text-xs text-muted-foreground">
            <span class="size-2 rounded-full {DOT_CLASS[LEVEL_TONE[tier.level]]}"></span>{t(tier.labelKey)}
          </div>
          <div class="text-2xl font-semibold tabular-nums">
            {sections.filter((s) => levelFor(s.weakest) === tier.level).length}
          </div>
        </div>
      {/each}
    </div>

    <section class="space-y-4">
      <h2 class="text-lg font-semibold tracking-tight">{t('scripts.e.overview.sections')}</h2>
      <div class="space-y-3">
        {#each sections as section, index (section.id)}
          <div class="space-y-2 rounded-lg border bg-card p-4 sm:p-5">
            <div class="flex flex-wrap items-center gap-x-3 gap-y-2">
              <div class="flex min-w-40 flex-1 items-center gap-2.5">
                <span class="flex size-6 shrink-0 items-center justify-center rounded-md bg-muted text-xs font-medium tabular-nums text-muted-foreground">
                  {index + 1}
                </span>
                <h3 class="truncate text-sm font-medium">{sectionName(section, index)}</h3>
              </div>
              <!-- Getippt und gesprochen nebeneinander: eine Zahl verdeckte, welche Seite zurückliegt. -->
              <div class="flex shrink-0 items-center gap-3 text-xs text-muted-foreground">
                {#if section.due}
                  <span class="flex items-center gap-1 text-primary">
                    <Clock size={12} />{section.overdue > 0
                      ? t(section.overdue === 1 ? 'scripts.e.overview.overdueOne' : 'scripts.e.overview.overdueOther', { days: section.overdue })
                      : t('scripts.e.overview.due')}
                  </span>
                {/if}
                <span class="flex items-center gap-1.5" title={t('scripts.ui.getippt')}>
                  <span class="size-2 rounded-full {scoreDot(section.reliability_score)}"></span>
                  <Keyboard size={12} />
                  <span class="tabular-nums">{section.reliability_score.toFixed(1)}</span>
                </span>
                <span class="flex items-center gap-1.5" title={t('scripts.ui.gesprochen')}>
                  <span class="size-2 rounded-full {scoreDot(section.speech_score)}"></span>
                  <Mic size={12} />
                  <span class="tabular-nums">{section.speech_score.toFixed(1)}</span>
                </span>
              </div>
            </div>
            <p class="text-sm leading-relaxed whitespace-pre-wrap text-muted-foreground">{section.section_text}</p>
            {#if stumbles.get(section.id)?.length}
              <!-- Nicht „Fehler gemacht“, sondern „diese Wörter, immer wieder“ - einmal ist ein
                   Tippfehler, fünfmal eine Gewohnheit. -->
              <div class="rounded-md border border-warning-border bg-warning-subtle p-3">
                <p class="text-xs font-medium text-warning-subtle-foreground">{t('scripts.ui.immerWiederDaneben')}</p>
                <div class="mt-1 flex flex-wrap gap-1.5">
                  {#each stumbles.get(section.id) ?? [] as stumble (stumble.index)}
                    <span class="rounded bg-warning-subtle-foreground/10 px-1.5 py-0.5 text-xs text-warning-subtle-foreground">
                      {stumble.word}
                      <span class="opacity-60">{stumble.count}×</span>
                    </span>
                  {/each}
                </div>
              </div>
            {/if}
          </div>
        {/each}
      </div>
    </section>

    {#if scriptId}
      <ScriptVersions {scriptId} currentVersion={script.current_version ?? null} />
    {/if}

    <RecordingsList {scriptId} {sections} />
  {/if}
</div>
