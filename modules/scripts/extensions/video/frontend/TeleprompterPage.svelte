<script lang="ts">
  import { onDestroy, onMount } from 'svelte';
  import { page } from '$app/state';
  import { toast } from 'svelte-sonner';
  import { Circle, FlipHorizontal2, Pause, Play, RotateCcw, Square, Video, VideoOff } from '@lucide/svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { currentUser } from '#core/auth/auth.ts';
  import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Slider } from '#core/design/ui/slider/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import InfoHint from '#core/design/InfoHint.svelte';
  import {
    continuationsFrom,
    initialPath,
    loadScriptTree,
    parseMarkup,
    saveRecording,
    useVideoRecorder,
    type Continuation,
    type ScriptSection,
    type ScriptTree
  } from '#modules/scripts/public/index.ts';
  import { RecordingsList } from '#modules/scripts/public/components.ts';
  import {
    actionForKey,
    clampFont,
    clampWpm,
    FONT_STEP,
    formatSeconds,
    MAX_FONT,
    MAX_WPM,
    MIN_FONT,
    MIN_WPM,
    NARROW_FONT,
    pageTakesKey,
    pixelsPerSecond,
    readSettings,
    readingSeconds,
    WPM_STEP,
    type PrompterAction,
    type PrompterSettings
  } from './teleprompter';

  /**
   * Teleprompter und Aufnahme (`scripts.video`, Skript 1.0): der Text läuft im eingestellten Tempo nach
   * oben, die Lesezeile steht im oberen Drittel. Die Kamera geht erst nach Zustimmung an; die Aufnahme
   * bleibt im Browser, bis man sie hochlädt - dann in die eigenen Aufnahmen, mit den Grenzen des Moduls.
   */
  const STORAGE_KEY = 'scripts.video.settings';

  let scriptId = $derived(page.params.id ?? '');
  let tree = $state<ScriptTree | null>(null);
  let path = $state<ScriptSection[]>([]);
  let loading = $state(true);
  let loadFailed = $state(false);

  let settings = $state<PrompterSettings>(readSettings(null));
  let playing = $state(false);
  let box = $state<HTMLDivElement | null>(null);
  let previewEl = $state<HTMLVideoElement | null>(null);

  const recorder = useVideoRecorder();
  let cameraOn = $state(false);
  let uploading = $state(false);
  /** Nach dem Hochladen neu laden - die Liste lädt nur beim Einhängen. */
  let listKey = $state(0);

  /** Die Abschnitte als Absätze aus Teilen: gesprochen, Regieanweisung, Lücke. */
  let paragraphs = $derived(
    path.map((section) => ({ id: section.id, title: section.title, segments: parseMarkup(section.section_text ?? '') }))
  );
  let words = $derived(
    paragraphs.reduce(
      (sum, p) => sum + p.segments.filter((s) => s.kind === 'speech').reduce((n, s) => n + (s.text.match(/\S+/g)?.length ?? 0), 0),
      0
    )
  );
  let continuations = $derived<Continuation[]>(tree && path.length ? continuationsFrom(tree, path[path.length - 1].id) : []);
  let duration = $derived(formatSeconds(readingSeconds(words, settings.wpm)));
  let allSections = $derived((tree?.sections ?? []).map((s) => ({ id: s.id, section_order: s.section_order })));
  let hasTake = $derived(Boolean(recorder.recordedUrl) && !recorder.isRecording);

  onMount(() => {
    let stored: string | null = null;
    try {
      stored = localStorage.getItem(STORAGE_KEY);
    } catch {
      /* ohne Speicher die Vorgabe */
    }
    // Am Handy ohne eigene Wahl kleiner - sonst stehen zwei Wörter in der Zeile.
    settings = readSettings(stored ?? (window.innerWidth < 640 ? JSON.stringify({ fontSize: NARROW_FONT }) : null));
  });

  $effect(() => {
    const id = scriptId;
    if (!id) return;
    loading = true;
    loadFailed = false;
    loadScriptTree(id)
      .then((result) => {
        if (id !== scriptId) return;
        tree = result?.tree ?? null;
        path = result ? initialPath(result.tree) : [];
        loadFailed = !result;
      })
      .catch(() => (loadFailed = true))
      .finally(() => (loading = false));
  });

  function remember() {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(settings));
    } catch {
      /* nur eine Bequemlichkeit */
    }
  }

  function setWpm(value: number) {
    settings = { ...settings, wpm: clampWpm(value) };
    remember();
  }

  function setFont(value: number) {
    settings = { ...settings, fontSize: clampFont(value) };
    remember();
  }

  function toggleMirror() {
    settings = { ...settings, mirror: !settings.mirror };
    remember();
  }

  // --- Rollen -----------------------------------------------------------------------------------

  /** Die Stelle als Kommazahl - `scrollTop` rundet, und bei langsamem Tempo bliebe der Text stehen. */
  let position = 0;
  let frame = 0;
  let lastTick = 0;
  let wakeLock: { release: () => Promise<void> } | null = null;

  function scrollable(): number {
    return box ? Math.max(0, box.scrollHeight - box.clientHeight) : 0;
  }

  function tick(now: number) {
    if (!playing || !box) return;
    const seconds = lastTick ? Math.min(0.25, (now - lastTick) / 1000) : 0;
    lastTick = now;
    // Hat jemand von Hand gerollt, geht es von dort weiter.
    if (Math.abs(box.scrollTop - position) > 2) position = box.scrollTop;
    const max = scrollable();
    position = Math.min(max, position + pixelsPerSecond(max, words, settings.wpm) * seconds);
    box.scrollTop = position;
    if (position >= max) {
      pause();
      return;
    }
    frame = requestAnimationFrame(tick);
  }

  async function play() {
    if (!box || words === 0) return;
    position = box.scrollTop;
    if (position >= scrollable() - 1) position = box.scrollTop = 0;
    playing = true;
    lastTick = 0;
    frame = requestAnimationFrame(tick);
    try {
      const lock = (navigator as Navigator & { wakeLock?: { request: (type: 'screen') => Promise<{ release: () => Promise<void> }> } }).wakeLock;
      wakeLock = lock ? await lock.request('screen') : null;
    } catch {
      wakeLock = null;
    }
  }

  function pause() {
    playing = false;
    cancelAnimationFrame(frame);
    void wakeLock?.release().catch(() => undefined);
    wakeLock = null;
  }

  function togglePlay() {
    if (playing) pause();
    else void play();
  }

  function jump(by: number) {
    if (!box) return;
    position = Math.max(0, Math.min(scrollable(), box.scrollTop + by));
    box.scrollTop = position;
  }

  function restart() {
    pause();
    jump(-Infinity);
  }

  function run(action: PrompterAction) {
    const line = settings.fontSize * 1.5;
    switch (action) {
      case 'toggle': return togglePlay();
      case 'faster': return setWpm(settings.wpm + WPM_STEP);
      case 'slower': return setWpm(settings.wpm - WPM_STEP);
      case 'back': return jump(-3 * line);
      case 'forward': return jump(3 * line);
      case 'start': return restart();
      case 'bigger': return setFont(settings.fontSize + FONT_STEP);
      case 'smaller': return setFont(settings.fontSize - FONT_STEP);
      case 'mirror': return toggleMirror();
    }
  }

  function onKey(event: KeyboardEvent) {
    if (event.metaKey || event.ctrlKey || event.altKey || event.defaultPrevented) return;
    if (!pageTakesKey(event.target as HTMLElement | null)) return;
    // Nur, solange kein Dialog offen ist - dort gehören die Tasten dem Dialog.
    if (document.querySelector('dialog[open], [role="dialog"], [role="alertdialog"]')) return;
    const action = actionForKey(event.key);
    if (!action) return;
    event.preventDefault();
    run(action);
  }

  function extend(next: Continuation) {
    if (!tree) return;
    path = [...path, next.to];
  }

  // --- Kamera und Aufnahme ----------------------------------------------------------------------

  $effect(() => {
    const live = recorder.stream;
    if (previewEl) previewEl.srcObject = live;
  });

  async function discardTake(): Promise<boolean> {
    if (!hasTake) return true;
    const ok = await confirmAction({
      title: t('scripts.video.discardTitle'),
      description: t('scripts.video.discardText'),
      confirmLabel: t('scripts.video.discard'),
      destructive: true
    });
    if (ok) recorder.reset();
    return ok;
  }

  async function toggleCamera() {
    if (cameraOn) {
      if (recorder.isRecording) stopRecording();
      if (!(await discardTake())) return;
      recorder.reset();
      cameraOn = false;
      return;
    }
    // Erst fragen, dann die Kamera - der Klick auf „Einschalten“ ist die Geste, die der Browser braucht.
    const agreed = await confirmAction({
      title: t('scripts.video.consentTitle'),
      description: t('scripts.video.consentText'),
      confirmLabel: t('scripts.video.consentConfirm')
    });
    if (!agreed) return;
    if (!recorder.checkSupport()) {
      toast.error(t('scripts.video.unsupported'));
      return;
    }
    cameraOn = await recorder.initialize();
    if (!cameraOn && recorder.error) toast.error(recorder.error);
  }

  async function startRecording() {
    if (!(await discardTake())) return;
    await recorder.start();
    if (!recorder.isRecording) {
      if (recorder.error) toast.error(recorder.error);
      return;
    }
    if (!playing) void play();
  }

  function stopRecording() {
    recorder.stop();
    pause();
  }

  async function upload() {
    const blob = recorder.recordedBlob;
    const user = $currentUser;
    const section = path[0];
    if (!blob || !user || !section) return;
    uploading = true;
    try {
      const result = await saveRecording({
        kind: 'video',
        blob,
        durationMs: recorder.durationMs,
        userId: user.id,
        scriptId,
        sectionId: section.id
      });
      if (!result.ok) {
        toast.error(t('scripts.video.uploadFailed'), { description: result.error ? t(result.error) : undefined });
        return;
      }
      toast.success(t('scripts.video.uploaded'));
      recorder.reset();
      listKey++;
    } finally {
      uploading = false;
    }
  }

  onDestroy(() => {
    pause();
    recorder.reset();
  });
