<script lang="ts">
  import { loadLearning, saveLearning } from '#modules/scripts/frontend/lib/scriptLearning.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { onMount, onDestroy } from 'svelte';
  import { page } from '$app/state';
  import { db } from '#core/api/db.ts';
  import { currentUser, requireUser } from '#core/auth/auth.ts';
  import { goto } from '$app/navigation';
  import { detectWordErrors, diffWords } from '#modules/scripts/frontend/lib/errorDetection.ts';
  import type { Script, ScriptSection, LearningProgress } from '#modules/scripts/frontend/types.ts';
  import { buildTree, loadBranches } from '#modules/scripts/frontend/lib/scriptTree.ts';
  import { chainState, chainText, SECURE_SCORE, type ChainState } from '#modules/scripts/frontend/lib/chain.ts';
  import { loadProgressMap } from '#modules/scripts/frontend/lib/progressStore.ts';
  import type { ScriptBranch } from '#modules/scripts/frontend/types.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Card, CardContent, CardHeader, CardTitle } from '#core/design/ui/card/index.ts';
  import { Textarea } from '#core/design/ui/textarea/index.ts';
  import { Trophy, Pencil, FileCheck, CheckCircle, XCircle, Award, Sparkles } from '@lucide/svelte';
  import { useSpeechRecognition } from '#modules/scripts/frontend/lib/speechRecognition.svelte.ts';
  import { useLocalRecognition, hasLocalRecognition } from '#modules/scripts/frontend/lib/localRecognition.svelte.ts';
  import { usesLocalRecognition } from '#modules/scripts/frontend/lib/recognitionChoice.ts';
  import { loadPracticeSettings } from '#modules/scripts/frontend/lib/practiceSettings.ts';
  import { recordScriptRun } from '#modules/scripts/frontend/lib/scriptRunCount.ts';
  import DictationButton from '#modules/scripts/frontend/components/DictationButton.svelte';
  import DictationUnavailableNote from '#modules/scripts/frontend/components/DictationUnavailableNote.svelte';
  import WordDiff from '#modules/scripts/frontend/components/WordDiff.svelte';

  let script: Script | null = null;
  let sections: ScriptSection[] = [];
  let branches: ScriptBranch[] = [];
  let progressMap = new Map<string, LearningProgress>();
  /**
   * The chain grows a passage at a time rather than jumping from single
   * passages to the whole script - the joins are what needs practising, and
   * they were never asked for before.
   */
  let chain: ChainState = { path: [], done: 0, reach: 0, locked: true, complete: false };
  let fullText = '';
  let userInput = '';
  let loading = true;
  let saving = false;
  let checked = false;
  let showSuccess = false;

  const webSpeech = useSpeechRecognition();
  const whisper = useLocalRecognition();
  // Bis die Einstellungen da sind, gilt der Browser; danach die Wahl vom Konto.
  // Vorher kannte diese Seite nur den Browser - „Lokal" galt hier nicht.
  let speechRecognition = webSpeech.isSupported ? webSpeech : whisper;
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
  $: wordErrors = checked ? detectWordErrors(fullText, userInput) : [];
  $: hasErrors = wordErrors.length > 0;
  $: comparison = checked ? diffWords(fullText, userInput) : [];

  function handleCheck() {
    if (!userInput.trim()) return;
    checked = true;
  }

  onMount(async () => {
    if (!(await requireUser())) return;

    const [settings] = await Promise.all([loadPracticeSettings(), loadScript()]);
    const local = usesLocalRecognition(settings.speech_engine, webSpeech.isSupported, hasLocalRecognition());
    speechRecognition = local ? whisper : webSpeech;
    loading = false;

    const onTranscript = (transcript: string) => {
      userInput = userInput ? userInput + ' ' + transcript : transcript;
    };
    if (local) whisper.initialize(onTranscript, { model: settings.whisper_model, language: 'de' });
    else webSpeech.initialize(onTranscript);
  });

  // Without this the recogniser keeps auto-restarting after navigation and the
  // browser's microphone indicator stays lit.
  onDestroy(() => {
    webSpeech.destroy();
    whisper.destroy();
    if (dictationNoticeTimer) clearTimeout(dictationNoticeTimer);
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

    if (!sectionsData || sectionsData.length === 0) {
      goto(`/scripts/${scriptId}`);
      return;
    }

    sections = sectionsData;
    branches = scriptId ? await loadBranches(scriptId) : [];
    progressMap = await loadProgressMap($currentUser!.id, sections.map((s) => s.id));

    // A branching script has a chain too - the path through the tree. That is
    // why this exercise is no longer locked for one.
    const tree = buildTree(scriptData, sections, branches);
    chain = chainState(tree, progressMap, (await loadLearning(scriptId!)).chain_progress, sections.length);

    if (chain.locked) {
      goto(`/scripts/${scriptId}`);
      return;
    }

    fullText = chainText(chain.path);
  }

  async function handleSubmit() {
    if (!script || hasErrors || saving || !checked) return;

    saving = true;
    showSuccess = true;

    // The chain has reached this length; next time it is one passage longer.
    // Je Konto (`script_learning`) - ein geteiltes Skript lernt jeder selbst.
    await saveLearning(scriptId!, {
      chain_progress: chain.path.length,
      ...(chain.complete ? { master_practice_completed: true } : {})
    });

    // Erst die vollständige Kette ist das ganze Skript - eine kürzere ist ein
    // Schritt dorthin, kein Durchgang.
    if (chain.complete && $currentUser && scriptId) {
      await recordScriptRun({
        userId: $currentUser.id,
        scriptId,
        channel: 'chain',
        scriptVersion: script?.current_version ?? ''
      });
    }

    setTimeout(() => {
      saving = false;
      goto(`/scripts/${scriptId}`);
    }, 1500);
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
  <title>{t('scripts.e.chain.pageTitle', { title: script?.title || t('scripts.ui.skript') })}</title>
</svelte:head>

<svelte:window on:keydown={handleKeyDown} />

<div>
  {#if loading}
    <div class="flex justify-center items-center py-20">
      <div class="w-16 h-16 border-4 border-muted border-t-primary rounded-full animate-spin"></div>
    </div>
  {:else if script}
    <div class="mb-6 flex items-center gap-2">
      <Trophy class="h-6 w-6 text-award" />
      <p class="text-muted-foreground">
        {#if chain.complete}
          {t('scripts.e.chain.wholeFromMemory')}
        {:else}
          {t('scripts.e.chain.partFromMemory', { count: chain.path.length })}
        {/if}
      </p>
    </div>

    {#if showSuccess}
      <div class="mb-4 flex items-center gap-3 rounded-lg border-2 border-award-border bg-award-subtle px-6 py-4 text-award-subtle-foreground shadow-lg">
        <Sparkles class="w-8 h-8" />
        <div>
          <h3 class="text-lg font-bold">{t('scripts.ui.herzlichenGlueckwunsch')}</h3>
          <p class="text-sm">{t('scripts.ui.sieSindJetztEinMeister')}</p>
        </div>
      </div>
    {/if}

    <Card class="mb-4 border-2 border-award-border bg-award-subtle shadow-lg">
      <CardContent class="p-4">
        <div class="flex items-center gap-3">
          <Award class="w-10 h-10 text-award-subtle-foreground" />
          <div>
            <h3 class="font-bold text-award-subtle-foreground mb-1">
              {chain.complete ? t('scripts.e.chain.finalChallenge') : t('scripts.e.chain.progress', { done: chain.path.length, reach: chain.reach })}
            </h3>
            <p class="text-award-subtle-foreground/80 text-sm">
              {#if chain.complete}
                {t('scripts.e.chain.allMastered')}
              {:else}
                {t('scripts.e.chain.joinsMatter')}
              {/if}
            </p>
            {#if !chain.complete && chain.reach < sections.length}
              <p class="mt-1 text-xs text-award-subtle-foreground/70">
                {t('scripts.e.chain.growsWhen', { score: SECURE_SCORE })}
              </p>
            {/if}
          </div>
        </div>
      </CardContent>
    </Card>

    <Card class="border-l-4 border-l-purple-500 shadow-lg">
      <CardContent class="p-6 space-y-4">
        <div class="space-y-3">
          <div class="flex items-center gap-2 font-medium">
            <Pencil class="w-5 h-5" />
            <span>{t('scripts.ui.ihreEingabe')}</span>
          </div>
          <Textarea
            class="min-h-[350px] text-base font-mono leading-relaxed resize-none focus:ring-2 focus:ring-ring ml-7"
            bind:value={userInput}
            placeholder={t('scripts.ui.beginnenSieHierDasGesamte')}
            spellcheck="true"
          />

          <div class="ml-7 space-y-3">
            {#if dictationNotice}
              <DictationUnavailableNote {scriptId} />
            {:else if speechRecognition.error}
              <div class="flex items-center gap-2 text-destructive-subtle-foreground text-sm">
                <XCircle class="w-4 h-4" />
                <span class="font-medium">{speechRecognition.error}</span>
              </div>
            {:else if speechRecognition.isListening}
              <div class="flex items-center gap-2 text-success-subtle-foreground text-sm">
                <div class="w-2.5 h-2.5 bg-success rounded-full animate-pulse"></div>
                <span class="font-medium">
                  {#if speechRecognition.currentTranscript}
                    "{speechRecognition.currentTranscript}"
                  {:else}
                    {t('scripts.e.common.listening')}
                  {/if}
                </span>
              </div>
            {/if}

            <DictationButton
              recognition={speechRecognition}
              size="lg"
              showLabel
              class="w-full"
              onunavailable={showDictationNotice}
            />
            {#if !checked}
              <Button
                size="lg"
                class="w-full"
                onclick={handleCheck}
                disabled={!userInput.trim()}
              >
                {t('scripts.e.common.check')}
              </Button>
            {:else if hasErrors}
              <div class="mb-2 flex items-center gap-2 rounded-lg border border-destructive-border bg-destructive-subtle px-3 py-2 text-destructive-subtle-foreground">
                <XCircle class="w-4 h-4" />
                <span class="text-sm font-medium">{t('scripts.ui.korrigierenSieDieFehlerUnd')}</span>
              </div>
              <Button
                size="lg"
                variant="outline"
                class="w-full"
                onclick={handleCheck}
                disabled={!userInput.trim()}
              >
                {t('scripts.ui.erneutPruefen')}
              </Button>
            {:else}
              <div class="flex items-center gap-2 rounded-lg border-2 border-success-border bg-success-subtle px-4 py-3 text-success-subtle-foreground shadow-md">
                <CheckCircle class="w-5 h-5" />
                <span class="font-bold text-sm">{t('scripts.ui.perfektSieHabenDasGesamte')}</span>
              </div>
            {/if}
          </div>
        </div>

        {#if checked}
          <div class="border-t pt-4">
            <div class="space-y-2">
              <div class="flex items-center gap-2 font-medium">
                <FileCheck class="w-5 h-5" />
                <span>{t('scripts.ui.originalZumVergleich')}</span>
              </div>
              <WordDiff
                entries={comparison}
                class="ml-7 max-h-[400px] overflow-y-auto rounded-lg bg-muted p-3 text-base"
              />
            </div>
          </div>
        {/if}
      </CardContent>
    </Card>

    <div class="flex gap-4 mt-6 flex-col sm:flex-row">
      <Button
        variant="outline"
        size="lg"
        class="flex-1"
        onclick={() => goto(`/scripts/${scriptId}`)}
      >
        {t('scripts.e.common.cancel')}
      </Button>
      <Button
        size="lg"
        class="flex-1 bg-award text-award-foreground hover:bg-award/90"
        onclick={handleSubmit}
        disabled={!checked || hasErrors || !userInput.trim() || saving}
      >
        {#if saving}
          <span class="flex items-center gap-2">
            <span class="w-5 h-5 border-2 border-white border-t-transparent rounded-full animate-spin"></span>
            {t('scripts.e.common.saving')}
          </span>
        {:else}
          <span class="flex items-center gap-2">
            <Trophy class="w-5 h-5" />
            {t('scripts.ui.meisterWerden')}
          </span>
        {/if}
      </Button>
    </div>
  {/if}
</div>
