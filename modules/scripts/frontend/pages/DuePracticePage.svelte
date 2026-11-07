<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { BRAND } from '#core/design/brand/brand.ts';
  import { onMount } from 'svelte';
  import { db } from '#core/api/db.ts';
  import { loadPracticeSettings } from '#modules/scripts/frontend/lib/practiceSettings.ts';
  import type { ScriptSettings } from '#modules/scripts/frontend/lib/settings.ts';
  import { currentUser, requireUser } from '#core/auth/auth.ts';
  import { goto } from '$app/navigation';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Card, CardContent, CardHeader, CardTitle } from '#core/design/ui/card/index.ts';
  import { Badge } from '#core/design/ui/badge/index.ts';
  import { Textarea } from '#core/design/ui/textarea/index.ts';
  import WordDiff from '#modules/scripts/frontend/components/WordDiff.svelte';
  import { CheckCircle, Clock, Mic, FileCheck } from '@lucide/svelte';
  import { sectionName, type LearningProgress, type Script, type ScriptSection } from '#modules/scripts/frontend/types.ts';
  import { detectWordErrors, diffWords, type ErrorPenalties, type WordError } from '#modules/scripts/frontend/lib/errorDetection.ts';
  import { cueText, clampCueLevel, showsGoal, CUE_LEVEL_LABELS } from '#modules/scripts/frontend/lib/cueLevels.ts';
  import { textToType, notesOf } from '#modules/scripts/frontend/lib/scriptMarkup.ts';
  import { loadProgressMap, recordHit, recordMiss, recordRetry, scoreOf } from '#modules/scripts/frontend/lib/progressStore.ts';
  import { dueQueue, interleave, isDue, nextChannel, overdueDays } from '#modules/scripts/frontend/lib/review.ts';
  import { gradeGist, gistPassed, type GistResult } from '#modules/scripts/frontend/lib/gist.ts';
  import PageShell from '#core/shell/PageShell.svelte';

  /**
   * The session, across scripts.
   *
   * Practice used to mean opening a script and walking it from the top, which
   * is the one thing spacing cannot survive: the passages that are safe get
   * practised as often as the ones that are not. Here the appointments decide
   * what comes up, and passages from different scripts alternate - telling
   * them apart is most of what makes one retrievable on its own.
   *
   * Only the typed side is drilled here. A passage whose typed score is full
   * needs saying out loud, and that needs the microphone, the recogniser and
   * the recording - it belongs on the speaking page, so those are collected
   * and handed over rather than half-built a second time.
   */

  interface Item {
    script: Script;
    section: ScriptSection;
    progress: LearningProgress | null;
    overdue: number;
  }

  let loading = $state(true);
  let queue = $state<Item[]>([]);
  let toSpeak = $state<Item[]>([]);
  let index = $state(0);
  let userSettings = $state<ScriptSettings | null>(null);

  let input = $state('');
  let checked = $state(false);
  let covered = $state(false);
  let missedOnce = $state(false);
  let gistResult = $state<GistResult | null>(null);
  let done = $state(0);

  let current = $derived(queue[index]);
  let finished = $derived(!loading && index >= queue.length);

  let score = $derived(scoreOf(current?.progress ?? null, 'typed'));
  let level = $derived(clampCueLevel(current?.progress?.cue_level, score));
  let gistMode = $derived(current?.section.grading === 'gist');
  let expected = $derived(current ? textToType(current.section.section_text) : '');
  let notes = $derived(current ? notesOf(current.section.section_text) : []);
  let goal = $derived(showsGoal(level) ? (current?.section.goal?.trim() ?? '') : '');
  let cue = $derived(
    !current || (level === 1 && covered) ? '' : cueText(current.section.section_text, level)
  );
  let comparison = $derived(checked && current && !gistMode ? diffWords(expected, input) : []);

  onMount(async () => {
    if (!(await requireUser())) return;
    await load();
    loading = false;
  });

  async function load() {
    const { data: scripts } = await db
      .from('scripts')
      .select('*')
      .eq('user_id', $currentUser!.id);

    const { data: sections } = await db.from('script_sections').select('*');

    const all = (sections ?? []) as ScriptSection[];
    const progress = await loadProgressMap($currentUser!.id, all.map((s) => s.id));
    const now = new Date();

    // Grouped per script so the passages of one script keep their order, then
    // rotated between the scripts.
    // Archivierte Skripte und Vorlagen übt man nicht (1.0).
    const groups = (scripts ?? []).filter((script: Script) => !script.archived && !script.is_template).map((script: Script) =>
      all
        .filter((section) => section.script_id === script.id && !section.links_to_script_id)
        .sort((a, b) => a.section_order - b.section_order)
        .map((section) => ({
          script,
          section,
          progress: progress.get(section.id) ?? null,
          overdue: overdueDays(progress.get(section.id) ?? {}, now)
        }))
        .filter((item) => isDue(item.progress ?? {}, now))
    );

    const items = interleave(groups);
    queue = items.filter((item) => nextChannel(item.progress ?? { reliability_score: 0 }) === 'typed');
    toSpeak = items.filter((item) => nextChannel(item.progress ?? { reliability_score: 0 }) === 'spoken');

    userSettings = await loadPracticeSettings();
  }

  function penalties(): ErrorPenalties {
    return {
      wrongWordPenalty: userSettings!.wrong_word_penalty,
      missingWordPenalty: userSettings!.missing_word_penalty,
      extraWordPenalty: userSettings!.extra_word_penalty,
      successReward: userSettings!.success_reward
    };
  }

  function errorsOf(): WordError[] {
    if (!gistMode) return detectWordErrors(expected, input);

    gistResult = gradeGist(current.section.key_words ?? [], input);
    return gistPassed(gistResult)
      ? []
      : gistResult.missed.map((word, i) => ({
          index: i,
          expected: word,
          actual: '',
          type: 'missing' as const
        }));
  }

  async function check() {
    if (!current || !userSettings || !input.trim()) return;

    const errors = errorsOf();
    const run = {
      userId: $currentUser!.id,
      sectionId: current.section.id,
      channel: 'typed' as const,
      mode: level,
      text: input,
      scriptVersion: current.script.current_version ?? '',
      penalties: penalties(),
      current: current.progress
    };

    checked = true;

    if (errors.length > 0) {
      // Docked once per passage, logged every time.
      if (missedOnce) {
        await recordRetry({ ...run, errors });
      } else {
        missedOnce = true;
        current.progress = await recordMiss({ ...run, errors });
      }
      return;
    }

    await recordHit({ ...run, cleanVisit: !missedOnce });
    done++;
    next();
  }

  /** Look at the mistake, then recall it again - not correct it in place. */
  function retry() {
    input = '';
    checked = false;
    covered = true;
    gistResult = null;
  }

  function next() {
    index++;
    input = '';
    checked = false;
    covered = false;
    missedOnce = false;
    gistResult = null;
  }