</script>

<svelte:window onkeydown={onKey} />

<div class="space-y-8">
  <section class="space-y-4 rounded-lg border bg-card p-4 sm:p-5" aria-labelledby="teleprompter-title">
    <div class="flex flex-wrap items-center justify-between gap-2">
      <h2 id="teleprompter-title" class="flex items-center gap-1.5 text-sm font-medium">
        {t('scripts.video.title')}
        <InfoHint text={t('scripts.video.keys')} />
      </h2>
      {#if words > 0}
        <span class="text-xs tabular-nums text-muted-foreground">{t('scripts.video.duration', { time: duration })}</span>
      {/if}
    </div>

    <div class="flex flex-wrap items-center gap-2">
      <Button onclick={togglePlay} disabled={words === 0} aria-pressed={playing}>
        {#if playing}<Pause size={16} />{t('scripts.video.pause')}{:else}<Play size={16} />{t('scripts.video.start')}{/if}
      </Button>
      <Hint text={t('scripts.video.restart')}>
        <Button variant="ghost" size="icon" aria-label={t('scripts.video.restart')} onclick={restart}>
          <RotateCcw size={16} />
        </Button>
      </Hint>
      <Hint text={t('scripts.video.mirror')}>
        <Button variant="ghost" size="icon" aria-label={t('scripts.video.mirror')} aria-pressed={settings.mirror} onclick={toggleMirror}
          class={settings.mirror ? 'bg-accent text-accent-foreground' : ''}>
          <FlipHorizontal2 size={16} />
        </Button>
      </Hint>
      <Hint text={cameraOn ? t('scripts.video.cameraOff') : t('scripts.video.cameraOn')}>
        <Button variant="ghost" size="icon" aria-label={cameraOn ? t('scripts.video.cameraOff') : t('scripts.video.cameraOn')}
          aria-pressed={cameraOn} onclick={toggleCamera} disabled={uploading}>
          {#if cameraOn}<VideoOff size={16} />{:else}<Video size={16} />{/if}
        </Button>
      </Hint>
      {#if cameraOn}
        {#if recorder.isRecording}
          <Button variant="outline" onclick={stopRecording}>
            <Square size={14} class="fill-current text-destructive" />{t('scripts.video.stop')}
          </Button>
          <span class="flex items-center gap-1.5 text-xs tabular-nums text-destructive" role="status">
            <span class="size-2 rounded-full bg-destructive" aria-hidden="true"></span>
            {t('scripts.video.recording', { time: recorder.formattedDuration })}
          </span>
        {:else}
          <Button variant="outline" onclick={startRecording} disabled={words === 0 || uploading}>
            <Circle size={14} class="fill-current text-destructive" />{t('scripts.video.record')}
          </Button>
        {/if}
      {/if}
    </div>

    <div class="grid gap-4 sm:grid-cols-2">
      <div class="space-y-1.5">
        <div class="flex items-baseline justify-between gap-2">
          <span class="text-sm" id="tp-tempo">{t('scripts.video.tempo')}</span>
          <span class="text-xs tabular-nums text-muted-foreground">{t('scripts.video.tempoValue', { wpm: settings.wpm })}</span>
        </div>
        <Slider type="single" label={t('scripts.video.tempo')} min={MIN_WPM} max={MAX_WPM} step={WPM_STEP}
          value={settings.wpm} onValueChange={(v: number) => setWpm(v)} />
      </div>
      <div class="space-y-1.5">
        <div class="flex items-baseline justify-between gap-2">
          <span class="text-sm" id="tp-font">{t('scripts.video.fontSize')}</span>
          <span class="text-xs tabular-nums text-muted-foreground">{settings.fontSize} px</span>
        </div>
        <Slider type="single" label={t('scripts.video.fontSize')} min={MIN_FONT} max={MAX_FONT} step={FONT_STEP}
          value={settings.fontSize} onValueChange={(v: number) => setFont(v)} />
      </div>
    </div>

    {#if loading}
      <p class="text-sm text-muted-foreground" role="status">{t('common.loading')}</p>
    {:else if loadFailed}
      <p class="text-sm text-destructive-subtle-foreground">{t('scripts.video.loadFailed')}</p>
    {:else if words === 0}
      <p class="rounded-md border border-dashed bg-card p-3 text-sm text-muted-foreground">{t('scripts.video.empty')}</p>
    {:else}
      <div class="relative">
        <!-- Die Lesezeile: hier steht, was gerade zu sagen ist. -->
        <div class="pointer-events-none absolute inset-x-0 top-1/3 z-10 border-t-2 border-primary/40" aria-hidden="true"></div>
        <!-- svelte-ignore a11y_no_noninteractive_tabindex -->
        <div
          bind:this={box}
          class="h-[60vh] min-h-64 overflow-y-auto rounded-md border bg-muted/40 px-4 focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-hidden sm:px-8"
          tabindex="0"
          role="region"
          aria-label={t('scripts.video.region')}
        >
          <div
            class="mx-auto max-w-3xl space-y-[1em] leading-normal font-medium"
            style:font-size="{settings.fontSize}px"
            style:padding-block="calc(60vh / 3) calc(60vh * 2 / 3)"
            style:transform={settings.mirror ? 'scaleX(-1)' : undefined}
          >
            {#each paragraphs as paragraph (paragraph.id)}
              <p>
                {#each paragraph.segments as segment, i (i)}
                  {#if segment.kind === 'speech'}{segment.text}{:else if segment.kind === 'note'}<span
                      class="text-[0.6em] text-muted-foreground italic">({segment.text.replace(/^#\s*|\s*#$/g, '')})</span
                    >{:else}<span class="text-primary">{segment.text}</span>{/if}
                {/each}
              </p>
            {/each}
            {#if continuations.length && !playing}
              <div class="flex flex-wrap items-center gap-2 text-sm" style:transform={settings.mirror ? 'scaleX(-1)' : undefined}>
                <span class="text-muted-foreground">{t('scripts.video.continueWith')}</span>
                {#each continuations as next (next.to.id + (next.branchId ?? ''))}
                  <Button size="sm" variant="outline" onclick={() => extend(next)}>{next.label || next.to.title}</Button>
                {/each}
              </div>
            {/if}
          </div>
        </div>
        {#if cameraOn && recorder.stream}
          <!-- svelte-ignore a11y_media_has_caption -->
          <video
            bind:this={previewEl}
            autoplay
            muted
            playsinline
            aria-label={t('scripts.video.preview')}
            class="absolute right-2 bottom-2 z-20 w-28 scale-x-[-1] rounded-md border bg-muted shadow-sm sm:w-44"
          ></video>
        {/if}
      </div>
    {/if}

    {#if hasTake}
      <div class="space-y-3 rounded-md border bg-muted/40 p-3">
        <p class="text-sm font-medium">{t('scripts.video.take')}</p>
        <!-- svelte-ignore a11y_media_has_caption -->
        <video controls src={recorder.recordedUrl} class="w-full max-w-xl rounded-md"></video>
        <div class="flex flex-wrap gap-2">
          <Button variant="outline" onclick={upload} disabled={uploading}>
            {uploading ? t('scripts.video.uploading') : t('scripts.video.upload')}
          </Button>
          <Button variant="ghost" onclick={() => discardTake()} disabled={uploading}>{t('scripts.video.discard')}</Button>
        </div>
      </div>
    {/if}
  </section>

  {#if allSections.length}
    {#key listKey}
      <RecordingsList {scriptId} sections={allSections} />
    {/key}
  {/if}
</div>
