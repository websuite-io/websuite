<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { onMount, onDestroy } from 'svelte';
  import { page } from '$app/state';
  import { db } from '#core/api/db.ts';
  import { loadPracticeSettings } from '#modules/scripts/frontend/lib/practiceSettings.ts';
  import { recordScriptRun } from '#modules/scripts/frontend/lib/scriptRunCount.ts';
  import type { ScriptSettings } from '#modules/scripts/frontend/lib/settings.ts';
  import { currentUser, requireUser } from '#core/auth/auth.ts';
  import { goto } from '$app/navigation';
  import { detectWordErrors, diffWords, trimUnwritten, type ErrorPenalties } from '#modules/scripts/frontend/lib/errorDetection.ts';
  import type { Script, ScriptSection, LearningMode, LearningProgress } from '#modules/scripts/frontend/types.ts';
  import { cueText, clampCueLevel, showsGoal, CUE_LEVEL_LABELS } from '#modules/scripts/frontend/lib/cueLevels.ts';
  import {
    loadProgress as loadSectionProgress, recordHit, recordMiss, recordRetry, scoreOf
  } from '#modules/scripts/frontend/lib/progressStore.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Textarea } from '#core/design/ui/textarea/index.ts';
  import { Badge } from '#core/design/ui/badge/index.ts';
  import * as InputGroup from '#core/design/ui/input-group/index.ts';
  import { BookOpen, Pencil, FileCheck, CheckCircle, XCircle, AlertCircle, Info, Lightbulb, StickyNote } from '@lucide/svelte';
  import { useSpeechRecognition } from '#modules/scripts/frontend/lib/speechRecognition.svelte.ts';
  import { usesLocalRecognition } from '#modules/scripts/frontend/lib/recognitionChoice.ts';
  import { useLocalRecognition, hasLocalRecognition } from '#modules/scripts/frontend/lib/localRecognition.svelte.ts';
  import {
    buildTree, continuationsFrom, loadBranches, loadScriptTitles, noteOpenAnswer,
    type Continuation
  } from '#modules/scripts/frontend/lib/scriptTree.ts';
  import { sectionName, type ScriptBranch } from '#modules/scripts/frontend/types.ts';
  import { textToType, notesOf } from '#modules/scripts/frontend/lib/scriptMarkup.ts';
  import { ArrowRightLeft } from '@lucide/svelte';
  import DictationButton from '#modules/scripts/frontend/components/DictationButton.svelte';
  import WordDiff from '#modules/scripts/frontend/components/WordDiff.svelte';
  import SectionNoteDialog from '#modules/scripts/frontend/components/SectionNoteDialog.svelte';
  import { revealOneMore } from '#modules/scripts/frontend/lib/keyPoints.ts';
  import { speak, cancel as cancelSpeech, isAvailable as canSpeak, pickRandom } from '#modules/scripts/frontend/lib/speak.ts';
  import { gradeGist, gistPassed, type GistResult } from '#modules/scripts/frontend/lib/gist.ts';
  import { Volume2, Ear } from '@lucide/svelte';

  let script: Script | null = null;
  let sections: ScriptSection[] = [];
  /** The passages actually worked through, in the order they were chosen. */
  let walked: ScriptSection[] = [];
  let scriptTitles: { id: string; title: string }[] = [];
  let branches: ScriptBranch[] = [];
  /** Set when a passage offers a real choice; the run waits for it. */
  let awaitingChoice = false;
  let otherAnswer = '';
  let showOtherAnswer = false;
  let userInput = '';
  let loading = true;
  let currentScore = 0;
  /** The whole row, not only the score: cue level, streak and appointment
   *  all move together when a run is written down. */
  let progress: LearningProgress | null = null;
  /** Level 1 shows the text to read once - recall begins when it is covered. */
  let covered = false;
  /**
   * How many key points lie open. Nought to begin with: whoever needs no help
   * should see none, and whoever needs some should get one, not the answer.
   */
  let revealedPoints = 0;
  /** The note window, and the copy being written in it. */
  let noteOpen = false;
  let noteDraft = '';
  /**
   * The other side is heard, not read. With this on, a fork draws one answer
   * at random, says it out loud and keeps the buttons hidden - recognising
   * the objection is the skill, and reading it off a button is not.
   */
  let listenToObjection = false;
  /** The answer that was drawn and spoken, before it is revealed. */
  let spokenChoice: Continuation | null = null;
  /** Result of the last check on a passage graded by meaning. */
  let gistResult: GistResult | null = null;
  let saving = false;
  let scoreAlreadyDeducted = false;
  let initialErrorCount = 0;
  let initialErrors: any[] = [];
  let checked = false;
  let showSuccess = false;
  let advancing = false;
  let userSettings: ScriptSettings | null = null;

  const webSpeech = useSpeechRecognition();
  const whisper = useLocalRecognition();

  // Entschieden, sobald die Einstellungen da sind (in `onMount`), und danach
  // nicht mehr: die Wahl ändert sich während einer Übung nicht. Bis dahin gilt,
  // was der Browser kann - das ist auch die Vorgabe „automatisch".
  let usingLocalDictation = !webSpeech.isSupported && hasLocalRecognition();
  let speechRecognition = usingLocalDictation ? whisper : webSpeech;

  /** Words currently being recognised, not yet final. Pushed in by the hook so
   *  it behaves like any other local variable here. */
  let interimText = '';
  /** Speech that arrives while a section is being saved - it belongs to the
   *  next section, and clearing the input would otherwise swallow it. */
  let pendingTranscript = '';
  let dictationNotice = false;
  let dictationNoticeTimer: ReturnType<typeof setTimeout> | null = null;

  // The notice shares its slot with the other status messages, so it must not
  // linger and mask them.
  function showDictationNotice() {
    dictationNotice = true;
    if (dictationNoticeTimer) clearTimeout(dictationNoticeTimer);
    dictationNoticeTimer = setTimeout(() => (dictationNotice = false), 8000);
  }

  $: scriptId = page.params.id;
  $: tree = buildTree(script, sections, branches);
  $: currentSection = walked[walked.length - 1];
  // Where this passage can lead. A script without branches still answers
  // here - with the next one in order - so both cases walk the same way.
  $: continuations = currentSection ? continuationsFrom(tree, currentSection.id) : [];
  $: isLastSection = continuations.length === 0;
  $: selectedMode = clampCueLevel(progress?.cue_level, currentScore);
  // Level 1 means "read it once, then recall it", not "copy it": the text
  // is there until it is covered and gone afterwards.
  $: displayText =
    !currentSection || (selectedMode === 1 && covered)
      ? ''
      : cueText(currentSection.section_text, selectedMode);
  // From level 4 the intention is the only cue left - what the passage is
  // for carries recall further than its first three words.
  $: currentGoal = showsGoal(selectedMode) ? (currentSection?.goal?.trim() ?? '') : '';
  // Words still being recognised are checked along with the typed text, so
  // the feedback keeps up with speech. They deliberately do not feed the
  // auto-advance below: an interim guess can still be revised.
  $: spokenInput = interimText ? `${userInput} ${interimText}`.trim() : userInput;
  $: completedText = spokenInput.endsWith(' ') || spokenInput.endsWith('\n') ? spokenInput : spokenInput.substring(0, spokenInput.lastIndexOf(' ') + 1);
  // Everything is compared against the passage WITHOUT its stage directions -
  // those are read, not written out. Blanks stay in: typing is reproducing
  // the script as it stands, braces and all, unlike speaking it.
  $: expectedText = currentSection ? textToType(currentSection.section_text) : '';
  $: currentNotes = currentSection ? notesOf(currentSection.section_text) : [];
  // Word for word, or by meaning. Which of the two is the author's choice per
  // passage: an opening is built to land in a particular order, a needs
  // question recited verbatim only sounds recited.
  $: gistMode = currentSection?.grading === 'gist';
  $: keyWords = currentSection?.key_words ?? [];
  // Key points are help, nothing else: they appear in no score, no cue level
  // and no attempt row. Passages from before the field exists have none, so
  // the fallback is not cosmetic.
  $: keyPoints = currentSection?.key_points ?? [];
  $: openPoints = keyPoints.slice(0, revealedPoints);
  $: hiddenPoints = Math.max(0, keyPoints.length - revealedPoints);
  // While the whole text is still on screen a prompt would not be help, it
  // would be the same thing said twice.
  $: offerPoints = keyPoints.length > 0 && !(selectedMode === 1 && !covered);
  // A script that is settled has them off - see `Script.notes_enabled`.
  $: notesEnabled = script?.notes_enabled !== false;
  $: sectionNote = currentSection?.note ?? '';
  $: wordErrors = checked && currentSection && !gistMode ? detectWordErrors(expectedText, userInput) : [];
  $: hasErrors = gistMode ? !!gistResult && !gistPassed(gistResult) : wordErrors.length > 0;
  // Words after the cursor are trivially "missing" and must not be reported
  // while the user is still typing.
  $: liveIssues =
    currentSection && completedText.trim()
      ? trimUnwritten(diffWords(expectedText, completedText)).filter(
          (e) => e.type !== 'equal'
        )
      : [];
  $: comparison = checked && currentSection && !gistMode ? diffWords(expectedText, userInput) : [];

  // Zero errors means the section is complete as well as correct: anything not
  // typed yet still counts as a missing word.
  // Only for verbatim passages. A paraphrase never matches word for word, so
  // there is nothing to trigger on - it is checked on request instead.
  $: inputIsComplete =
    !!currentSection &&
    !gistMode &&
    userInput.trim().length > 0 &&
    detectWordErrors(expectedText, userInput).length === 0;

  $: maybeAdvance(inputIsComplete);
  $: modeLabel = t('scripts.e.practice.level', { level: selectedMode, label: t(CUE_LEVEL_LABELS[selectedMode]) });
  // The passages actually passed, not an array prefix - in a tree those are
  // two different things.
  $: previousSections = walked.slice(0, -1);

  // A handover is not practised: it ends the run here and offers the next
  // script. Everything below therefore branches on this first.
  $: handoverScriptId = currentSection?.links_to_script_id ?? null;
  $: handoverTitle = handoverScriptId
    ? (scriptTitles.find((entry) => entry.id === handoverScriptId)?.title ?? t('scripts.e.practice.otherScript'))
    : '';

  onMount(async () => {
    if (!(await requireUser())) return;

    await loadUserSettings();
    await loadScript();

    // Dieselbe Regel wie in der Sprechübung - vorher galt hier immer der Browser.
    usingLocalDictation = usesLocalRecognition(
      userSettings?.speech_engine ?? 'auto',
      webSpeech.isSupported,
      hasLocalRecognition()
    );
    speechRecognition = usingLocalDictation ? whisper : webSpeech;
    loading = false;

    const onTranscript = (transcript: string) => {
      interimText = '';
      // Mid-transition the section is about to be replaced; hold the words
      // back instead of writing them into input that is about to be wiped.
      if (saving || advancing) {
        pendingTranscript = pendingTranscript ? `${pendingTranscript} ${transcript}` : transcript;
        return;
      }
      userInput = userInput ? `${userInput} ${transcript}` : transcript;
    };
    if (usingLocalDictation) {
      whisper.initialize(onTranscript, { model: userSettings?.whisper_model, language: 'de' });
    } else {
      webSpeech.initialize(onTranscript, { onInterim: (text) => (interimText = text) });
    }
  });

  // Without this the recogniser keeps auto-restarting after navigation and the
  // browser's microphone indicator stays lit.
  onDestroy(() => {
    // Speech outlives the component - without this the answer keeps talking
    // after the page is gone.
    cancelSpeech();
    webSpeech.destroy();
    whisper.destroy();
    if (dictationNoticeTimer) clearTimeout(dictationNoticeTimer);
  });

  async function loadUserSettings() {
    if (!$currentUser) return;
    // Die Vorgaben kennt der Lader; drei Kopien derselben Zahlen waren eine
    // zu viel. Seit dem Plugin-Umbau liegen sie ausserdem nicht mehr in
    // `user_settings` - und genau das soll eine Übungsseite nichts angehen.
    userSettings = await loadPracticeSettings();
  }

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

    if (sectionsData && sectionsData.length > 0) {
      sections = sectionsData;
      branches = scriptId ? await loadBranches(scriptId) : [];
      scriptTitles = await loadScriptTitles($currentUser!.id);

      const ordered = [...sections].sort((a, b) => a.section_order - b.section_order);
      const root = sections.find((s) => s.id === scriptData.root_section_id) ?? ordered[0];
      walked = root ? [root] : [];

      await loadProgress();
    } else {
      goto(`/scripts/${scriptId}`);
    }
  }

  async function loadProgress() {
    const section = currentSection;
    if (!section) return;

    progress = await loadSectionProgress($currentUser!.id, section.id);
    currentScore = scoreOf(progress, 'typed');
    covered = false;
    revealedPoints = 0;
  }

  /**
   * Submits as soon as the section is typed correctly, so a correct answer
   * needs no extra click. `advancing` keeps the reactive statement from
   * firing a second time while the save is still running; it is cleared in
   * resetSection() once the next section is loaded.
   */
  function maybeAdvance(ready: boolean) {
    if (!ready || advancing || saving || !userSettings) return;
    advancing = true;
    handleSubmit().catch((err) => {
      // Without this a failed save would leave both flags set and the section
      // stuck, with no way to retry.
      console.error('Auto-advance failed:', err);
      advancing = false;
      saving = false;
    });
  }

  function currentRun() {
    return {
      userId: $currentUser!.id,
      sectionId: currentSection!.id,
      channel: 'typed' as const,
      mode: selectedMode,
      text: userInput,
      scriptVersion: script?.current_version ?? '',
      penalties: {
        wrongWordPenalty: userSettings!.wrong_word_penalty,
        missingWordPenalty: userSettings!.missing_word_penalty,
        extraWordPenalty: userSettings!.extra_word_penalty,
        successReward: userSettings!.success_reward
      } satisfies ErrorPenalties,
      current: progress
    };
  }

  async function handleSubmit() {
    if (!currentSection || !selectedMode || !userInput.trim() || saving || !userSettings) return;

    // A passage graded by meaning is measured on whether its points came
    // across, not on the wording. A missing point is scored like a missing
    // word, so both kinds of passage share one economy.
    let errors;
    if (gistMode) {
      gistResult = gradeGist(keyWords, userInput);
      errors = gistPassed(gistResult)
        ? []
        : gistResult.missed.map((word, index) => ({
            index,
            expected: word,
            actual: '',
            type: 'missing' as const
          }));
    } else {
      gistResult = null;
      errors = detectWordErrors(textToType(currentSection.section_text), userInput);
    }

    if (errors.length > 0) {
      checked = true;

      // The score drops once per visit, however many attempts it takes - but
      // every attempt is logged, because which words keep going wrong is the
      // one thing the attempt log is good for.
      if (scoreAlreadyDeducted) {
        await recordRetry({ ...currentRun(), errors });
        return;
      }

      scoreAlreadyDeducted = true;
      initialErrorCount = errors.length;
      initialErrors = errors;
      progress = await recordMiss({ ...currentRun(), errors });
      currentScore = scoreOf(progress, 'typed');
      return;
    }

    saving = true;
    checked = true;
    showSuccess = true;

    // A run that needed a retry still earns its point, but it does not count
    // towards the criterion: two clean runs in a row means two clean runs.
    progress = await recordHit({ ...currentRun(), cleanVisit: !scoreAlreadyDeducted });
    currentScore = scoreOf(progress, 'typed');

    setTimeout(() => {
      saving = false;
      showSuccess = false;

      if (continuations.length === 0) {
        // Der letzte Abschnitt ist durch, und jeder Besuch beginnt an der Wurzel:
        // das war ein ganzer Durchgang.
        countRun();
        goto(`/scripts/${scriptId}`);
      } else if (continuations.length === 1) {
        // One continuation is no decision - carry straight on, exactly as a
        // linear script always did.
        advanceTo(continuations[0]);
      } else {
        // A real fork: stop and let the answer decide where this goes.
        awaitingChoice = true;
        if (listenToObjection) playObjection();
      }
    }, 800);
  }

  /**
   * After a mistake: look at what went wrong, then recall it again from
   * nothing.
   *
   * Correcting the text in place with the original beside it is copying, and
   * copying is the one thing this exercise exists to replace. The passage is
   * covered again and the field is emptied, so the second attempt is an
   * attempt.
   */
  /**
   * One more prompt. There is no way back, as with covering the text: seen is
   * seen, and a counter that also goes down invites clicking the help away
   * instead of using it.
   */
  function revealNextPoint() {
    revealedPoints = revealOneMore(revealedPoints, keyPoints.length);
  }

  function openNote() {
    noteDraft = sectionNote;
    noteOpen = true;
  }

  /**
   * Written straight through: this page has no save button, and a note that
   * only lives until the next passage would be worse than none. The row in
   * memory is updated with it so the button shows at once that there is one.
   */
  async function saveNote(text: string) {
    noteOpen = false;
    const section = currentSection;
    if (!section) return;

    const note = text.trim();
    section.note = note;
    sections = sections;
    walked = walked;

    await db.from('script_sections').update({ note }).eq('id', section.id);
  }

  function retry() {
    userInput = '';
    pendingTranscript = '';
    interimText = '';
    checked = false;
    covered = true;
    // The key points close again too, for the same reason the text does: the
    // second go should be an attempt, not a copy of what was left on screen.
    revealedPoints = 0;
    gistResult = null;
  }

  /** Draws an answer and says it. The buttons stay hidden until it has been
   *  heard and the learner has decided where to go. */
  function playObjection() {
    spokenChoice = pickRandom(continuations);
    if (spokenChoice) speak(spokenChoice.label);
  }

  /** Ein ganzer Durchgang - für den Zähler „x von 100" im Kopf der Skriptseite. */
  function countRun() {
    if (!$currentUser || !scriptId) return;
    void recordScriptRun({
      userId: $currentUser.id,
      scriptId,
      channel: 'typed',
      scriptVersion: script?.current_version ?? ''
    });
  }

  function advanceTo(continuation: Continuation) {
    spokenChoice = null;
    cancelSpeech();
    void recordOtherAnswer(continuation.to.id);
    // Eine Übergabe in ein anderes Skript beendet dieses hier - auch das ist
    // ein Durchgang bis zum Ende.
    if (continuation.to.links_to_script_id) countRun();
    walked = [...walked, continuation.to];
    awaitingChoice = false;
    resetSection();
    loadProgress();
  }

  async function recordOtherAnswer(continuedTo: string | null) {
    const text = otherAnswer.trim();
    otherAnswer = '';
    showOtherAnswer = false;

    if (!text || !scriptId || !currentSection) return;
    await noteOpenAnswer({
      userId: $currentUser!.id,
      scriptId,
      fromSectionId: currentSection.id,
      answerText: text,
      continuedToSectionId: continuedTo
    });
  }

  function resetSection() {
    userInput = pendingTranscript;
    pendingTranscript = '';
    interimText = '';
    covered = false;
    revealedPoints = 0;
    gistResult = null;
    advancing = false;
    scoreAlreadyDeducted = false;
    initialErrorCount = 0;
    initialErrors = [];
    checked = false;
  }

  function handleKeyDown(e: KeyboardEvent) {
    if (e.key === 'Escape') {
      goto(`/scripts/${scriptId}`);
    }
    if ((e.ctrlKey || e.metaKey) && e.key === 'm') {
      if (!speechRecognition.isSupported) return;
      e.preventDefault();
      speechRecognition.toggle();
    }
  }