</script>

<svelte:head>
  <title>{t('scripts.p.due.pageTitle', { brand: BRAND.name })}</title>
</svelte:head>

<PageShell class="space-y-6">
  {#if loading}
    <div class="flex min-h-[300px] items-center justify-center">
      <div class="h-12 w-12 animate-spin rounded-full border-4 border-muted border-t-primary"></div>
    </div>
  {:else if queue.length === 0 && toSpeak.length === 0}
    <Card>
      <CardContent class="space-y-3 py-10 text-center">
        <CheckCircle class="mx-auto h-10 w-10 text-success" />
        <p class="font-medium">{t('scripts.ui.nichtsFaellig')}</p>
        <Button variant="outline" onclick={() => goto('/scripts')}>{t('scripts.ui.zuDenSkripten')}</Button>
      </CardContent>
    </Card>
  {:else if finished}
    <Card>
      <CardContent class="space-y-3 py-10 text-center">
        <CheckCircle class="mx-auto h-10 w-10 text-success" />
        <p class="font-medium">{t('scripts.p.due.doneOf', { done, total: queue.length })}</p>
        {#if toSpeak.length > 0}
          <p class="text-sm text-muted-foreground">
            {toSpeak.length === 1
              ? t('scripts.p.due.toSpeakOne')
              : t('scripts.p.due.toSpeakOther', { count: toSpeak.length })}
          </p>
        {/if}
        <Button variant="outline" onclick={() => goto('/scripts')}>{t('scripts.ui.zuDenSkripten')}</Button>
      </CardContent>
    </Card>
  {:else if current}
    <div class="flex items-center justify-between gap-3">
      <div>
        <p class="text-sm text-muted-foreground">{current.script.title}</p>
        <h1 class="text-2xl font-bold tracking-tight">
          {sectionName(current.section, current.section.section_order - 1)}
        </h1>
      </div>
      <div class="flex flex-wrap items-center justify-end gap-1.5">
        {#if current.overdue > 0}
          <Badge variant="outline" class="border-primary/40 text-primary">
            <Clock size={11} class="mr-1" />{t('scripts.p.due.overdueDays', { days: current.overdue })}
          </Badge>
        {/if}
        <Badge variant="outline">{index + 1} / {queue.length}</Badge>
      </div>
    </div>

    <Card>
      <CardContent class="space-y-4 pt-6">
        <p class="text-xs text-muted-foreground">
          {t('scripts.p.due.level', { level, label: t(CUE_LEVEL_LABELS[level]) })}{#if gistMode} · {t('scripts.p.due.gist')}{/if}
        </p>

        {#if notes.length > 0}
          <div class="flex flex-wrap gap-1.5">
            {#each notes as note, i (i)}
              <span class="rounded bg-muted px-2 py-0.5 text-xs text-muted-foreground">{note}</span>
            {/each}
          </div>
        {/if}

        {#if goal}
          <div class="rounded border-l-2 border-primary/50 bg-primary/5 px-3 py-2">
            <p class="text-xs uppercase tracking-wide text-muted-foreground">{t('scripts.p.goal')}</p>
            <p class="text-sm">{goal}</p>
          </div>
        {/if}

        {#if cue}
          <div class="space-y-2">
            <p class="whitespace-pre-line text-sm leading-relaxed">{cue}</p>
            {#if level === 1}
              <Button variant="outline" size="sm" onclick={() => (covered = true)}>
                {t('scripts.ui.gelesenTextVerdecken')}
              </Button>
            {/if}
          </div>
        {:else if level === 1 && covered}
          <p class="text-sm italic text-muted-foreground">{t('scripts.ui.textVerdecktJetztAusDem')}</p>
        {/if}

        <Textarea bind:value={input} rows={6} class="font-mono text-sm" placeholder={t('scripts.ui.ausDemGedaechtnis')} />

        {#if checked && gistMode && gistResult}
          <div class="flex flex-wrap gap-1.5">
            {#each gistResult.hits as word (word)}
              <span class="rounded bg-success-subtle px-2 py-0.5 text-xs text-success-subtle-foreground">{word}</span>
            {/each}
            {#each gistResult.missed as word (word)}
              <span class="rounded border border-dashed border-destructive-border px-2 py-0.5 text-xs text-destructive-subtle-foreground">{t('scripts.p.wordMissing', { word })}</span>
            {/each}
          </div>
        {/if}

        {#if checked && !gistMode && comparison.length > 0}
          <div class="space-y-2">
            <div class="flex items-center gap-2 text-sm font-medium">
              <FileCheck class="h-4 w-4" />
              <span>{t('scripts.ui.originalZumVergleich')}</span>
            </div>
            <WordDiff entries={comparison} />
          </div>
        {/if}

        <div class="flex flex-wrap gap-2">
          {#if checked && missedOnce}
            <Button variant="outline" onclick={retry}>{t('scripts.ui.nochmalOhneVorlage')}</Button>
          {/if}
          <Button onclick={check} disabled={!input.trim()}>{t('scripts.p.check')}</Button>
          <Button variant="ghost" onclick={next}>{t('scripts.p.skip')}</Button>
        </div>
      </CardContent>
    </Card>
  {/if}

  {#if !loading && toSpeak.length > 0 && (finished || queue.length === 0)}
    <Card>
      <CardHeader>
        <CardTitle class="flex items-center gap-2">
          <Mic size={16} />{t('scripts.ui.getipptSicherJetztSprechen')}
        </CardTitle>
      </CardHeader>
      <CardContent class="space-y-2">
        {#each [...new Set(toSpeak.map((item) => item.script.id))] as scriptId (scriptId)}
          {@const script = toSpeak.find((item) => item.script.id === scriptId)!.script}
          <Button
            variant="outline"
            size="sm"
            class="mr-2"
            onclick={() => goto(`/scripts/${scriptId}/audio-practice`)}
          >
            {script.title}
            <span class="ml-1.5 opacity-60">
              {toSpeak.filter((i) => i.script.id === scriptId).length}
            </span>
          </Button>
        {/each}
      </CardContent>
    </Card>
  {/if}
</PageShell>
