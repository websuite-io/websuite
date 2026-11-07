<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { BRAND } from '#core/design/brand/brand.ts';
  import { onMount, onDestroy } from 'svelte';
  import { goto } from '$app/navigation';
  import { page } from '$app/state';
  import { db } from '#core/api/db.ts';
  import { loadPracticeSettings } from '#modules/scripts/frontend/lib/practiceSettings.ts';
  import type { ScriptSettings } from '#modules/scripts/frontend/lib/settings.ts';
  import { currentUser, requireUser } from '#core/auth/auth.ts';
  import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
  import type { Script, ScriptSection } from '#modules/scripts/frontend/types.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Card, CardContent } from '#core/design/ui/card/index.ts';
  import {
    ArrowLeft, Mic, Square, RotateCcw, CircleAlert, CircleCheck, Cpu, Cloud,
    Video, MicOff, Trash2, ArrowRightLeft
  } from '@lucide/svelte';
  import { useSpeechRecognition } from '#modules/scripts/frontend/lib/speechRecognition.svelte.ts';
  import {
    useLocalRecognition,
    hasLocalRecognition,
    localModels
  } from '#modules/scripts/frontend/lib/localRecognition.svelte.ts';
  import { DEFAULT_WHISPER_MODEL } from '#modules/scripts/frontend/lib/settings.ts';
  import { usesLocalRecognition } from '#modules/scripts/frontend/lib/recognitionChoice.ts';
  import { mediaDevices } from '#core/platform/mediaDevices.svelte.ts';
  import {
    buildTree, branchesFrom, initialPath, loadBranches, loadScriptTitles, noteOpenAnswer
  } from '#modules/scripts/frontend/lib/scriptTree.ts';
  import type { ScriptBranch } from '#modules/scripts/frontend/types.ts';
  import { useAudioRecorder, useVideoRecorder } from '#modules/scripts/frontend/lib/mediaRecorder.svelte.ts';
  import { saveRecording as persistRecording } from '#modules/scripts/frontend/lib/recordingStorage.ts';
  import { analyzeRecording } from '#modules/scripts/frontend/lib/speechAnalysis.ts';
  import { evaluateDelivery, type RuleResult } from '#modules/scripts/frontend/lib/deliveryRules.ts';
  import { clampCueLevel, maskWord } from '#modules/scripts/frontend/lib/cueLevels.ts';
  import { ToggleGroup, type ToggleOption } from '#core/design/ui/toggle-group/index.ts';
  import { BookOpen, ClipboardCheck, Wand2 } from '@lucide/svelte';
  import { loadProgressMap, recordHit, recordMiss, scoreOf } from '#modules/scripts/frontend/lib/progressStore.ts';
  import { withoutFillers } from '#modules/scripts/frontend/lib/fillers.ts';
  import type { LearningProgress } from '#modules/scripts/frontend/types.ts';
  import type { WordError } from '#modules/scripts/frontend/lib/errorDetection.ts';
  import DeliveryReport from '#modules/scripts/frontend/components/DeliveryReport.svelte';
  import { saveDeliveryRun, loadDeliveryRuns, type DeliveryRun } from '#modules/scripts/frontend/lib/deliveryRuns.ts';
  import { recordScriptRun } from '#modules/scripts/frontend/lib/scriptRunCount.ts';
  import { isFullSpokenRun } from '#modules/scripts/frontend/lib/scriptRuns.ts';
  import DeviceSelect from '#core/platform/DeviceSelect.svelte';
  import Contributions from '#core/shell/Contributions.svelte';
  import type { RunFeedbackProps } from '#modules/scripts/frontend/lib/runFeedback.ts';
  import {
    tokenizeScript,
    createState,
    consumeText,
    extendState,
    summarize,
    DEFAULT_OPTIONS,
    STRICT_OPTIONS,
    type ReadAlongState,
    type ScriptToken as MarkupToken
  } from '#modules/scripts/frontend/lib/readAlong.ts';

  type EngineChoice = 'auto' | 'webspeech' | 'local';

  interface ScriptToken extends MarkupToken {
    sectionIndex: number;
  }

  let script = $state<Script | null>(null);
  let sections = $state<ScriptSection[]>([]);
  let loading = $state(true);

  /*
   * Erkennung und Modell kommen vom Konto.
   *
   * Vorher war beides reiner Sitzungszustand: ein 250-MB-Modell musste man nach
   * *jedem* Neuladen neu wählen. Jetzt steht der Wunsch in `user_settings`, und
   * diese Seite löst ihn gegen das auf, was dieser Browser kann - Web Speech
   * fehlt in Firefox, und das ist eine Eigenschaft des Geräts, nicht des Kontos.
   *
   * Der Umschalter unten bleibt trotzdem: wenn eine Erkennung mitten in einer
   * Übung schlecht läuft, will man sie sofort wechseln können, ohne in die
   * Einstellungen zu gehen. Das gilt dann nur für diese Sitzung - das Konto
   * ändert man dort, wo ein Speichern-Knopf in Sicht ist.
   */
  let engineChoice = $state<EngineChoice>('auto');
  let whisperModel = $state<string>(DEFAULT_WHISPER_MODEL);
  let heard = $state('');
  /** Advanced only by finalised speech - this is the state we keep. */
  let confirmed = $state<ReadAlongState>(createState([]));

  const webSpeech = useSpeechRecognition();
  const whisper = useLocalRecognition();

  type CaptureMode = 'off' | 'audio' | 'video';
  // Audio by default - three of the five delivery rules need sound, and
  // nothing leaves the machine unless the take is explicitly saved.
  let captureMode = $state<CaptureMode>('audio');
  let saving = $state(false);
  let saveError = $state('');
  let saved = $state(false);
  let previewEl = $state<HTMLVideoElement | null>(null);

  let deliveryRules = $state<RuleResult[]>([]);
  let analysing = $state(false);
  let analysisError = $state('');
  /** Wall clock of the run, so tempo and clarity work without a recording. */
  let runStartedAt = 0;
  let runSeconds = $state(0);
  /** When the cursor reached which word, relative to the start of the run.
   *  Without this there is no way to chart tempo or clarity over time - the
   *  matcher itself never touches a clock. */
  let wordTimings: { t: number; cursor: number }[] = [];
  let history = $state<DeliveryRun[]>([]);

  /** Probed once. The only place that explains why recording is impossible
   *  over a LAN IP, which is the most common way to get stuck here. */
  let capabilities = $state({
    hasMediaDevices: false,
    hasGetUserMedia: false,
    hasMediaRecorder: false,
    isSecureContext: false,
    protocol: ''
  });

  /** The section the cursor sat on when the run began - a recording started
   *  halfway through belongs there, not to the first section. */
  let sectionIdAtStart = $state<string | null>(null);
  /** Wo der laufende Durchgang begann - ein ganzer zählt nur ab dem ersten Wort. */
  let runStartCursor = 0;

  let branches = $state<ScriptBranch[]>([]);
  let scriptTitles = $state<{ id: string; title: string }[]>([]);
  /** The passages actually walked, in the order they were chosen. */
  let walked = $state<ScriptSection[]>([]);
  /** Free-text answer for the case no branch covers what was said. */
  let otherAnswer = $state('');
  let showOtherAnswer = $state(false);

  /**
   * Marking mode. Off, this is a teleprompter: the text is there and the
   * tracker is forgiving on purpose. On, the passage is covered by its cue
   * level and every skipped word counts - which is the only way saying a
   * script out loud can ever move a score.
   */
  let examMode = $state(false);
  let progressBySection = $state(new Map<string, LearningProgress>());
  let userSettings = $state<ScriptSettings | null>(null);
  /** Passages already marked in this run, so the effect below fires once. */
  let scored = $state(new Set<string>());
  /** The last-mile checklist, dismissed once per visit. */
  let conditionsDismissed = $state(false);
  /** How many unplaceable words had been heard when the last passage ended. */
  let ignoredAtLastSection = 0;

  const audioRecorder = useAudioRecorder();
  const videoRecorder = useVideoRecorder();
  let capture = $derived(captureMode === 'video' ? videoRecorder : audioRecorder);

  let scriptId = $derived(page.params.id);

  let tree = $derived(buildTree(script, sections, branches));

  // The words come from the path actually walked, not from the whole script.
  // A script without branches hands over all its sections at once, so the
  // linear case is just a tree that never forks - no second code path.
  // Stage directions and blanks travel with the tokens so they stay on screen,
  // but they are not renumbered into the words being checked: `wordIndex`
  // counts only what is actually said, across the whole path.
  let tokens = $derived.by<ScriptToken[]>(() => {
    const out: ScriptToken[] = [];
    let wordIndex = 0;
    walked.forEach((section, sectionIndex) => {
      for (const token of tokenizeScript(section.section_text)) {
        out.push({
          ...token,
          sectionIndex,
          wordIndex: token.wordIndex >= 0 ? wordIndex++ : -1
        });
      }
    });
    return out;
  });

  /** Only the tokens that are checked, indexed exactly like the statuses. */
  let wordTokens = $derived(tokens.filter((token) => token.wordIndex >= 0));

  /**
   * Where each walked passage begins and ends in the stream of checked words.
   * The run is one continuous list of words, but a score belongs to a
   * passage, so marking needs the boundaries back.
   */
  let sectionRanges = $derived.by(() => {
    const ranges = walked.map(() => ({ from: -1, to: -1 }));
    wordTokens.forEach((token, index) => {
      const range = ranges[token.sectionIndex];
      if (!range) return;
      if (range.from === -1) range.from = index;
      range.to = index + 1;
    });
    return ranges;
  });

  /**
   * How a word is shown. Outside marking mode, as written - this is a
   * teleprompter. Inside it, a word not yet spoken is covered according to
   * the passage's cue level, so the run is recall and not reading aloud.
   * Words already said stay visible: that is the feedback.
   */
  function shownWord(token: ScriptToken, status: string | undefined): string {
    if (!examMode || status !== 'pending') return token.text;
    const level = cueLevelOf(walked[token.sectionIndex]?.id);
    if (level <= 1) return token.text;
    if (level === 2) return maskWord(token.text);
    return '·'.repeat(Math.max(2, Math.min(token.text.length, 6)));
  }

  /** How much of a passage is covered while it is being said, by how safely
   *  it has been spoken before. */
  function cueLevelOf(sectionId: string | undefined): number {
    if (!sectionId) return 1;
    const row = progressBySection.get(sectionId) ?? null;
    return clampCueLevel(row?.cue_level, scoreOf(row, 'spoken'));
  }
  let expectedWords = $derived(wordTokens.map((token) => token.word));

  // Grouped once rather than filtered per paragraph on every render: the
  // cursor moves several times a second while listening.
  let paragraphs = $derived.by(() => {
    const groups: { index: number; token: ScriptToken }[][] = walked.map(() => []);
    tokens.forEach((token, index) => groups[token.sectionIndex]?.push({ index, token }));
    return groups;
  });

  // Web Speech reacts within a fraction of a second, so it wins wherever it
  // exists. Whisper runs locally and is the only option in Firefox.
  // Ohne die Erweiterung `scripts.whisper` gibt es nur die Erkennung des Browsers.
  let usingLocal = $derived(usesLocalRecognition(engineChoice, webSpeech.isSupported, hasLocalRecognition()));
  let engine = $derived(usingLocal ? whisper : webSpeech);

  // Words that are still being recognised are folded on top of the confirmed
  // state on every keystroke of speech, so the highlight follows along while
  // you talk instead of jumping forward once a sentence is finalised. It is
  // recomputed from `confirmed` each time and never written back, so an
  // interim guess that the engine later revises cannot corrupt the result.
  /**
   * Die Wahlmöglichkeiten der Seitenleiste.
   *
   * Der Hinweistext ist hier kein Beiwerk: in der Leiste steht nur noch das
   * Symbol, also ist das hier die einzige Stelle, an der überhaupt erklärt
   * wird, was die Möglichkeit tut.
   */
  const MODE_OPTIONS: ToggleOption<'follow' | 'exam'>[] = [
    {
      value: 'follow',
      label: t('scripts.msg.mitlesen'),
      icon: BookOpen,
      hint: t('scripts.msg.teleprompterDerTextStehtDa')
    },
    {
      value: 'exam',
      label: t('scripts.msg.pruefen'),
      icon: ClipboardCheck,
      hint: t('scripts.msg.derTextIstVerdecktUnd')
    }
  ];

  const CAPTURE_OPTIONS: ToggleOption<CaptureMode>[] = [
    { value: 'off', label: t('scripts.msg.keiner'), icon: MicOff, hint: t('scripts.msg.nichtsAufzeichnenNurUeben') },
    {
      value: 'audio',
      label: 'Audio',
      icon: Mic,
      hint: t('scripts.msg.tonMitschneidenNoetigFuerLautstaerke')
    },
    {
      value: 'video',
      label: 'Video',
      icon: Video,
      hint: t('scripts.msg.bildUndTonMitschneidenFuer')
    }
  ];

  let engineOptions = $derived<ToggleOption<EngineChoice>[]>(([
    {
      value: 'auto',
      label: t('scripts.msg.automatisch'),
      icon: Wand2,
      hint: t('scripts.msg.nimmtDieBrowserErkennungWo')
    },
    {
      value: 'webspeech',
      label: t('scripts.msg.browser'),
      icon: Cloud,
      hint: t('scripts.msg.erkennungDesBrowsersSchnellAber'),
      disabled: !webSpeech.isSupported,
      disabledHint: t('scripts.msg.inDiesemBrowserNichtVerfuegbar')
    },
    {
      value: 'local',
      label: t('scripts.msg.lokal'),
      icon: Cpu,
      hint: t('scripts.msg.whisperAufDiesemGeraetVerlaesst')
    }
    // „Lokal“ nur mit der Erweiterung `scripts.whisper`.
  ] satisfies ToggleOption<EngineChoice>[]).filter((option) => option.value !== 'local' || hasLocalRecognition()));

  let matchOptions = $derived(examMode ? STRICT_OPTIONS : DEFAULT_OPTIONS);

  let tracking = $derived(
    engine.supportsInterim && engine.currentTranscript
      ? consumeText(expectedWords, confirmed, engine.currentTranscript, matchOptions)
      : confirmed
  );

  let progress = $derived(summarize(tracking));
  let percent = $derived(Math.round(progress.ratio * 100));
  let currentSectionIndex = $derived(
    wordTokens[Math.min(tracking.cursor, wordTokens.length - 1)]?.sectionIndex ?? 0
  );
  let currentSection = $derived(walked[walked.length - 1]);

  // A handover passage carries no text: reaching it ends the run here and
  // offers the next script instead of asking for more words.
  let handoverScriptId = $derived(currentSection?.links_to_script_id ?? null);
  let handoverTitle = $derived(
    handoverScriptId
      ? (scriptTitles.find((entry) => entry.id === handoverScriptId)?.title ?? t('scripts.p.audio.otherScript'))
      : ''
  );

  /** True once the last passage on the path has been spoken to the end. */
  let atDecisionPoint = $derived(
    expectedWords.length > 0 && confirmed.cursor >= expectedWords.length
  );

  /**
   * Dasselbe Ende, nur früher bemerkt.
   *
   * `confirmed` wächst erst, wenn die Erkennung ein Stück endgültig macht -
   * bei Web Speech nach einer Sprechpause, bei der lokalen Erkennung mit dem
   * nächsten Durchlauf. In der Zwischenzeit steht längst fest, dass der
   * Abschnitt gesprochen ist, und man wartet trotzdem auf den nächsten Text.
   *
   * Die laufende Erkennung weiss es sofort. Sie darf hier nur nicht zucken:
   * ein Zwischenergebnis, das kurz über das letzte Wort hinausschiesst, wird
   * im nächsten Augenblick zurückgenommen. Deshalb zählt es erst, wenn es
   * sich eine Viertelsekunde lang nicht mehr bewegt hat - lange genug, dass
   * ein Ausreisser vorbei ist, kurz genug, dass es sich nicht nach Warten
   * anfühlt.
   */
  const SETTLE_MS = 250;
  let interimAtEnd = $state(false);

  $effect(() => {
    const atEnd = expectedWords.length > 0 && tracking.cursor >= expectedWords.length;
    if (!atEnd) {
      interimAtEnd = false;
      return;
    }
    const timer = setTimeout(() => (interimAtEnd = true), SETTLE_MS);
    return () => clearTimeout(timer);
  });

  /**
   * Weiterschalten darf die schnelle Erkennung, den Lauf beenden nicht.
   * Einen Abschnitt zu früh weiterzublättern kostet nichts - der Text läuft
   * einfach weiter. Einen Lauf zu früh zu beenden hielte die Aufnahme an.
   */
  let decisionReady = $derived(atDecisionPoint || interimAtEnd);
  let openBranches = $derived(decisionReady ? branchesFrom(tree, currentSection?.id) : []);
  /** Safety valve: a branch pointing backwards could otherwise be followed
   *  forever by the auto-continue above. */
  const MAX_PATH = 200;

  // Deliberately based on the confirmed state, not the live overlay: an
  // interim guess that briefly overshoots the last word must not end the run.
  // A branching script is only finished where no answer leads on.
  let finished = $derived(atDecisionPoint && openBranches.length === 0);

  // Live check: words of the script that were passed without being said, and
  // recognised words that belong to no upcoming word at all.
  let skippedWords = $derived(
    wordTokens.filter((_, i) => tracking.statuses[i] === 'skipped').map((t) => t.text)
  );
  let unmatched = $derived(tracking.ignored.slice(-6));
  /**
   * Shown before a blind run: the conditions of the real thing.
   *
   * What is practised is always practised together with where and how - so a
   * script rehearsed sitting down, reading along, in silence, comes back
   * worst exactly where it is needed. On the last level there is no text left
   * to lean on anyway, which is the moment to make the rest match too.
   */
  let showConditions = $derived(
    examMode &&
      !conditionsDismissed &&
      !engine.isListening &&
      cueLevelOf(currentSection?.id) >= 4
  );
  let busy = $derived(whisper.status === 'loading');

  /** Der Name des Modells, das gerade läuft - zum Anzeigen, nicht zum Wählen. */
  let whisperLabel = $derived(
    t(localModels().find((model) => model.id === whisperModel)?.label ?? whisperModel)
  );
  let hasUnsavedTake = $derived(!!capture.recordedBlob && !capture.isRecording);

  function handleTranscript(text: string) {
    if (!expectedWords.length) return;
    heard = (heard ? `${heard} ${text}` : text).slice(-300);

    const before = confirmed.cursor;
    confirmed = consumeText(expectedWords, confirmed, text, matchOptions);
    if (runStartedAt && confirmed.cursor > before) {
      wordTimings.push({ t: (Date.now() - runStartedAt) / 1000, cursor: confirmed.cursor });
    }
  }

  // Keeps the current word in view, so the script scrolls itself like a
  // teleprompter instead of being paged by hand.
  $effect(() => {
    const cursor = tracking.cursor;
    if (!engine.isListening) return;
    const element = document.getElementById(`word-${cursor}`);
    element?.scrollIntoView({ behavior: 'smooth', block: 'center' });
  });

  // Live camera preview while recording video.
  $effect(() => {
    const el = previewEl;
    const live = videoRecorder.stream;
    if (!el) return;
    if (el.srcObject !== live) el.srcObject = live;
  });

  /**
   * Exactly one continuation means there is nothing to decide, so the text
   * simply carries on - a chain of passages reads as continuously as a linear
   * script did. Only a real fork stops and asks.
   */
  $effect(() => {
    if (openBranches.length !== 1) return;
    if (walked.length >= MAX_PATH) return;
    chooseBranch(openBranches[0]);
  });

  // Reaching the last word ends the run on its own.
  $effect(() => {
    if (finished && engine.isListening) void stopEngines();
  });

  onMount(async () => {
    if (!(await requireUser())) return;

    capabilities = {
      hasMediaDevices: !!navigator.mediaDevices,
      hasGetUserMedia: typeof navigator.mediaDevices?.getUserMedia === 'function',
      hasMediaRecorder: !!window.MediaRecorder,
      isSecureContext: window.isSecureContext,
      protocol: window.location.protocol
    };

    void mediaDevices.refresh();
    mediaDevices.startWatching();

    // Zuerst laden: `loadScript` holt die Einstellungen, und Whisper muss mit
    // dem Modell starten, das dort steht - sonst lädt es erst die Vorgabe
    // herunter und danach noch einmal das gewünschte.
    await loadScript();

    webSpeech.initialize(handleTranscript);
    whisper.initialize(handleTranscript, { model: whisperModel, language: 'de' });

    loading = false;
  });

  onDestroy(() => {
    webSpeech.destroy();
    whisper.destroy();
    audioRecorder.reset();
    videoRecorder.reset();
    mediaDevices.stopWatching();
  });

  async function loadScript() {
    if (!$currentUser) return;

    const { data: scriptData, error: scriptError } = await db
      .from('scripts')
      .select('*')
      .eq('id', scriptId)
      .eq('user_id', $currentUser.id)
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
      .order('section_order', { ascending: true });

    sections = sectionsData ?? [];
    branches = scriptId ? await loadBranches(scriptId) : [];
    scriptTitles = await loadScriptTitles($currentUser!.id);
    resetPath();

    if (scriptId) history = await loadDeliveryRuns($currentUser.id, scriptId);

    progressBySection = await loadProgressMap(
      $currentUser.id,
      sections.map((section) => section.id)
    );

    // Dieselben Punktabzüge wie die Tippübung - ein Abschnitt, eine Rechnung.
    // Der Lader kennt die Vorgaben, die Seite muss sie nicht noch einmal führen.
    const eigene = await loadPracticeSettings();
    userSettings = eigene;

    // Der Wunsch vom Konto. Ob er sich erfüllen lässt, entscheidet `usingLocal`
    // weiter unten - `auto` ist genau dafür da.
    engineChoice = eigene.speech_engine;
    whisperModel = eigene.whisper_model;
  }

  function resetTracking(startIndex = 0) {
    confirmed = createState(expectedWords, startIndex);
    heard = '';
    scored = new Set();
    ignoredAtLastSection = 0;
  }

  /**
   * Turns what was heard for one passage into the same kind of mistakes the
   * typing exercise produces, so both sides of a passage are scored by the
   * same rules and the same user-set penalties.
   *
   * A word that was passed without being said is missing; one that only came
   * close is wrong. Words that fit nowhere are extra - minus the filler,
   * which has a rule of its own and must not be punished twice.
   */
  function errorsFor(from: number, to: number, extras: string[]): WordError[] {
    const errors: WordError[] = [];

    for (let i = from; i < to; i++) {
      const status = confirmed.statuses[i];
      const expected = wordTokens[i]?.word ?? '';
      if (status === 'skipped') {
        errors.push({ index: i - from, expected, actual: '', type: 'missing' });
      } else if (status === 'approximate') {
        errors.push({ index: i - from, expected, actual: '', type: 'wrong' });
      }
    }

    for (const word of withoutFillers(extras)) {
      errors.push({ index: to - from, expected: '', actual: word, type: 'extra' });
    }

    return errors;
  }

  /**
   * Marks a passage the moment it has been spoken to the end, rather than at
   * the end of the whole run: a branching script may never reach an end, and
   * waiting would mean most runs scored nothing at all.
   */
  async function scoreSection(sectionIndex: number) {
    const section = walked[sectionIndex];
    const range = sectionRanges[sectionIndex];
    if (!section || !range || range.from < 0 || !$currentUser || !userSettings) return;
    if (scored.has(section.id)) return;

    scored = new Set([...scored, section.id]);

    const extras = confirmed.ignored.slice(ignoredAtLastSection);
    ignoredAtLastSection = confirmed.ignored.length;

    const spoken = wordTokens
      .slice(range.from, range.to)
      .filter((_, i) => confirmed.statuses[range.from + i] !== 'skipped')
      .map((token) => token.text)
      .join(' ');

    const run = {
      userId: $currentUser.id,
      sectionId: section.id,
      channel: 'spoken' as const,
      mode: cueLevelOf(section.id) as 1 | 2 | 3 | 4 | 5,
      text: spoken,
      scriptVersion: script?.current_version ?? '',
      penalties: {
        wrongWordPenalty: userSettings.wrong_word_penalty,
        missingWordPenalty: userSettings.missing_word_penalty,
        extraWordPenalty: userSettings.extra_word_penalty,
        successReward: userSettings.success_reward
      },
      current: progressBySection.get(section.id) ?? null
    };

    const errors = errorsFor(range.from, range.to, extras);
    const updated = errors.length
      ? await recordMiss({ ...run, errors })
      : await recordHit({ ...run, cleanVisit: true });

    if (updated) progressBySection = new Map(progressBySection).set(section.id, updated);
  }

  // Only in marking mode: a teleprompter run must not quietly change scores
  // behind the reader's back.
  $effect(() => {
    if (!examMode) return;
    const cursor = confirmed.cursor;
    sectionRanges.forEach((range, index) => {
      if (range.to > 0 && cursor >= range.to) void scoreSection(index);
    });
  });

  /** Back to the entry node, or to the full list for a linear script. */
  function resetPath() {
    walked = initialPath(tree);
    otherAnswer = '';
    showOtherAnswer = false;
    resetTracking();
  }

  /**
   * Takes a branch. The passage is appended, so every word index already
   * spoken keeps its meaning - the state is grown, never rebuilt, or the
   * progress so far would be thrown away.
   */
  function chooseBranch(branch: ScriptBranch) {
    const next = tree.byId.get(branch.to_section_id);
    if (!next) return;

    void recordOtherAnswer(branch.to_section_id);
    walked = [...walked, next];
    confirmed = extendState(confirmed, expectedWords.length);
  }

  /** Stores a free-text answer, if one was noted, and clears the field. */
  async function recordOtherAnswer(continuedTo: string | null) {
    const text = otherAnswer.trim();
    otherAnswer = '';
    showOtherAnswer = false;

    if (!text || !$currentUser || !scriptId || !currentSection) return;
    await noteOpenAnswer({
      userId: $currentUser.id,
      scriptId,
      fromSectionId: currentSection.id,
      answerText: text,
      continuedToSectionId: continuedTo
    });
  }

  /** Replaces the old arrow-key navigation: click a word to start there. */
  function startAt(index: number) {
    if (engine.isListening) return;
    resetTracking(index);
  }

  async function stopEngines() {
    const wasRunning = engine.isListening;

    if (webSpeech.isListening) webSpeech.stop();
    if (whisper.isListening) await whisper.stop();
    if (audioRecorder.isRecording) audioRecorder.stop();
    if (videoRecorder.isRecording) videoRecorder.stop();

    if (wasRunning && runStartedAt) {
      runSeconds = (Date.now() - runStartedAt) / 1000;
      runStartedAt = 0;
      countIfFullRun();
      void evaluateRun();
    }
  }

  /**
   * Tempo and clarity come from the read-along run and work without a
   * recording; loudness, breathing and pitch need the audio, so they are only
   * filled in when a take was captured.
   */
  async function evaluateRun() {
    const input = {
      audio: null,
      durationSec: runSeconds,
      exactWords: progress.correct,
      approximateWords: progress.approximate,
      unmatchedWords: confirmed.ignored.length,
      // The words the tracker could not place are mostly filler - counted
      // here rather than thrown away.
      ignoredWords: confirmed.ignored,
      wordTimings,
      statuses: confirmed.statuses
    };

    deliveryRules = evaluateDelivery(input);

    // The blob only exists after MediaRecorder's stop event has been queued
    // and handled, so this runs a tick later than the stop above.
    const blob = await waitForTake();
    if (!blob) {
      await persistRun();
      return;
    }

    analysing = true;
    analysisError = '';
    try {
      const audio = await analyzeRecording(blob);
      deliveryRules = evaluateDelivery({ ...input, audio });
      await persistRun();
    } catch (err) {
      console.error('Speech analysis failed:', err);
      analysisError =
        captureMode === 'video'
          ? t('scripts.msg.dieTonspurDieserVideoaufnahmeKonnte')
          : t('scripts.msg.dieAufnahmeKonnteNichtAusgewertet');
    } finally {
      analysing = false;
    }
  }

  /**
   * Every finished run is recorded, whether or not its take was saved - the
   * trend is about how you spoke, not about which files you kept.
   */
  /**
   * Ein gesprochener Lauf vom ersten bis zum letzten Wort ist ein Durchgang für den
   * Zähler „x von 100". Angehalten wird auch mittendrin - dann zählt er nicht.
   */
  function countIfFullRun() {
    if (!$currentUser || !scriptId) return;
    const full = isFullSpokenRun({
      startCursor: runStartCursor,
      cursor: Math.max(confirmed.cursor, tracking.cursor),
      totalWords: expectedWords.length,
      openBranches: branchesFrom(tree, currentSection?.id).length
    });
    if (!full) return;
    void recordScriptRun({
      userId: $currentUser.id,
      scriptId,
      channel: 'spoken',
      scriptVersion: script?.current_version ?? ''
    });
  }

  /** Was der Platz `scripts.run.feedback` bekommt: der Wortvergleich des letzten Durchgangs. */
  function runFeedback(): RunFeedbackProps {
    return {
      scriptId: scriptId ?? '',
      sectionIds: walked.map((section) => section.id),
      words: wordTokens.map((token, i) => ({ word: token.text, status: confirmed.statuses[i] ?? 'pending' })),
      extra: [...confirmed.ignored],
      seconds: Math.round(runSeconds)
    };
  }

  async function persistRun() {
    if (!$currentUser || !scriptId || deliveryRules.length === 0) return;
    await saveDeliveryRun($currentUser.id, scriptId, script?.current_version ?? '', deliveryRules);
    history = await loadDeliveryRuns($currentUser.id, scriptId);
  }

  function waitForTake(): Promise<Blob | null> {
    if (captureMode === 'off') return Promise.resolve(null);
    return new Promise((resolve) => {
      let tries = 0;
      const poll = () => {
        if (capture.recordedBlob) return resolve(capture.recordedBlob);
        if (++tries > 40) return resolve(null);
        setTimeout(poll, 50);
      };
      poll();
    });
  }

  async function toggleListening() {
    if (engine.isListening) {
      await stopEngines();
      return;
    }

    // Keep the current position: starting a run after clicking into the middle
    // of the script must not jump back to the beginning.
    sectionIdAtStart = walked[wordTokens[confirmed.cursor]?.sectionIndex ?? 0]?.id ?? null;
    runStartedAt = Date.now();
    runStartCursor = confirmed.cursor;
    wordTimings = [];
    deliveryRules = [];
    analysisError = '';
    resetTracking(confirmed.cursor);
    saveError = '';
    saved = false;
    audioRecorder.reset();
    videoRecorder.reset();

    // The recorder opens its own stream. The Web Speech API never exposes one
    // and Whisper needs its own for the audio graph, so sharing is not
    // possible - the microphone is simply opened twice.
    if (captureMode !== 'off') {
      await capture.start();
      if (!capture.isRecording) return;
    }

    if (usingLocal) await whisper.start();
    else webSpeech.start();
  }

  async function changeCaptureMode(mode: CaptureMode) {
    if (mode === captureMode || engine.isListening) return;

    // Der Kurzschluss bleibt: ohne unfertige Aufnahme gibt es hier gar kein
    // `await`, und der Normalfall läuft so direkt durch wie vorher.
    if (
      hasUnsavedTake &&
      !(await confirmAction({
        title: t('scripts.p.audio.discardTitle'),
        description: t('scripts.msg.dieNochNichtGespeicherteAufnahme'),
        confirmLabel: t('scripts.p.audio.discard'),
        destructive: true
      }))
    ) {
      return;
    }

    audioRecorder.reset();
    videoRecorder.reset();
    saveError = '';
    saved = false;
    captureMode = mode;

    // Opens the camera right away so you can frame yourself before recording.
    // The click is the user gesture the browser requires for this - and it
    // survives the dialog above, because that resolves synchronously inside
    // its own click, so this line still runs as a microtask of a real gesture.
    if (mode === 'video') await videoRecorder.initialize();
  }

  async function saveCapture() {
    const blob = capture.recordedBlob;
    const section = (sectionIdAtStart ? tree.byId.get(sectionIdAtStart) : null) ?? sections[0];
    if (!blob || !$currentUser || !section || !scriptId || captureMode === 'off') return;

    saving = true;
    saveError = '';
    try {
      const result = await persistRecording({
        kind: captureMode,
        blob,
        durationMs: capture.durationMs,
        userId: $currentUser.id,
        scriptId,
        sectionId: section.id
      });

      if (!result.ok) {
        saveError = result.error ? t(result.error) : t('scripts.msg.dieAufnahmeKonnteNichtGespeichert');
        return;
      }

      saved = true;
      capture.reset();
    } catch (err) {
      console.error('Error saving recording:', err);
      saveError = t('scripts.msg.einUnerwarteterFehlerIstAufgetreten');
    } finally {
      saving = false;
    }
  }

  async function switchEngine(choice: EngineChoice) {
    if (choice === engineChoice) return;
    await stopEngines();
    engineChoice = choice;
    resetPath();
  }

  const STATUS_CLASS: Record<string, string> = {
    correct: 'text-success-subtle-foreground',
    approximate: 'text-success-subtle-foreground/60 underline decoration-dotted',
    skipped: 'text-destructive line-through decoration-2',
    pending: 'text-muted-foreground'
  };
