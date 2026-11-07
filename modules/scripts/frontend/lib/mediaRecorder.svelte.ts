import { t } from '#core/i18n/i18n.svelte.ts';
import { mediaDevices } from '#core/platform/mediaDevices.svelte.ts';

export type RecorderStatus = 'idle' | 'recording' | 'paused' | 'stopped' | 'error';
export type RecorderKind = 'audio' | 'video';

export interface MediaRecorderReturn {
  readonly kind: RecorderKind;
  readonly isSupported: boolean;
  readonly isRecording: boolean;
  readonly isPaused: boolean;
  readonly status: RecorderStatus;
  readonly error: string | null;
  readonly recordedBlob: Blob | null;
  readonly recordedUrl: string | null;
  /** Live stream while initialized - bind to a <video> for the camera preview. */
  readonly stream: MediaStream | null;
  /** Elapsed whole seconds, for display. */
  readonly duration: number;
  /** Elapsed milliseconds, measured from wall clock. Use for persistence. */
  readonly durationMs: number;
  readonly formattedDuration: string;
  initialize: () => Promise<boolean>;
  start: () => Promise<void>;
  pause: () => void;
  resume: () => void;
  stop: () => void;
  reset: () => void;
  checkSupport: () => boolean;
}

interface KindConfig {
  mimeTypes: string[];
  fallbackMimeType: string;
  constraints: MediaStreamConstraints;
  /** Name of the hardware, used in error messages. */
  device: string;
  unsupported: string;
}

const CONFIG: Record<RecorderKind, KindConfig> = {
  audio: {
    mimeTypes: ['audio/webm;codecs=opus', 'audio/webm', 'audio/ogg;codecs=opus', 'audio/mp4'],
    // Siehe den Notnagel beim Video: wer hier landet, ist Safari - und Safari
    // schreibt mp4, nicht webm.
    fallbackMimeType: 'audio/mp4',
    constraints: {
      // Unprocessed on purpose: the automatic gain control would level the
      // dynamics away, and the recording is analysed for loudness and pitch.
      audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: false }
    },
    device: 'scripts.rec.microphone',
    unsupported: 'scripts.rec.audioUnsupported'
  },
  video: {
    mimeTypes: [
      'video/webm;codecs=vp9,opus',
      'video/webm;codecs=vp8,opus',
      'video/webm',
      'video/mp4'
    ],
    /*
     * Der Notnagel ist **mp4**, nicht webm.
     *
     * Erreicht wird er nur in zwei entarteten Fällen: ein Browser ohne
     * `MediaRecorder.isTypeSupported` (das war altes Safari) und ein Recorder,
     * der seinen eigenen `mimeType` nicht meldet. Beide sind Safari - und Safari
     * nimmt **kein** WebM auf. Mit `video/webm` hier verlangten wir dort ein
     * Format, das das Gerät nicht schreiben kann, und legten die Datei danach
     * auch noch unter der falschen Endung ab.
     */
    fallbackMimeType: 'video/mp4',
    constraints: {
      audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: false },
      video: { width: { ideal: 1280 }, height: { ideal: 720 } }
    },
    device: 'scripts.rec.camera',
    unsupported: 'scripts.rec.videoUnsupported'
  }
};

/**
 * Wraps MediaRecorder for both audio and video. Audio and video previously had
 * two line-for-line duplicate hooks that drifted apart; this is the single
 * implementation both now share.
 */
