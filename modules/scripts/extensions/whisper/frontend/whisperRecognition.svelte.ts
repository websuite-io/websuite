import { t } from '#core/i18n/i18n.svelte.ts';
import { mediaDevices } from '#core/platform/mediaDevices.svelte.ts';

export type WhisperStatus = 'idle' | 'loading' | 'listening' | 'error';

/**
 * Whisper variants, smallest first. Bigger models are noticeably better at
 * German but cost download size and CPU/GPU time on every chunk.
 */
export const WHISPER_MODELS = [
  { id: 'onnx-community/whisper-tiny', label: 'scripts.whisper.tiny' },
  { id: 'onnx-community/whisper-base', label: 'scripts.whisper.base' },
  { id: 'onnx-community/whisper-small', label: 'scripts.whisper.small' }
] as const;

import { DEFAULT_WHISPER_MODEL } from '#modules/scripts/public/index.ts';

const SAMPLE_RATE = 16000;
/** Audio fed to the model per pass. */
const WINDOW_SECONDS = 4;
/** How often a pass is started. The difference to WINDOW_SECONDS is overlap,
 *  so a word spoken across a chunk boundary is not lost. */
const STRIDE_SECONDS = 2.5;

/**
 * Collects microphone samples in the audio thread. Written inline as a blob so
 * the worklet needs no separate asset in the build.
 */
const WORKLET_SOURCE = `
class PcmCollector extends AudioWorkletProcessor {
  process(inputs) {
    const channel = inputs[0] && inputs[0][0];
    if (channel && channel.length) this.port.postMessage(new Float32Array(channel));
    return true;
  }
}
registerProcessor('pcm-collector', PcmCollector);
`;

export interface WhisperOptions {
  model?: string;
  language?: string;
  /** Accepted for API symmetry with the Web Speech hook. Whisper produces
   *  only finished chunks, so this is never called. */
  onInterim?: (text: string) => void;
}

/**
 * Speech recognition that runs entirely on this machine: the model is
 * downloaded once, cached by the browser, and executed in the page. Nothing is
 * sent to a server, there are no API costs, and it works in Firefox, which has
 * no Web Speech API.
 *
 * The trade-off is latency: Whisper transcribes in chunks, so results arrive
 * one or two seconds behind, where Web Speech streams interim words almost
 * immediately.
 */