</script>

<svelte:head>
  <title>{t('scripts.p.audio.pageTitle', { title: script?.title || t('scripts.ui.skript'), brand: BRAND.name })}</title>
</svelte:head>

{#if loading}
  <div class="flex items-center justify-center min-h-screen">
    <div class="animate-spin rounded-full h-12 w-12 border-b-2 border-primary"></div>
  </div>
{:else if !script || sections.length === 0}
  <div>
    <Card>
      <CardContent class="pt-6 text-center">
        <p class="text-muted-foreground mb-4">{t('scripts.ui.skriptOderAbschnitteNichtGefunden')}</p>
        <Button onclick={() => goto('/scripts')}>
          <ArrowLeft size={16} class="mr-2" />
          {t('scripts.ui.zurueckZuDenSkripten')}
        </Button>
      </CardContent>
    </Card>
  </div>
{:else}
  <div class="space-y-4">
    <div class="grid gap-6 pb-28 lg:grid-cols-[minmax(0,1fr)_20rem] lg:items-start lg:pb-0">
      <!-- Text first in the markup, so narrow screens stack it above the
           controls without any reordering. -->
      <div class="space-y-4">
      <Card>
        <CardContent class="pt-6">
          <div class="space-y-4 text-xl leading-relaxed">
            {#each paragraphs as paragraph, sectionIndex (sectionIndex)}
              {#if walked[sectionIndex]?.title?.trim()}
                <p class="text-xs font-medium uppercase tracking-wide text-muted-foreground">
                  {walked[sectionIndex].title}
                </p>
              {/if}
              <p>
                {#each paragraph as { index, token } (index)}{#if token.kind === 'note'}<span
                    class="mx-0.5 inline-block rounded bg-muted px-1.5 py-0.5 align-middle text-sm text-muted-foreground"
                    title={t('scripts.ui.regieanweisungWirdNichtMitgesprochen')}
                    >{token.text}</span
                  >{' '}{:else if token.kind === 'slot'}<span
                    class="mx-0.5 rounded bg-primary/10 px-1 text-primary decoration-dotted underline-offset-4 underline"
                    title={t('scripts.ui.platzhalterFreiEinsetzenWirdNicht')}
                    >{token.text}</span
                  >{' '}{:else}<button
                    type="button"
                    id={`word-${token.wordIndex}`}
                    disabled={engine.isListening}
                    title={engine.isListening ? '' : t('scripts.ui.hierBeginnen')}
                    class="rounded px-0.5 transition-colors enabled:hover:bg-primary/10 {token.wordIndex === tracking.cursor ? 'bg-primary/20 text-foreground ring-2 ring-primary/40' : STATUS_CLASS[tracking.statuses[token.wordIndex] ?? 'pending']}"
                    onclick={() => startAt(token.wordIndex)}
                    >{shownWord(token, tracking.statuses[token.wordIndex])}</button
                  >{#if !token.joinNext}{' '}{/if}{/if}{/each}
              </p>
            {/each}
          </div>
        </CardContent>
      </Card>

      {#if handoverScriptId}
        <div class="space-y-3 rounded-lg border border-primary/40 bg-primary/5 p-4">
          <div class="flex items-center gap-2 text-sm font-medium">
            <ArrowRightLeft class="h-4 w-4 text-primary" />
            {t('scripts.p.audio.handover', { title: handoverTitle })}
          </div>
          <p class="text-sm text-muted-foreground">
            {t('scripts.ui.hierEndetDiesesSkriptDie')}
          </p>
          <Button size="sm" onclick={() => goto(`/scripts/${handoverScriptId}/audio-practice`)}>
            {t('scripts.p.audio.continueWith', { title: handoverTitle })}
          </Button>
        </div>
      {/if}

      {#if openBranches.length > 1}
        <!--
          The decision point. The listed answers continue the conversation;
          the free-text field is for what real calls actually produce - an
          objection nobody scripted. It is noted and the run carries on with
          one of the existing branches, so nothing ever dead-ends here.
        -->
        <div class="space-y-3 rounded-lg border border-primary/40 bg-primary/5 p-4">
          <p class="text-sm font-medium">{t('scripts.ui.wasHatDeinGegenueberGeantwortet')}</p>

          <div class="flex flex-wrap gap-2">
            {#each openBranches as branch (branch.id)}
              <Button size="sm" onclick={() => chooseBranch(branch)}>{branch.label}</Button>
            {/each}
          </div>

          {#if showOtherAnswer}
            <div class="space-y-2">
              <label for="other-answer" class="text-xs font-medium text-muted-foreground">
                {t('scripts.ui.etwasAnderesImWortlautNotieren')}
              </label>
              <textarea
                id="other-answer"
                bind:value={otherAnswer}
                rows="2"
                placeholder={t('scripts.ui.zBNeinWirHaben')}
                class="w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
              ></textarea>
            </div>
          {:else}
            <button
              type="button"
              class="text-xs text-muted-foreground underline"
              onclick={() => (showOtherAnswer = true)}
            >
              {t('scripts.ui.etwasAnderesGeantwortet')}
            </button>
          {/if}
        </div>
      {/if}
      </div>

      <!--
        One box, sections separated by rules instead of five stacked cards.
        The controls ride along in the sticky column on wide screens; on narrow
        ones the column sits below a script that can run to fourteen sections,
        so there they are pinned to the bottom of the viewport instead.
      -->
      <aside class="lg:sticky lg:top-20 lg:divide-y lg:rounded-lg lg:border lg:border-muted lg:bg-muted/30">
        <div
          class="fixed inset-x-0 bottom-0 z-20 space-y-2.5 border-t bg-background/95 p-3 pb-[max(0.75rem,env(safe-area-inset-bottom))] backdrop-blur
            lg:static lg:border-0 lg:bg-transparent lg:backdrop-blur-none"
        >
          <div class="flex flex-wrap items-center gap-2">
            <!--
              Der eine Knopf, der den Lauf startet und stoppt, und deshalb der
              einzige in voller Breite: in der Seitenleiste stehen vier
              Knopfreihen, und ohne diesen Unterschied sieht die wichtigste
              Aktion aus wie eine Einstellung daneben.
            -->
            <Button
              size="lg"
              class="w-full {engine.isListening
                ? 'bg-destructive text-destructive-foreground hover:bg-destructive/90'
                : ''}"
              onclick={toggleListening}
              disabled={busy}
            >
              {#if engine.isListening}
                <Square size={16} class="mr-2" />{t('scripts.p.audio.stop')}
              {:else}
                <Mic size={16} class="mr-2" />{progress.spoken > 0 ? t('scripts.ui.neuStarten') : t('scripts.ui.ueben')}
              {/if}
            </Button>

            {#if progress.spoken > 0 && !engine.isListening}
              <Button variant="outline" size="sm" onclick={resetPath}>
                <RotateCcw size={16} class="mr-2" />{t('scripts.p.audio.reset')}
              </Button>
            {/if}

            {#if engine.isListening}
              <span class="ml-auto flex items-center gap-2 text-sm text-success-subtle-foreground">
                <span class="h-2 w-2 rounded-full bg-success animate-pulse"></span>
                {t('scripts.ui.hoertZu')}
              </span>
            {:else if busy}
              <span class="ml-auto text-xs text-muted-foreground">{t('scripts.p.audio.modelLoading', { percent: whisper.loadProgress })}</span>
            {/if}
          </div>

          <div class="space-y-1.5">
            <div class="flex items-baseline justify-between gap-2 text-xs">
              <span class="text-muted-foreground">
                {#if currentSection?.title?.trim()}
                  <span class="font-medium text-foreground">{currentSection.title}</span> ·
                {/if}
                {#if tree.isBranching}
                  <span class="tabular-nums">{t('scripts.p.audio.step', { n: currentSectionIndex + 1 })}</span>
                {:else}
                  <span class="tabular-nums">{t('scripts.p.audio.section', { n: currentSectionIndex + 1, total: walked.length })}</span>
                {/if}
                {#if progress.skipped > 0}
                  · <span class="tabular-nums">{t('scripts.p.audio.skipped', { count: progress.skipped })}</span>
                {/if}
              </span>
              <span class="text-sm font-semibold tabular-nums">{percent}%</span>
            </div>
            <div class="h-2 w-full overflow-hidden rounded-full bg-secondary">
              <div
                class="h-full rounded-full bg-primary transition-[width] duration-300"
                style={`width:${percent}%`}
              ></div>
            </div>
          </div>
        </div>

        {#if engine.error || (captureMode !== 'off' && capture.error && capture.status === 'error')}
          <div class="p-3 text-xs text-destructive-subtle-foreground">
            <p class="flex items-start gap-2">
              <CircleAlert class="mt-0.5 h-3.5 w-3.5 shrink-0" />
              <span>{engine.error || capture.error}</span>
            </p>
            {#if capture.error && capture.status === 'error'}
              <Button size="sm" variant="outline" class="mt-2" onclick={() => capture.initialize()}>
                {t('scripts.ui.erneutVersuchen')}
              </Button>
            {/if}
          </div>
        {/if}

        {#if finished || deliveryRules.length > 0}
          <div class="space-y-3 p-3">
            {#if finished}
              <p class="flex items-start gap-2 text-sm text-success-subtle-foreground">
                <CircleCheck class="mt-0.5 h-4 w-4 shrink-0" />
                <span>
                  {t('scripts.ui.durchgesprochen')}
                  <span class="tabular-nums">{progress.correct + progress.approximate}</span>/<span
                    class="tabular-nums">{progress.total}</span
                  > {t('scripts.ui.woerternErkannt')}
                </span>
              </p>
            {/if}
            {#if deliveryRules.length > 0}
              <DeliveryReport
                rules={deliveryRules}
                {analysing}
                error={analysisError}
                onEnableCapture={() => changeCaptureMode('audio')}
                {history}
              />
              <!-- Platz für eine Rückmeldung nach dem Durchgang (1.0, `scripts.coach`) - nur der Wortvergleich, kein Ton. -->
              {#if !engine.isListening && !analysing}
                <Contributions name="scripts.run.feedback" props={runFeedback()} />
              {/if}
            {/if}
          </div>
        {/if}

        <div class="flex flex-wrap items-center gap-2 border-b p-3">
          <span class="text-xs font-medium text-muted-foreground">{t('scripts.ui.modus')}</span>
          <!-- Die Erklärung stand früher als Absatz darunter und war damit
               immer sichtbar, obwohl sie nur beim Wählen zählt. Jetzt steckt
               sie im Hinweis der jeweiligen Möglichkeit. -->
          <ToggleGroup
            label={t('scripts.ui.modus')}
            options={MODE_OPTIONS}
            value={examMode ? 'exam' : 'follow'}
            disabled={engine.isListening}
            onchange={(mode) => (examMode = mode === 'exam')}
          />
        </div>

        {#if showConditions}
          <div class="space-y-2 border-b border-primary/30 bg-primary/5 p-3">
            <p class="text-xs font-medium">{t('scripts.ui.wieImErnstfall')}</p>
            <ul class="space-y-1 text-xs text-muted-foreground">
              <li>{t('scripts.ui.headsetAufSoWieBeim')}</li>
              <li>{t('scripts.ui.stehenStattSitzenDieStimme')}</li>
              <li>{t('scripts.ui.crmOderNotizenOffenWie')}</li>
              <li>{t('scripts.ui.normalesGespraechstempoNichtVorlesetempo')}</li>
            </ul>
            <div class="flex flex-wrap gap-2">
              {#if captureMode !== 'video'}
                <Button size="sm" variant="outline" onclick={() => changeCaptureMode('video')}>
                  <Video size={14} class="mr-1.5" />{t('scripts.ui.kameraDazu')}
                </Button>
              {/if}
              <Button size="sm" variant="ghost" onclick={() => (conditionsDismissed = true)}>
                {t('scripts.p.audio.okay')}
              </Button>
            </div>
          </div>
        {/if}

        <div class="space-y-2 p-3">
          <div class="flex flex-wrap items-center gap-2">
            <span class="text-xs font-medium text-muted-foreground">{t('scripts.ui.mitschnitt')}</span>
            <ToggleGroup
              label={t('scripts.ui.mitschnitt')}
              options={CAPTURE_OPTIONS}
              value={captureMode}
              disabled={engine.isListening || saving}
              onchange={(mode) => changeCaptureMode(mode)}
            />
            {#if captureMode !== 'off' && capture.isRecording}
              <span class="ml-auto flex items-center gap-1.5 text-xs text-destructive">
                <span class="h-2 w-2 rounded-full bg-destructive animate-pulse"></span>
                <span class="tabular-nums">{capture.formattedDuration}</span>
              </span>
            {/if}
          </div>

          {#if captureMode === 'video' && videoRecorder.stream}
            <!-- svelte-ignore a11y_media_has_caption -->
            <video bind:this={previewEl} autoplay muted playsinline
              class="aspect-video w-full rounded bg-muted scale-x-[-1]"></video>
          {/if}

          {#if captureMode !== 'off' && capture.recordedBlob && !capture.isRecording}
            {#if captureMode === 'audio'}
              <audio controls src={capture.recordedUrl} class="w-full"></audio>
            {:else}
              <!-- svelte-ignore a11y_media_has_caption -->
              <video controls src={capture.recordedUrl} class="w-full rounded"></video>
            {/if}
            <div class="flex flex-wrap items-center gap-2">
              <Button size="sm" onclick={saveCapture} disabled={saving}>
                {saving ? t('scripts.ui.speichert') : t('scripts.ui.aufnahmeSpeichern')}
              </Button>
              <Button size="sm" variant="outline" onclick={() => capture.reset()} disabled={saving}>
                <Trash2 size={14} class="mr-1.5" />{t('scripts.p.audio.discard')}
              </Button>
            </div>
            {#if saveError}
              <p class="text-xs text-destructive-subtle-foreground">{saveError}</p>
            {/if}
          {/if}

          {#if saved}
            <p class="text-xs text-success-subtle-foreground">
              {t('scripts.ui.gespeichert')} <a class="underline" href={`/scripts/${scriptId}`}>{t('scripts.ui.beimSkript')}</a>.
            </p>
          {/if}
        </div>

        <div class="space-y-2 p-3">
          <DeviceSelect kind="audioinput" label={t('scripts.ui.mikrofon')} fallbackName={t('scripts.ui.mikrofon')}
            disabled={engine.isListening} />
          {#if captureMode === 'video'}
            <DeviceSelect kind="videoinput" label={t('scripts.ui.kamera')} fallbackName={t('scripts.ui.kamera')}
              disabled={engine.isListening} />
          {/if}
          {#if !usingLocal}
            <!-- The Web Speech API offers no device choice; only the local
                 engine opens the microphone itself. -->
            <p class="text-xs text-muted-foreground">
              {t('scripts.ui.giltFuerDenMitschnitt')}
              <button type="button" class="underline disabled:no-underline disabled:opacity-50"
                onclick={() => switchEngine('local')} disabled={engine.isListening}
              >{t('scripts.ui.lokaleErkennung')}</button> {t('scripts.ui.nutztEsAuchZumErkennen')}
            </p>
          {/if}
        </div>

        <div class="space-y-2 p-3">
          <div class="flex flex-wrap items-center gap-2">
            <span class="text-xs font-medium text-muted-foreground">{t('scripts.ui.erkennung')}</span>
            <ToggleGroup
              label={t('scripts.ui.erkennung')}
              options={engineOptions}
              value={engineChoice}
              disabled={engine.isListening}
              onchange={(choice) => switchEngine(choice)}
            />
          </div>

          {#if usingLocal}
            <!-- Das Modell wählt man in den Einstellungen, nicht hier: es ist bis
                 zu 250 MB Download und gilt für jedes Gerät. Mitten in einer
                 Übung ist das keine Entscheidung, die man trifft - hier steht
                 nur, welches gerade läuft. -->
            <p class="text-xs text-muted-foreground">
              {whisperLabel} · {t('scripts.msg.lokal')}{whisper.backend
                ? ` · ${whisper.backend.toUpperCase()}`
                : ''} · {t('scripts.p.audio.delay')} ·
              <a href="/scripts/einstellungen" class="underline">{t('scripts.p.audio.change')}</a>
            </p>
          {/if}
        </div>

        {#if skippedWords.length > 0 || unmatched.length > 0}
          <div class="space-y-1 p-3 text-xs">
            {#if skippedWords.length > 0}
              <p class="text-destructive-subtle-foreground">
                <span class="font-medium">{t('scripts.p.audio.omitted', { count: skippedWords.length })}</span>
                {skippedWords.slice(-12).join(' · ')}
              </p>
            {/if}
            {#if unmatched.length > 0}
              <p class="text-muted-foreground">
                <span class="font-medium">{t('scripts.ui.nichtImSkript')}</span> {unmatched.join(' · ')}
              </p>
            {/if}
          </div>
        {/if}

        {#if !capabilities.hasGetUserMedia || !capabilities.hasMediaRecorder || !capabilities.isSecureContext}
          <div class="p-3 text-xs text-warning-subtle-foreground">
            {t('scripts.ui.aufnahmeHierNichtMoeglichNur')} <code>localhost</code>{t('scripts.ui.ueberEineLanIpSperrt')}
            <span class="block font-mono">{t('scripts.p.audio.protocol', { protocol: capabilities.protocol })}</span>
          </div>
        {/if}
      </aside>
    </div>
  </div>
{/if}