export function useMediaRecorder(kind: RecorderKind): MediaRecorderReturn {
  const config = CONFIG[kind];

  let mediaRecorder: MediaRecorder | null = null;
  let chunks: Blob[] = [];

  let isSupported = $state(false);
  let isRecording = $state(false);
  let isPaused = $state(false);
  let status: RecorderStatus = $state('idle');
  let error = $state<string | null>(null);
  let recordedBlob = $state<Blob | null>(null);
  let recordedUrl = $state<string | null>(null);
  let stream = $state<MediaStream | null>(null);
  let durationMs = $state(0);

  // Duration is measured from the wall clock rather than counted by an interval:
  // a 1 Hz counter under-reports short takes and is throttled in background tabs,
  // and this value is what gets persisted.
  let segmentStartedAt = 0;
  let accumulatedMs = 0;
  let ticker: number | null = null;

  const elapsedMs = (): number =>
    accumulatedMs + (segmentStartedAt ? Date.now() - segmentStartedAt : 0);

  const stopTicker = (): void => {
    if (ticker !== null) {
      clearInterval(ticker);
      ticker = null;
    }
  };

  const startTicker = (): void => {
    stopTicker();
    ticker = window.setInterval(() => {
      durationMs = elapsedMs();
    }, 200);
  };

  const checkSupport = (): boolean => {
    if (typeof window === 'undefined') return false;
    return !!(
      navigator.mediaDevices &&
      typeof navigator.mediaDevices.getUserMedia === 'function' &&
      window.MediaRecorder
    );
  };

  const getSupportedMimeType = (): string => {
    // Older Safari shipped MediaRecorder without isTypeSupported.
    const isTypeSupported = (MediaRecorder as Partial<typeof MediaRecorder>).isTypeSupported;
    if (typeof isTypeSupported !== 'function') {
      return config.fallbackMimeType;
    }
    for (const type of config.mimeTypes) {
      if (MediaRecorder.isTypeSupported(type)) {
        return type;
      }
    }
    return '';
  };

  const cleanupStream = (): void => {
    if (stream) {
      stream.getTracks().forEach((track) => track.stop());
      stream = null;
    }
  };

  /**
   * Detaches every handler before stopping. MediaRecorder.stop() only queues
   * `onstop`, so without detaching, a teardown would be undone moments later by
   * a handler that re-assigns recordedBlob/recordedUrl on a discarded recorder.
   */
  const cleanupRecorder = (): void => {
    if (!mediaRecorder) return;

    mediaRecorder.ondataavailable = null;
    mediaRecorder.onstop = null;
    mediaRecorder.onerror = null;
    mediaRecorder.onpause = null;
    mediaRecorder.onresume = null;

    if (mediaRecorder.state !== 'inactive') {
      try {
        mediaRecorder.stop();
      } catch (e) {
        console.warn(`[${kind}Recorder] Error stopping MediaRecorder:`, e);
      }
    }

    mediaRecorder = null;
  };

  const revokeRecordedUrl = (): void => {
    if (recordedUrl) {
      URL.revokeObjectURL(recordedUrl);
      recordedUrl = null;
    }
  };

  const describeInitError = (err: unknown): string => {
    if (err instanceof DOMException) {
      switch (err.name) {
        case 'NotAllowedError':
          return t('scripts.rec.denied', { device: t(config.device) });
        case 'NotFoundError':
          return t('scripts.rec.notFound', { device: t(config.device) });
        case 'NotReadableError':
          return t('scripts.rec.inUse', { device: t(config.device) });
        case 'OverconstrainedError':
          return t('scripts.rec.overconstrained', { device: t(config.device) });
        default:
          return t('scripts.rec.accessError', { device: t(config.device), message: err.message });
      }
    }
    return t('scripts.rec.initFailed', { device: t(config.device) });
  };

  /**
   * Applies the user's remembered microphone / camera to the base constraints.
   * `exact` is used on purpose: silently falling back to a different device
   * when the chosen one is busy would be worse than a clear failure, which
   * acquireStream() then handles explicitly.
   */
  const buildConstraints = (usePreferred: boolean): MediaStreamConstraints => {
    const base = config.constraints;
    const audioId = usePreferred ? mediaDevices.selectedId('audioinput') : null;
    const videoId = usePreferred ? mediaDevices.selectedId('videoinput') : null;

    const constraints: MediaStreamConstraints = {
      audio: audioId
        ? { ...(base.audio as MediaTrackConstraints), deviceId: { exact: audioId } }
        : base.audio
    };

    if (base.video) {
      constraints.video = videoId
        ? { ...(base.video as MediaTrackConstraints), deviceId: { exact: videoId } }
        : base.video;
    }

    return constraints;
  };

  const acquireStream = async (): Promise<MediaStream> => {
    try {
      return await navigator.mediaDevices.getUserMedia(buildConstraints(true));
    } catch (err) {
      // The remembered device can disappear between sessions (unplugged
      // headset, changed docking station). Forget it and take the default
      // rather than dead-ending the user on a device that no longer exists.
      const isMissingDevice =
        err instanceof DOMException &&
        (err.name === 'OverconstrainedError' || err.name === 'NotFoundError');

      const hadPreference =
        mediaDevices.selectedId('audioinput') || mediaDevices.selectedId('videoinput');

      if (!isMissingDevice || !hadPreference) throw err;

      console.warn(`[${kind}Recorder] Preferred device unavailable, falling back to default.`);
      mediaDevices.select('audioinput', null);
      mediaDevices.select('videoinput', null);
      return await navigator.mediaDevices.getUserMedia(buildConstraints(false));
    }
  };

  const initialize = async (): Promise<boolean> => {
    if (typeof window === 'undefined') return false;

    // isSupported reflects browser capability only. A denied permission is an
    // error, not a missing feature, and must stay recoverable.
    if (!checkSupport()) {
      isSupported = false;
      error = t(config.unsupported);
      status = 'error';
      return false;
    }

    isSupported = true;

    cleanupRecorder();
    cleanupStream();

    try {
      stream = await acquireStream();

      // Device labels are blank until access has been granted once, so the
      // picker only becomes readable after this point.
      void mediaDevices.refresh();

      const mimeType = getSupportedMimeType();
      if (!mimeType) {
        throw new Error(t('scripts.rec.noFormat'));
      }

      const recorder = new MediaRecorder(stream, { mimeType });
      mediaRecorder = recorder;
      error = null;
      status = 'idle';

      recorder.ondataavailable = (event: BlobEvent) => {
        if (event.data && event.data.size > 0) {
          chunks.push(event.data);
        }
      };

      recorder.onstop = () => {
        // Always return to a clean idle state first. The previous version
        // returned early on empty input and left isRecording stuck true, the
        // timer running and the microphone open, with no way back.
        stopTicker();
        durationMs = elapsedMs();
        segmentStartedAt = 0;
        isRecording = false;
        isPaused = false;

        const mimeTypeAtStop = recorder.mimeType || config.fallbackMimeType;

        // The stream's tracks are ended below, so this recorder can never be
        // restarted; drop it and let start() build a fresh one.
        cleanupStream();
        mediaRecorder = null;

        if (chunks.length === 0) {
          error = t('scripts.rec.empty');
          status = 'error';
          return;
        }

        recordedBlob = new Blob(chunks, { type: mimeTypeAtStop });
        revokeRecordedUrl();
        recordedUrl = URL.createObjectURL(recordedBlob);
        status = 'stopped';
      };

      recorder.onerror = (event: Event) => {
        const cause = (event as { error?: DOMException }).error;
        console.error(`[${kind}Recorder] MediaRecorder error:`, cause ?? event);

        error = cause
          ? t('scripts.rec.failedWith', { name: cause.name, message: cause.message })
          : t('scripts.rec.failed');
        status = 'error';
        isRecording = false;
        isPaused = false;
        stopTicker();
        segmentStartedAt = 0;
        cleanupStream();
        mediaRecorder = null;
      };

      recorder.onpause = () => {
        accumulatedMs = elapsedMs();
        segmentStartedAt = 0;
        stopTicker();
        isPaused = true;
        status = 'paused';
      };

      recorder.onresume = () => {
        segmentStartedAt = Date.now();
        startTicker();
        isPaused = false;
        status = 'recording';
      };

      return true;
    } catch (err) {
      console.error(`[${kind}Recorder] Failed to initialize:`, err);
      error = describeInitError(err);
      status = 'error';
      cleanupStream();
      mediaRecorder = null;
      return false;
    }
  };

  const start = async (): Promise<void> => {
    if (isRecording) return;

    if (!mediaRecorder) {
      const initialized = await initialize();
      if (!initialized || !mediaRecorder) return;
    }

    if (mediaRecorder.state !== 'inactive') {
      console.warn(`[${kind}Recorder] Not inactive:`, mediaRecorder.state);
      return;
    }

    try {
      chunks = [];
      recordedBlob = null;
      revokeRecordedUrl();

      accumulatedMs = 0;
      durationMs = 0;
      error = null;

      mediaRecorder.start(100);

      segmentStartedAt = Date.now();
      startTicker();
      isRecording = true;
      isPaused = false;
      status = 'recording';
    } catch (err) {
      console.error(`[${kind}Recorder] Failed to start:`, err);
      error = t('scripts.rec.startFailed');
      status = 'error';
      isRecording = false;
      stopTicker();
      segmentStartedAt = 0;
    }
  };

  const pause = (): void => {
    if (mediaRecorder && isRecording && !isPaused && mediaRecorder.state === 'recording') {
      mediaRecorder.pause();
    }
  };

  const resume = (): void => {
    if (mediaRecorder && isRecording && isPaused && mediaRecorder.state === 'paused') {
      mediaRecorder.resume();
    }
  };

  const stop = (): void => {
    if (!mediaRecorder || !isRecording || mediaRecorder.state === 'inactive') return;

    try {
      mediaRecorder.stop();
    } catch (err) {
      console.error(`[${kind}Recorder] Failed to stop:`, err);
      error = t('scripts.rec.stopFailed');
      status = 'error';
      isRecording = false;
      isPaused = false;
      stopTicker();
      segmentStartedAt = 0;
      cleanupStream();
      mediaRecorder = null;
    }
  };

  const reset = (): void => {
    // cleanupRecorder detaches onstop first, so the queued stop event cannot
    // resurrect recordedBlob/recordedUrl after this point.
    cleanupRecorder();
    cleanupStream();
    stopTicker();

    chunks = [];
    recordedBlob = null;
    revokeRecordedUrl();

    accumulatedMs = 0;
    segmentStartedAt = 0;
    durationMs = 0;
    status = 'idle';
    error = null;
    isRecording = false;
    isPaused = false;
  };

  const formatDuration = (ms: number): string => {
    const total = Math.floor(ms / 1000);
    const mins = Math.floor(total / 60);
    const secs = total % 60;
    return `${mins}:${secs.toString().padStart(2, '0')}`;
  };

  return {
    kind,
    get isSupported() { return isSupported; },
    get isRecording() { return isRecording; },
    get isPaused() { return isPaused; },
    get status() { return status; },
    get error() { return error; },
    get recordedBlob() { return recordedBlob; },
    get recordedUrl() { return recordedUrl; },
    get stream() { return stream; },
    get duration() { return Math.floor(durationMs / 1000); },
    get durationMs() { return durationMs; },
    get formattedDuration() { return formatDuration(durationMs); },
    initialize,
    start,
    pause,
    resume,
    stop,
    reset,
    checkSupport
  };
}

export const useAudioRecorder = (): MediaRecorderReturn => useMediaRecorder('audio');
export const useVideoRecorder = (): MediaRecorderReturn => useMediaRecorder('video');