</script>

<svelte:head>
  <title>{t('scripts.e.practice.pageTitle', { title: script?.title || t('scripts.ui.skript') })}</title>
</svelte:head>

<svelte:window on:keydown={handleKeyDown} />

<div>
  {#if loading}
    <div class="flex justify-center items-center min-h-[400px]">
      <div class="w-12 h-12 border-4 border-muted border-t-primary rounded-full animate-spin"></div>
    </div>
  {:else if script && currentSection}
    {#if selectedMode}
      <div class="grid gap-6 lg:grid-cols-[minmax(0,1fr)_20rem] lg:items-start">
        <!-- Text first in the markup, so narrow screens stack it above the
             controls without any reordering. -->
        <div>
        {#if handoverScriptId}
          <!-- Nothing to recite here: this passage is the door into the next
               script, so the exercise hands over instead of asking for text. -->
          <div class="space-y-4 rounded-lg border border-primary/40 bg-primary/5 p-6">
            <div class="flex items-center gap-2 text-sm font-medium">
              <ArrowRightLeft class="h-4 w-4 text-primary" />
              {t('scripts.ui.uebergangZuEinemAnderenSkript')}
            </div>
            <p class="text-sm text-muted-foreground">
              {t('scripts.e.practice.handoverText', { title: handoverTitle })}
            </p>
            <Button onclick={() => goto(`/scripts/${handoverScriptId}/practice`)}>
              {t('scripts.e.practice.handoverButton', { title: handoverTitle })}
            </Button>
          </div>
        {:else}
        <div class="space-y-6">
          <!-- Directions stay visible in every mode, including the blind one:
               they are cues about what is happening, not text to memorise. -->
          {#if currentNotes.length > 0}
            <div class="flex flex-wrap gap-1.5">
              {#each currentNotes as note, index (index)}
                <span class="rounded bg-muted px-2 py-0.5 text-xs text-muted-foreground">
                  {note}
                </span>
              {/each}
            </div>
          {/if}

          {#if currentGoal}
            <!-- From level 4 the words are gone and the intention is the cue:
                 what this passage is for, not how it begins. -->
            <div class="rounded border-l-2 border-primary/50 bg-primary/5 px-3 py-2">
              <p class="text-xs uppercase tracking-wide text-muted-foreground">{t('scripts.e.practice.goal')}</p>
              <p class="text-sm">{currentGoal}</p>
            </div>
          {/if}

          {#if displayText}
            <div class="space-y-2">
              <p class="whitespace-pre-line text-sm leading-relaxed">{displayText}</p>
              {#if selectedMode === 1}
                <!-- Reading the text and copying it is not recall. It is read
                     once, then it goes away and the passage is written from
                     memory. -->
                <Button variant="outline" size="sm" onclick={() => (covered = true)}>
                  {t('scripts.ui.gelesenTextVerdecken')}
                </Button>
              {/if}
            </div>
          {:else if selectedMode === 1 && covered}
            <p class="text-sm italic text-muted-foreground">
              {t('scripts.ui.textVerdecktJetztAusDem')}
            </p>
          {/if}

          {#if openPoints.length > 0}
            <!--
              The prompts stand where the text would, not down by the button
              that uncovers them: they are what is left of the passage, and
              they are read in the same place as the passage itself.
            -->
            <div class="rounded border-l-2 border-muted-foreground/30 bg-muted/40 px-3 py-2">
              <p class="text-xs uppercase tracking-wide text-muted-foreground">{t('scripts.e.practice.keyPoints')}</p>
              <ol class="mt-1 list-inside list-decimal space-y-1 text-sm" aria-live="polite">
                {#each openPoints as point, index (index)}
                  <li>{point}</li>
                {/each}
              </ol>
            </div>
          {/if}

          {#if gistMode && checked && gistResult}
            <!-- The points, not the wording. Naming what was missed is the
                 whole feedback here - there is no single right sentence. -->
            <div class="space-y-2">
              <div class="flex items-center gap-2 text-sm font-medium">
                <FileCheck class="w-4 h-4" />
                <span>{t('scripts.ui.sinngemaessGeprueft')}</span>
              </div>
              <div class="flex flex-wrap gap-1.5">
                {#each gistResult.hits as word (word)}
                  <span class="rounded bg-success-subtle px-2 py-0.5 text-xs text-success-subtle-foreground">
                    {word}
                  </span>
                {/each}
                {#each gistResult.missed as word (word)}
                  <span class="rounded border border-dashed border-destructive-border px-2 py-0.5 text-xs text-destructive-subtle-foreground">
                    {t('scripts.e.practice.wordMissing', { word })}
                  </span>
                {/each}
              </div>
              {#if !gistPassed(gistResult)}
                <Button variant="outline" size="sm" onclick={retry}>
                  {t('scripts.ui.nochmalOhneVorlage')}
                </Button>
              {/if}
            </div>
          {/if}

          {#if checked && hasErrors && !gistMode}
            <div class="space-y-2">
              <div class="flex items-center gap-2 text-sm font-medium text-destructive-subtle-foreground">
                <FileCheck class="w-4 h-4" />
                <span>{t('scripts.ui.originalZumVergleich')}</span>
              </div>
              <WordDiff entries={comparison} />
              <Button variant="outline" size="sm" onclick={retry}>
                {t('scripts.ui.nochmalOhneVorlage')}
              </Button>
            </div>
          {/if}

          <div class="space-y-3">

            <InputGroup.Root class="rounded-lg border border-border/60 bg-muted/30">
              <InputGroup.Textarea
                class="min-h-[180px] px-4 pt-3.5 pb-2 font-mono text-base leading-relaxed md:text-sm"
                bind:value={userInput}
                placeholder={t('scripts.ui.beginnenSieHierZuTippen')}
                spellcheck="true"
                onkeydown={(e) => {
                  if (e.key === 'Enter' && e.ctrlKey && userInput.trim()) {
                    e.preventDefault();
                    handleSubmit();
                  }
                }}
              />

              {#if interimText}
                <p class="px-4 pb-2 text-sm italic text-muted-foreground">… {interimText}</p>
              {/if}

              <InputGroup.Addon align="block-end">

                <div class="flex items-center gap-2 flex-wrap w-full">
                  {#if dictationNotice}
                    <!-- Reached only when the browser cannot record at all. The
                         missing Web Speech API is no longer a reason here: this
                         page falls back to local recognition. -->
                    <div class="flex items-start gap-2 text-destructive-subtle-foreground text-xs flex-1">
                      <AlertCircle class="w-3.5 h-3.5 mt-0.5 shrink-0" />
                      <span class="font-medium">
                        {t('scripts.ui.dieserBrowserKannKeinAudio')}
                      </span>
                    </div>
                  {:else if speechRecognition.error}
                    <div class="flex items-center gap-2 text-destructive-subtle-foreground text-xs flex-1">
                      <XCircle class="w-3.5 h-3.5" />
                      <span class="font-medium">{speechRecognition.error}</span>
                    </div>
                  {:else if hasErrors}
                    <div class="flex items-center gap-2 text-destructive-subtle-foreground text-xs flex-1">
                      <XCircle class="w-3.5 h-3.5" />
                      <span class="font-medium">{t('scripts.ui.siehDirDieStelleAn')}</span>
                    </div>
                  {:else if speechRecognition.isListening}
                    <div class="flex items-center gap-2 text-success-subtle-foreground text-xs flex-1">
                      <div class="w-2 h-2 bg-success rounded-full animate-pulse"></div>
                      <span class="font-medium">
                        {#if interimText}
                          "{interimText}"
                        {:else}
                          {t('scripts.e.common.listening')}
                        {/if}
                      </span>
                    </div>
                  {:else}
                    <div class="flex-1"></div>
                  {/if}

                  {#if usingLocalDictation && whisper.status === 'loading'}
                    <span class="text-xs text-muted-foreground">
                      {t('scripts.e.practice.recognitionLoading', { percent: whisper.loadProgress })}
                    </span>
                  {/if}
                  <!--
                    Both sit next to the microphone rather than up by the text:
                    everything one does during a go is in this one bar, and the
                    passage above stays something to read.
                  -->
                  {#if offerPoints && hiddenPoints > 0}
                    <!-- How many are left is written out, otherwise one clicks
                         on through instead of trying once more. -->
                    <span class="text-xs text-muted-foreground">
                      {t('scripts.e.practice.pointsLeft', { left: hiddenPoints, total: keyPoints.length })}
                    </span>
                    <Button
                      variant="outline"
                      size="icon"
                      class="h-9 w-9"
                      aria-label={openPoints.length === 0
                        ? t('scripts.ui.ichKommeNichtWeiterStichpunkt')
                        : t('scripts.ui.nochEinenStichpunktZeigen')}
                      title={openPoints.length === 0
                        ? t('scripts.ui.ichKommeNichtWeiter')
                        : t('scripts.ui.nochEinStichpunkt')}
                      onclick={revealNextPoint}
                    >
                      <Lightbulb size={16} />
                    </Button>
                  {/if}

                  {#if notesEnabled}
                    <Button
                      variant="outline"
                      size="icon"
                      class="h-9 w-9 {sectionNote ? 'text-primary' : ''}"
                      aria-label={sectionNote ? t('scripts.ui.notizBearbeiten') : t('scripts.ui.notizSchreiben')}
                      title={sectionNote ? t('scripts.ui.notizBearbeiten') : t('scripts.ui.notizSchreiben')}
                      onclick={openNote}
                    >
                      <StickyNote size={16} fill={sectionNote ? 'currentColor' : 'none'} />
                    </Button>
                  {/if}

                  <DictationButton
                    recognition={speechRecognition}
                    size="sm"
                    onunavailable={showDictationNotice}
                  />

                  <Button
                   
                    size="sm"
                    onclick={handleSubmit}
                    disabled={!userInput.trim() || saving}
                  >
                    {#if saving}
                      <span class="flex items-center gap-2">
                        <span class="w-3.5 h-3.5 border-2 border-primary-foreground border-t-transparent rounded-full animate-spin"></span>
                        {t('scripts.e.common.saving')}
                      </span>
                    {:else}
                      {isLastSection ? t('scripts.ui.fertig') : t('scripts.ui.naechsterAbschnitt')}
                    {/if}
                  </Button>
                </div>
              </InputGroup.Addon>
            </InputGroup.Root>
          </div>
        </div>
        {/if}
        </div>

        <aside class="space-y-4 lg:sticky lg:top-20">
          <div class="rounded-lg border border-muted bg-muted/30 p-3 text-sm">
            {#if currentSection}
              <p class="font-medium">{sectionName(currentSection, sections.indexOf(currentSection))}</p>
              <p class="text-xs text-muted-foreground">
                {modeLabel}{#if gistMode}{t('scripts.e.practice.byMeaning')}{/if}
              </p>
            {:else}
              <p class="font-medium">{modeLabel}</p>
            {/if}
            {#if tree.hasForks && canSpeak()}
              <label class="mt-2 flex items-start gap-2 text-xs text-muted-foreground">
                <input type="checkbox" bind:checked={listenToObjection} class="mt-0.5" />
                <span>
                  <span class="inline-flex items-center gap-1 font-medium text-foreground">
                    <Ear size={12} /> {t('scripts.ui.einwandAnhoeren')}
                  </span><br />
                  {t('scripts.ui.dieAntwortWirdGesprochenStatt')}
                </span>
              </label>
            {/if}

            <p class="mt-1 text-muted-foreground">
              {#if tree.isBranching}
                {t('scripts.e.practice.step', { n: walked.length })}
              {:else}
                {t('scripts.e.practice.sectionOf', { n: walked.length, total: sections.length })}
              {/if}
              {t('scripts.e.practice.confidence', { score: currentScore.toFixed(1) })}
            </p>
          </div>

        {#if awaitingChoice}
          <!--
            A real fork. The listed answers continue the run; the free-text
            field catches what no branch covers, so nothing dead-ends and the
            objection is kept for the tree editor.
          -->
          <div class="space-y-3 rounded-lg border border-primary/40 bg-primary/5 p-4">
            <p class="text-sm font-medium">{t('scripts.ui.wasHatDeinGegenueberGeantwortet')}</p>

            {#if listenToObjection && spokenChoice}
              <!-- The answer has been said out loud and is deliberately not
                   written here: reading it would replace the recognising. -->
              <div class="space-y-2 rounded border border-dashed border-primary/40 p-3">
                <p class="text-sm text-muted-foreground">
                  {t('scripts.ui.dieAntwortWurdeGesprochenErkannt')}
                </p>
                <div class="flex flex-wrap gap-2">
                  <Button size="sm" variant="outline" onclick={() => speak(spokenChoice!.label)}>
                    <Volume2 size={14} class="mr-1.5" />{t('scripts.ui.nochmalHoeren')}
                  </Button>
                  <Button size="sm" onclick={() => advanceTo(spokenChoice!)}>
                    {t('scripts.e.practice.next')}
                  </Button>
                  <Button size="sm" variant="ghost" onclick={() => (spokenChoice = null)}>
                    {t('scripts.ui.antwortenZeigen')}
                  </Button>
                </div>
              </div>
            {:else}
              <div class="flex flex-wrap gap-2">
                {#each continuations as continuation (continuation.branchId ?? continuation.to.id)}
                  <Button size="sm" onclick={() => advanceTo(continuation)}>
                    {continuation.label}
                  </Button>
                {/each}
              </div>
            {/if}

            {#if showOtherAnswer}
              <textarea
                bind:value={otherAnswer}
                rows="2"
                placeholder={t('scripts.ui.zBNeinWirHaben')}
                class="w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
              ></textarea>
            {:else}
              <button
                type="button"
                class="text-xs text-muted-foreground underline"
                on:click={() => (showOtherAnswer = true)}
              >
                {t('scripts.ui.etwasAnderesGeantwortet')}
              </button>
            {/if}
          </div>
        {/if}

        {#if showSuccess}
          <div class="mb-4 rounded-lg border border-success-border bg-success-subtle p-3">
            <div class="flex items-center gap-2">
              <CheckCircle class="w-5 h-5 text-success" />
              <span class="font-medium text-success-subtle-foreground">
                {t('scripts.e.practice.correct', { next: isLastSection ? t('scripts.ui.skriptAbgeschlossen') : t('scripts.ui.weiterZumNaechstenAbschnitt') })}
              </span>
            </div>
          </div>
        {/if}

        {#if scoreAlreadyDeducted && !showSuccess}
          <div class="mb-4 rounded-lg border border-warning-border bg-warning-subtle p-3">
            <div class="flex items-center gap-2">
              <AlertCircle class="w-5 h-5 text-warning" />
              <span class="font-medium text-warning-subtle-foreground">{t('scripts.ui.punktWurdeAbgezogenFehlerGemacht')}</span>
            </div>
          </div>
        {/if}

        {#if previousSections.length > 0}
          <div class="space-y-4 mb-8">
            <!--
              Only the names. The passages already done used to stand here in
              full, which put half the chain on screen as a crib sheet right
              where the next one was supposed to be recalled.
            -->
            {#each previousSections as section, index}
              <details class="opacity-60">
                <summary class="cursor-pointer text-xs font-medium uppercase tracking-wide text-muted-foreground">
                  {sectionName(section, sections.indexOf(section))}
                </summary>
                <p class="mt-1 text-sm leading-relaxed">{textToType(section.section_text)}</p>
              </details>
            {/each}
          </div>
        {/if}

        {#if !checked && liveIssues.length > 0}
          <div class="flex flex-col gap-2 w-full mb-3 p-3 rounded-md border border-destructive-border bg-destructive-subtle">
            <div class="flex items-center gap-2 text-destructive-subtle-foreground text-xs font-semibold">
              <AlertCircle class="w-4 h-4" />
              <span>{t('scripts.ui.abweichungenVomOriginal')}</span>
            </div>
            <div class="flex flex-wrap gap-2">
              {#each liveIssues as issue, index (index)}
                <div class="flex items-center gap-1.5 text-xs bg-card px-2 py-1 rounded border border-destructive-border">
                  {#if issue.type === 'wrong'}
                    <span class="text-destructive font-mono font-semibold line-through">{issue.actual}</span>
                    <span class="text-muted-foreground">→</span>
                    <span class="text-success font-mono font-medium">{issue.expected}</span>
                  {:else if issue.type === 'extra'}
                    <span class="text-destructive font-mono font-semibold line-through">{issue.actual}</span>
                    <span class="text-muted-foreground">{t('scripts.ui.zuViel')}</span>
                  {:else}
                    <span class="text-success font-mono font-medium">{issue.expected}</span>
                    <span class="text-muted-foreground">{t('scripts.e.practice.missing')}</span>
                  {/if}
                </div>
              {/each}
            </div>
          </div>
        {/if}
        </aside>
      </div>
    {/if}
  {/if}
</div>

<!-- Außerhalb der Karte: ein `<dialog>` liegt im Top Layer, sein Platz im
     Markup entscheidet nur, wo der Fokus herkommt. -->
<SectionNoteDialog
  open={noteOpen}
  text={noteDraft}
  onsave={saveNote}
  onclose={() => (noteOpen = false)}
/>
