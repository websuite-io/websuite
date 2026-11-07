<script lang="ts">
  import { language, t } from '#core/i18n/i18n.svelte.ts';
  import { onMount, onDestroy, tick } from 'svelte';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { page } from '$app/state';
  import { goto } from '$app/navigation';
  import { db } from '#core/api/db.ts';
  import { currentUser, requireUser } from '#core/auth/auth.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Badge } from '#core/design/ui/badge/index.ts';
  import { Progress } from '#core/design/ui/progress/index.ts';
  import { Checkbox } from '#core/design/ui/checkbox/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import * as Card from '#core/design/ui/card/index.ts';
  import * as Collapsible from '#core/design/ui/collapsible/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import {
    MessagesSquare,
    Play,
    Volume2,
    Eye,
    User,
    Headset,
    CheckCircle2,
    RotateCcw,
    SkipForward,
    X,
    ChevronDown,
    CornerDownLeft,
    Flag
  } from '@lucide/svelte';
  import ScriptText from '#modules/scripts/frontend/components/ScriptText.svelte';
  import { buildTree, loadBranches, type ScriptTree } from '#modules/scripts/frontend/lib/scriptTree.ts';
  import {
    answerCoverage,
    countVariants,
    coveringVariants,
    formatVariantCount,
    newAnswers,
    nextVariant,
    practicedAnswers,
    variantStats,
    type Variant,
    type VariantStats
  } from '#modules/scripts/frontend/lib/variants.ts';
  import { loadVariantRuns, recordScriptRun } from '#modules/scripts/frontend/lib/scriptRunCount.ts';
  import { speak, cancel as cancelSpeech, isAvailable as canSpeak } from '#modules/scripts/frontend/lib/speak.ts';
  import { runMessage } from '#modules/scripts/frontend/lib/scriptRuns.ts';
  import { sectionName, type Script, type ScriptSection } from '#modules/scripts/frontend/types.ts';

  /**
   * Gespräch üben: das System spielt den Kunden.
   *
   * Es wählt eine Variante des Gesprächs - einen Weg durch den Baum -, sagt an
   * jeder Stelle die Antwort des Kunden und lässt dich deinen Teil sprechen.
   * Die Varianten decken zusammen jede Antwort ab (`variants.ts`); welche
   * schon dran waren, steht in `script_runs.variant`. Als nächstes kommt die
   * erste mit noch nie geübten Antworten - so kommt auch der Weg dran, den man
   * von selbst nie anklicken würde.
   *
   * Jeder Schritt hat zwei Takte, damit immer genau ein Hauptknopf da ist:
   * erst antwortet der Kunde („Verstanden - ich bin dran"), dann sprichst du
   * („Gesagt - weiter"). Enter und Leertaste drücken den Hauptknopf.
   */

  interface Settings {
    voice: boolean;
    hideAnswer: boolean;
    hideMyText: boolean;
  }

  const SETTINGS_KEY = 'scripts.talk.settings';

  let script = $state<Script | null>(null);
  let sections = $state<ScriptSection[]>([]);
  let tree = $state<ScriptTree | null>(null);
  let variants = $state<Variant[]>([]);
  let stats = $state<Map<string, VariantStats>>(new Map());
  let loading = $state(true);

  let voiceAvailable = $state(false);
  let settings = $state<Settings>({ voice: true, hideAnswer: true, hideMyText: false });

  let active = $state<Variant | null>(null);
  let stepIndex = $state(0);
  /** Erst antwortet der Kunde, dann bist du dran. */
  let phase = $state<'answer' | 'passage'>('passage');
  let textRevealed = $state(false);
  let finished = $state(false);
  /** Der Stand „x von 100" nach dem Durchgang - steht in der Abschlusskarte statt in einer
   *  Meldung, die am Handy den Hauptknopf verdecken würde. */
  let runCount = $state<number | null>(null);
  let showAll = $state(false);
  let bottom = $state<HTMLElement | null>(null);

  let scriptId = $derived(page.params.id);
  /** Alle möglichen Verläufe - die Übungs-Varianten sind nur eine Auswahl daraus. */
  let total = $derived(tree ? countVariants(tree) : { count: 0, capped: false });
  let coverage = $derived(tree ? answerCoverage(tree, stats) : { practiced: 0, total: 0 });
  let done = $derived(practicedAnswers(stats));
  let practicedVariants = $derived(variants.filter((v) => stats.has(v.key)).length);
  /** Ohne Gabeln gibt es keine Antworten zu zählen - dann zählen die Durchgänge. */
  let allDone = $derived(
    coverage.total > 0 ? coverage.practiced === coverage.total : practicedVariants === variants.length
  );
  let upcoming = $derived(nextVariant(variants, stats));
  let hasForks = $derived(tree?.hasForks ?? false);
  let step = $derived(active?.steps[stepIndex] ?? null);
  let isLast = $derived(active ? stepIndex === active.steps.length - 1 : false);
  let speaking = $derived(settings.voice && voiceAvailable);
  /** Ohne Stimme muss die Antwort dastehen - sonst wüsste niemand, was der Kunde sagt. */
  let answerHidden = $derived(speaking && settings.hideAnswer && phase === 'answer');
  let variantNumber = $derived(active ? variants.findIndex((v) => v.key === active!.key) + 1 : 0);

  function loadSettings() {
    try {
      const raw = localStorage.getItem(SETTINGS_KEY);
      if (raw) settings = { ...settings, ...JSON.parse(raw) };
    } catch {
      // Ohne gespeicherte Wahl gelten die Vorgaben.
    }
  }

  function saveSettings() {
    try {
      localStorage.setItem(SETTINGS_KEY, JSON.stringify(settings));
    } catch {
      // Nur eine Bequemlichkeit - die Übung läuft auch ohne.
    }
  }

  onMount(async () => {
    if (!(await requireUser())) return;
    voiceAvailable = canSpeak();
    loadSettings();
    await loadScript();
    loading = false;
  });

  onDestroy(() => cancelSpeech());

  async function loadScript() {
    const { data: scriptData } = await db
      .from('scripts')
      .select('*')
      .eq('id', scriptId)
      .eq('user_id', $currentUser!.id)
      .maybeSingle();

    if (!scriptData) {
      goto('/scripts');
      return;
    }
    script = scriptData;

    const { data: sectionRows } = await db
      .from('script_sections')
      .select('*')
      .eq('script_id', scriptId)
      .order('section_order');

    sections = sectionRows ?? [];
    const branches = await loadBranches(scriptId!);
    tree = buildTree(script, sections, branches);
    variants = coveringVariants(tree);
    await loadStats();
  }

  async function loadStats() {
    stats = variantStats(await loadVariantRuns($currentUser!.id, scriptId!));
  }

  function nameOf(section: ScriptSection): string {
    return sectionName(section, sections.indexOf(section));
  }

  function endOf(variant: Variant): string {
    return nameOf(variant.steps[variant.steps.length - 1].section);
  }

  async function scrollDown() {
    await tick();
    bottom?.scrollIntoView({ behavior: 'smooth', block: 'end' });
  }

  function start(variant: Variant | null) {
    if (!variant) return;
    cancelSpeech();
    active = variant;
    stepIndex = 0;
    phase = 'passage';
    textRevealed = false;
    finished = false;
    runCount = null;
    void scrollDown();
  }

  function sayAnswer() {
    const answer = step?.answer;
    if (answer && speaking) speak(answer);
  }

  /** Der Hauptknopf - je nach Takt „ich bin dran" oder „gesagt, weiter". */
  function primary() {
    if (!active || finished) return;

    if (phase === 'answer') {
      phase = 'passage';
      textRevealed = false;
      void scrollDown();
      return;
    }

    if (isLast) {
      void finish();
      return;
    }

    stepIndex += 1;
    textRevealed = false;
    const next = active.steps[stepIndex];
    if (next.answer) {
      phase = 'answer';
      sayAnswer();
    } else {
      phase = 'passage';
    }
    void scrollDown();
  }

  async function finish() {
    if (!active || !$currentUser || !scriptId) return;
    finished = true;
    cancelSpeech();
    runCount = await recordScriptRun({
      userId: $currentUser.id,
      scriptId,
      channel: 'talk',
      scriptVersion: script?.current_version ?? '',
      variant: active.key,
      quiet: true
    });
    await loadStats();
    void scrollDown();
  }

  function stop() {
    cancelSpeech();
    active = null;
    finished = false;
  }

  function onKey(event: KeyboardEvent) {
    if (!active || finished) return;
    const target = event.target as HTMLElement | null;
    if (target && ['INPUT', 'TEXTAREA', 'SELECT'].includes(target.tagName)) return;
    if (target?.isContentEditable) return;
    if (event.key === 'Enter' || event.key === ' ') {
      // Ein fokussierter Knopf würde sonst zusätzlich selbst auslösen.
      event.preventDefault();
      primary();
    }
  }