export function useWhisperRecognition() {
  let isSupported = $state(true);
  let isListening = $state(false);
  let status: WhisperStatus = $state('idle');
  let error = $state<string | null>(null);
  let currentTranscript = $state('');
  let loadProgress = $state(0);
  let modelReady = $state(false);
  let backend = $state<'webgpu' | 'wasm' | null>(null);

  let transcriber: unknown = null;
  let loading: Promise<boolean> | null = null;

  let audioContext: AudioContext | null = null;
  let workletNode: AudioWorkletNode | null = null;
  let sourceNode: MediaStreamAudioSourceNode | null = null;
  let stream: MediaStream | null = null;
  let workletUrl: string | null = null;

  let buffer: Float32Array = new Float32Array(0);
  let timer: number | null = null;
  let busy = false;
  let destroyed = false;
  let lastTail = '';

  let onTranscriptCallback: ((text: string) => void) | null = null;
  let options: Required<Pick<WhisperOptions, 'model' | 'language'>> = {
    model: DEFAULT_WHISPER_MODEL,
    language: 'de'
  };

  const checkSupport = (): boolean =>
    typeof window !== 'undefined' &&
    !!navigator.mediaDevices?.getUserMedia &&
    typeof AudioContext !== 'undefined';

  const loadModel = async (): Promise<boolean> => {
    if (modelReady) return true;
    if (loading) return loading;

    loading = (async () => {
      status = 'loading';
      loadProgress = 0;
      error = null;

      try {
        // Imported lazily: the runtime plus the ONNX backend is far too large
        // to sit in the initial bundle for everyone who never uses it.
        const { pipeline, env } = await import('@huggingface/transformers');

        // Without this the library first probes this origin for a local copy
        // of the model. SvelteKit answers unknown paths with the app shell, so
        // the probe returns HTML instead of a clean 404 and the load fails in
        // a confusing way.
        env.allowLocalModels = false;

        // Multi-threaded WASM needs SharedArrayBuffer, which needs COOP/COEP
        // headers this app does not send. Asking for one thread keeps it from
        // trying and failing.
        const wasmBackend = env.backends?.onnx?.wasm;
        if (wasmBackend && !globalThis.crossOriginIsolated) {
          wasmBackend.numThreads = 1;
        }

        const onProgress = (event: { status?: string; progress?: number }) => {
          if (event.status === 'progress' && typeof event.progress === 'number') {
            loadProgress = Math.round(event.progress);
          }
        };

        try {
          transcriber = await pipeline('automatic-speech-recognition', options.model, {
            device: 'webgpu',
            dtype: { encoder_model: 'fp32', decoder_model_merged: 'q4' },
            progress_callback: onProgress
          });
          backend = 'webgpu';
        } catch (gpuError) {
          // Firefox only gained WebGPU recently and it is still off on some
          // platforms; WASM is slower but always available.
          console.warn('[whisper] WebGPU unavailable, falling back to WASM:', gpuError);
          transcriber = await pipeline('automatic-speech-recognition', options.model, {
            device: 'wasm',
            dtype: 'q8',
            progress_callback: onProgress
          });
          backend = 'wasm';
        }

        modelReady = true;
        loadProgress = 100;
        return true;
      } catch (err) {
        console.error('[whisper] Failed to load model:', err);
        error = t('scripts.speech.modelFailed');
        status = 'error';
        return false;
      } finally {
        loading = null;
      }
    })();

    return loading;
  };

  const appendSamples = (samples: Float32Array): void => {
    const maxSamples = SAMPLE_RATE * WINDOW_SECONDS;
    const merged = new Float32Array(buffer.length + samples.length);
    merged.set(buffer, 0);
    merged.set(samples, buffer.length);
    buffer = merged.length > maxSamples ? merged.slice(merged.length - maxSamples) : merged;
  };

  /**
   * Overlapping windows re-transcribe the tail of the previous pass, so the
   * same words can come back twice. Dropping a leading repeat of what was last
   * emitted keeps the duplicates out.
   */
  const dedupe = (text: string): string => {
    if (!lastTail) return text;
    const lower = text.toLowerCase().trimStart();
    const tail = lastTail.toLowerCase();
    return lower.startsWith(tail) ? text.trimStart().slice(tail.length).trimStart() : text;
  };

  const transcribeWindow = async (): Promise<void> => {
    if (busy || destroyed || !transcriber || buffer.length < SAMPLE_RATE) return;

    busy = true;
    const audio = buffer.slice();

    try {
      const run = transcriber as (
        input: Float32Array,
        opts: Record<string, unknown>
      ) => Promise<{ text?: string }>;

      const result = await run(audio, { language: options.language, task: 'transcribe' });
      if (destroyed) return;

      const raw = (result?.text ?? '').trim();
      if (!raw) return;

      // Whisper emits these for silence or music instead of an empty string.
      if (/^[\[(].*[\])]$/.test(raw)) return;

      const fresh = dedupe(raw).trim();
      currentTranscript = fresh;

      if (fresh) {
        lastTail = raw.slice(-40);
        onTranscriptCallback?.(fresh);
      }
    } catch (err) {
      console.error('[whisper] Transcription failed:', err);
    } finally {
      busy = false;
    }
  };

  const initialize = (
    onTranscript: (text: string) => void,
    opts: WhisperOptions = {}
  ): void => {
    const nextModel = opts.model ?? DEFAULT_WHISPER_MODEL;

    // initialize() doubles as "revive": the page calls it again after
    // destroy() when the user picks another model, and a permanently
    // destroyed hook would silently refuse to start again.
    destroyed = false;
    onTranscriptCallback = onTranscript;

    if (nextModel !== options.model) {
      transcriber = null;
      modelReady = false;
      loadProgress = 0;
      backend = null;
    }

    options = { model: nextModel, language: opts.language ?? 'de' };
    isSupported = checkSupport();
    if (!isSupported) {
      error = t('scripts.speech.noAudio');
    }
  };

  const start = async (): Promise<void> => {
    if (isListening || destroyed) return;
    if (!checkSupport()) {
      isSupported = false;
      error = t('scripts.speech.noAudio');
      status = 'error';
      return;
    }

    if (!(await loadModel())) return;

    try {
      const preferred = mediaDevices.selectedId('audioinput');
      stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          echoCancellation: true,
          noiseSuppression: true,
          ...(preferred ? { deviceId: { exact: preferred } } : {})
        }
      });

      // Whisper expects 16 kHz mono; asking the context for that rate avoids
      // resampling the buffer ourselves.
      audioContext = new AudioContext({ sampleRate: SAMPLE_RATE });
      workletUrl = URL.createObjectURL(new Blob([WORKLET_SOURCE], { type: 'application/javascript' }));
      await audioContext.audioWorklet.addModule(workletUrl);

      sourceNode = audioContext.createMediaStreamSource(stream);
      workletNode = new AudioWorkletNode(audioContext, 'pcm-collector');
      workletNode.port.onmessage = (event: MessageEvent<Float32Array>) => {
        if (!destroyed) appendSamples(event.data);
      };
      sourceNode.connect(workletNode);
      // Not connected to the destination: nothing should be played back.

      buffer = new Float32Array(0);
      lastTail = '';
      currentTranscript = '';
      isListening = true;
      status = 'listening';
      error = null;

      timer = window.setInterval(() => void transcribeWindow(), STRIDE_SECONDS * 1000);
      void mediaDevices.refresh();
    } catch (err) {
      console.error('[whisper] Failed to start:', err);
      error =
        err instanceof DOMException && err.name === 'NotAllowedError'
          ? t('scripts.speech.micDenied')
          : t('scripts.rec.startFailed');
      status = 'error';
      await teardownAudio();
    }
  };

  const teardownAudio = async (): Promise<void> => {
    if (timer !== null) {
      clearInterval(timer);
      timer = null;
    }
    if (workletNode) {
      workletNode.port.onmessage = null;
      workletNode.disconnect();
      workletNode = null;
    }
    if (sourceNode) {
      sourceNode.disconnect();
      sourceNode = null;
    }
    if (audioContext) {
      try {
        await audioContext.close();
      } catch {
        /* already closed */
      }
      audioContext = null;
    }
    if (stream) {
      stream.getTracks().forEach((track) => track.stop());
      stream = null;
    }
    if (workletUrl) {
      URL.revokeObjectURL(workletUrl);
      workletUrl = null;
    }
    buffer = new Float32Array(0);
  };

  const stop = async (): Promise<void> => {
    if (!isListening) return;
    isListening = false;

    if (timer !== null) {
      clearInterval(timer);
      timer = null;
    }

    // One last pass so the final words are not dropped.
    await transcribeWindow();
    await teardownAudio();

    currentTranscript = '';
    if (status === 'listening') status = 'idle';
  };

  const toggle = async (): Promise<void> => {
    if (isListening) await stop();
    else await start();
  };

  const destroy = (): void => {
    destroyed = true;
    onTranscriptCallback = null;
    isListening = false;
    status = 'idle';
    void teardownAudio();
  };

  return {
    get isSupported() { return isSupported; },
    /** Whisper only ever produces finished chunks - there is nothing
     *  provisional to follow between them. */
    get supportsInterim() { return false; },
    get isListening() { return isListening; },
    get status() { return status; },
    get error() { return error; },
    get currentTranscript() { return currentTranscript; },
    get loadProgress() { return loadProgress; },
    get modelReady() { return modelReady; },
    get backend() { return backend; },
    initialize,
    start,
    stop,
    toggle,
    destroy,
    checkSupport
  };
}