</script>

<svelte:window onkeydown={onKey} />

{#snippet settingRow(id: string, label: string, hint: string, checked: boolean, onchange: (v: boolean) => void, disabled = false)}
  <div class="flex items-start gap-3">
    <Checkbox {id} {checked} {disabled} onCheckedChange={(v) => onchange(v === true)} class="mt-0.5" />
    <div class="grid gap-0.5">
      <span class="inline-flex items-center gap-1.5">
        <Label for={id} class={disabled ? 'opacity-50' : ''}>{label}</Label>
        <InfoHint text={hint} />
      </span>
    </div>
  </div>
{/snippet}

{#snippet customerBubble(text: string, hidden: boolean, current: boolean)}
  <div class="flex items-end gap-2">
    <div class="flex size-8 shrink-0 items-center justify-center rounded-full border bg-card text-muted-foreground">
      <User size={16} />
    </div>
    <div
      class="max-w-[85%] rounded-2xl rounded-bl-sm border bg-secondary px-4 py-2.5 text-sm text-secondary-foreground {current
        ? 'border-primary/40 ring-2 ring-primary/15'
        : 'border-border'}"
    >
      <p class="mb-0.5 text-xs font-medium text-muted-foreground">{t('scripts.p.conversation.customer')}</p>
      {#if hidden}
        <p class="flex items-center gap-1.5 italic text-muted-foreground">
          <Volume2 size={14} /> {t('scripts.ui.hoerHinWasHatEr')}
        </p>
      {:else}
        <p>{text}</p>
      {/if}
    </div>
  </div>
{/snippet}

{#if loading}
  <p class="text-sm text-muted-foreground">{t('scripts.ui.laedt')}</p>
{:else if script?.kind === 'video'}
  <Card.Root>
    <Card.Header>
      <Card.Title>{t('scripts.ui.fuerVideoskripteNichtGedacht')}</Card.Title>
      <Card.Description>
        {t('scripts.ui.einVideoskriptHatKeinGegenueber')}
      </Card.Description>
    </Card.Header>
  </Card.Root>
{:else if variants.length === 0}
  <Card.Root>
    <Card.Header>
      <Card.Title>{t('scripts.ui.nochNichtsZuUeben')}</Card.Title>
      <Card.Description>{t('scripts.ui.dasSkriptHatNochKeine')}</Card.Description>
    </Card.Header>
  </Card.Root>
{:else if !active}
  <!-- Übersicht: wo du stehst, was als nächstes kommt, und wie es klingt. -->
  <div class="grid gap-5 lg:grid-cols-[minmax(0,1fr)_20rem]">
    <div class="space-y-5">
      <Card.Root>
        <Card.Header>
          <Card.Title class="flex items-center gap-2">
            <MessagesSquare size={18} class="text-primary" />
            {t('scripts.ui.gespraechUeben')}
            <InfoHint text={t('scripts.p.conversation.intro')} />
          </Card.Title>
        </Card.Header>
        <Card.Content class="space-y-5">
          {#if hasForks}
            <div class="flex flex-wrap items-baseline gap-x-2 gap-y-1 text-sm">
              <span class="text-2xl font-semibold tabular-nums">{formatVariantCount(total, { locale: language.locale, over: (n) => t('scripts.lib.variantsOver', { n }) })}</span>
              <span class="text-muted-foreground">{t('scripts.ui.moeglicheGespraechsverlaeufe')}</span>
              <Hint text={t('scripts.p.conversation.pathsHint', { count: variants.length })}>
                <span class="cursor-help text-xs text-muted-foreground underline decoration-dotted underline-offset-4">
                  · {t('scripts.p.conversation.coverAll', { count: variants.length, total: coverage.total })}
                </span>
              </Hint>
            </div>
          {/if}

          {#if coverage.total > 0}
            <div class="space-y-2">
              <div class="flex items-baseline justify-between gap-2 text-sm">
                <span class="font-medium tabular-nums">
                  {t('scripts.p.conversation.coverage', { practiced: coverage.practiced, total: coverage.total })}
                </span>
                {#if allDone}
                  <Badge variant="success">{t('scripts.ui.alleDurch')}</Badge>
                {:else}
                  <span class="text-xs text-muted-foreground tabular-nums">
                    {t('scripts.p.conversation.variantsOf', { practiced: practicedVariants, total: variants.length })}
                  </span>
                {/if}
              </div>
              <Progress value={coverage.practiced} max={coverage.total} class="h-2" />
            </div>
          {/if}

          {#if !hasForks}
            <p class="rounded-md bg-muted/50 px-3 py-2 text-sm text-muted-foreground">
              {t('scripts.ui.nurEinWegMitKundenantworten')}
            </p>
          {/if}

          <div class="flex flex-wrap items-center gap-2">
            <Button size="lg" onclick={() => start(upcoming)}>
              <Play size={16} class="mr-2" />
              {stats.size === 0 ? t('scripts.ui.ersteVarianteStarten') : t('scripts.ui.naechsteVarianteStarten')}
            </Button>
            {#if upcoming}
              <span class="text-sm text-muted-foreground">
                {t('scripts.p.conversation.variant', { n: variants.findIndex((v) => v.key === upcoming!.key) + 1 })}
                {#if newAnswers(upcoming, done) > 0}
                  · {newAnswers(upcoming, done) === 1
                    ? t('scripts.p.conversation.newAnswersOne')
                    : t('scripts.p.conversation.newAnswersOther', { count: newAnswers(upcoming, done) })}
                {:else if allDone}
                  · {t('scripts.p.conversation.longestAgo')}
                {/if}
              </span>
            {/if}
          </div>
        </Card.Content>
      </Card.Root>

      <Collapsible.Root bind:open={showAll}>
        <Card.Root>
          <Card.Header>
            <Collapsible.Trigger class="flex w-full items-center justify-between text-left">
              <div>
                <Card.Title class="text-base">{t('scripts.ui.alleVarianten')}</Card.Title>
                <Card.Description>
                  {t('scripts.p.conversation.pathsReveals', { count: variants.length })}
                </Card.Description>
              </div>
              <ChevronDown
                size={18}
                class="shrink-0 text-muted-foreground transition-transform {showAll ? 'rotate-180' : ''}"
              />
            </Collapsible.Trigger>
          </Card.Header>
          <Collapsible.Content>
            <Card.Content>
              <ol class="divide-y">
                {#each variants as variant, index (variant.key)}
                  {@const own = stats.get(variant.key)}
                  <li class="flex items-center gap-3 py-2.5">
                    <span class="w-6 shrink-0 text-right text-sm tabular-nums text-muted-foreground">
                      {index + 1}
                    </span>
                    <div class="min-w-0 flex-1">
                      <div class="flex flex-wrap items-center gap-1 text-sm">
                        {#each variant.choices as choice, i (i)}
                          {#if i > 0}<span class="text-muted-foreground">→</span>{/if}
                          <span class="rounded bg-muted px-1.5 py-0.5">{choice}</span>
                        {:else}
                          <span class="text-muted-foreground">{t('scripts.ui.ohneVerzweigung')}</span>
                        {/each}
                      </div>
                      <p class="mt-0.5 flex items-center gap-1 text-xs text-muted-foreground">
                        <Flag size={11} /> {t('scripts.p.conversation.endsAt', { end: endOf(variant), steps: variant.steps.length })}
                      </p>
                    </div>
                    {#if own?.count}
                      <Badge variant="secondary" class="tabular-nums">{own.count}×</Badge>
                    {:else if newAnswers(variant, done) > 0}
                      <Hint text={t('scripts.p.conversation.newHint')}>
                        <Badge variant="info" class="tabular-nums">{t('scripts.p.conversation.newBadge', { count: newAnswers(variant, done) })}</Badge>
                      </Hint>
                    {:else}
                      <Badge variant="outline">{t('scripts.p.conversation.open')}</Badge>
                    {/if}
                    <Hint text={t('scripts.p.conversation.practiceThis')}>
                      <Button size="sm" variant="ghost" class="px-2" aria-label={t('scripts.p.conversation.practiceVariant', { n: index + 1 })} onclick={() => start(variant)}>
                        <Play size={14} />
                      </Button>
                    </Hint>
                  </li>
                {/each}
              </ol>
            </Card.Content>
          </Collapsible.Content>
        </Card.Root>
      </Collapsible.Root>
    </div>

    <Card.Root class="h-fit">
      <Card.Header>
        <Card.Title class="text-base">{t('scripts.p.settings')}</Card.Title>
      </Card.Header>
      <Card.Content class="space-y-4">
        {@render settingRow(
          'talk-voice',
          t('scripts.p.conversation.voice'),
          voiceAvailable
            ? t('scripts.p.conversation.voiceHint')
            : t('scripts.p.conversation.voiceUnavailable'),
          settings.voice && voiceAvailable,
          (v) => { settings.voice = v; saveSettings(); },
          !voiceAvailable
        )}
        {@render settingRow(
          'talk-hide-answer',
          t('scripts.p.conversation.hideAnswer'),
          t('scripts.p.conversation.hideAnswerHint'),
          settings.hideAnswer && speaking,
          (v) => { settings.hideAnswer = v; saveSettings(); },
          !speaking
        )}
        {@render settingRow(
          'talk-hide-text',
          t('scripts.p.conversation.hideMyText'),
          t('scripts.p.conversation.hideMyTextHint'),
          settings.hideMyText,
          (v) => { settings.hideMyText = v; saveSettings(); }
        )}
      </Card.Content>
    </Card.Root>
  </div>
{:else}
  <!-- Das laufende Gespräch: oben wo du bist, darunter der Verlauf. -->
  <div class="mx-auto max-w-3xl space-y-4">
    <div class="flex flex-wrap items-center justify-between gap-2">
      <div class="flex items-center gap-2">
        <Badge variant="secondary">{t('scripts.p.conversation.variantOf', { n: variantNumber, total: variants.length })}</Badge>
        <span class="text-sm text-muted-foreground tabular-nums">
          {t('scripts.p.conversation.stepOf', { n: stepIndex + 1, total: active.steps.length })}
        </span>
      </div>
      <Button size="sm" variant="ghost" onclick={stop}>
        <X size={14} class="mr-1.5" /> {t('scripts.p.conversation.end')}
      </Button>
    </div>
    <Progress value={stepIndex + (finished ? 1 : 0)} max={active.steps.length} class="h-1.5" />

    <div class="space-y-4 pt-2">
      {#each active.steps.slice(0, stepIndex + 1) as item, index (index)}
        {@const current = index === stepIndex && !finished}
        {#if item.answer}
          {@render customerBubble(item.answer, current && answerHidden, current && phase === 'answer')}
        {/if}

        {#if !current || phase === 'passage'}
          <div class="flex items-end justify-end gap-2">
            <div
              class="w-full max-w-[85%] rounded-2xl rounded-br-sm border px-4 py-3 {current
                ? 'border-primary/50 bg-primary/5 shadow-sm'
                : 'border-border bg-card'}"
            >
              <div class="mb-1 flex items-center justify-between gap-2">
                <p class="text-xs font-medium {current ? 'text-primary' : 'text-muted-foreground'}">
                  {t('scripts.p.conversation.you', { name: nameOf(item.section) })}
                </p>
              </div>
              {#if current}
                {#if item.section.goal}
                  <p class="mb-2 text-xs text-muted-foreground">{t('scripts.p.goalWith', { goal: item.section.goal })}</p>
                {/if}
                {#if settings.hideMyText && !textRevealed}
                  <div class="relative">
                    <div class="pointer-events-none select-none blur-sm" aria-hidden="true">
                      <ScriptText text={item.section.section_text} />
                    </div>
                    <div class="absolute inset-0 flex items-center justify-center">
                      <Button size="sm" variant="outline" class="bg-background" onclick={() => (textRevealed = true)}>
                        <Eye size={14} class="mr-1.5" /> {t('scripts.ui.textZeigen')}
                      </Button>
                    </div>
                  </div>
                {:else}
                  <ScriptText text={item.section.section_text} />
                {/if}
              {:else}
                <p class="line-clamp-2 text-sm text-muted-foreground">
                  {item.section.section_text.replace(/#[^#\n]*#?/g, '').trim()}
                </p>
              {/if}
            </div>
            <div class="flex size-8 shrink-0 items-center justify-center rounded-full bg-primary text-primary-foreground">
              <Headset size={16} />
            </div>
          </div>
        {/if}
      {/each}

      {#if finished}
        <Card.Root class="border-success-border bg-success-subtle">
          <Card.Header>
            <Card.Title class="flex items-center gap-2 text-success-subtle-foreground">
              <CheckCircle2 size={18} /> {t('scripts.p.conversation.variantDone', { n: variantNumber })}
            </Card.Title>
            <Card.Description class="space-y-1">
              <p>
                {#if coverage.total > 0}{t('scripts.p.conversation.coverage', { practiced: coverage.practiced, total: coverage.total })}{/if}{#if runCount !== null}{coverage.total > 0 ? ' · ' : ''}{t(runMessage(runCount).key, runMessage(runCount).vars)}{/if}
              </p>
              {#if active.choices.length}<p>{t('scripts.p.conversation.path', { path: active.choices.join(' → ') })}</p>{/if}
            </Card.Description>
          </Card.Header>
          <Card.Footer class="flex flex-wrap gap-2">
            <Button onclick={() => start(nextVariant(variants, stats, active!.key))}>
              <SkipForward size={16} class="mr-2" /> {t('scripts.ui.naechsteVariante')}
            </Button>
            <Button variant="outline" onclick={() => start(active)}>
              <RotateCcw size={16} class="mr-2" /> {t('scripts.ui.dieseNochmal')}
            </Button>
            <Button variant="ghost" onclick={stop}>{t('scripts.ui.zurUebersicht')}</Button>
          </Card.Footer>
        </Card.Root>
      {/if}
      <div bind:this={bottom} class="scroll-mb-24"></div>
    </div>

  {#if !finished}
    <!-- Die Steuerung klebt unten in der Spalte, damit der Daumen sie immer
         findet - `sticky` statt `fixed`, sonst läge sie über der Seitenleiste. -->
    <div class="sticky bottom-0 z-20 -mx-4 border-t bg-background/95 px-4 pb-[env(safe-area-inset-bottom)] backdrop-blur sm:mx-0 sm:rounded-t-xl sm:border-x">
      <div class="flex flex-wrap items-center justify-between gap-2 py-3 sm:px-1">
        <div class="flex items-center gap-1">
          {#if phase === 'answer' && speaking}
            <Hint text={t('scripts.ui.antwortNochmalHoeren')} side="top">
              <Button size="sm" variant="outline" class="px-2" aria-label={t('scripts.ui.antwortNochmalHoeren')} onclick={sayAnswer}>
                <Volume2 size={16} />
              </Button>
            </Hint>
          {/if}
          {#if phase === 'passage' && settings.hideMyText && !textRevealed}
            <Button size="sm" variant="ghost" onclick={() => (textRevealed = true)}>
              <Eye size={14} class="mr-1.5" /> {t('scripts.ui.textZeigen')}
            </Button>
          {/if}
        </div>
        <Button size="lg" onclick={primary} class="max-sm:w-full sm:min-w-52">
          {#if phase === 'answer'}
            {t('scripts.p.conversation.myTurn')}
          {:else if isLast}
            {t('scripts.p.conversation.saidFinish')}
          {:else}
            {t('scripts.p.conversation.saidNext')}
          {/if}
          <CornerDownLeft size={14} class="ml-2 opacity-60" />
        </Button>
      </div>
    </div>
  {/if}
  </div>
{/if}
