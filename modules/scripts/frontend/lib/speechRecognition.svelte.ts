import { t } from '#core/i18n/i18n.svelte.ts';
interface SpeechRecognitionAlternative {
  transcript: string;
  confidence: number;
}

interface SpeechRecognitionResult {
  [index: number]: SpeechRecognitionAlternative;
  isFinal: boolean;
  length: number;
}

interface SpeechRecognitionEvent extends Event {
  results: {
    [index: number]: SpeechRecognitionResult;
    length: number;
  };
  resultIndex: number;
}

interface SpeechRecognitionErrorEvent extends Event {
  error: string;
  message?: string;
}

interface ISpeechRecognition extends EventTarget {
  continuous: boolean;
  interimResults: boolean;
  lang: string;
  maxAlternatives: number;
  start(): void;
  stop(): void;
  abort(): void;
  onerror: ((event: SpeechRecognitionErrorEvent) => void) | null;
  onresult: ((event: SpeechRecognitionEvent) => void) | null;
  onend: (() => void) | null;
  onstart: (() => void) | null;
}

declare global {
  interface Window {
    SpeechRecognition?: new () => ISpeechRecognition;
    webkitSpeechRecognition?: new () => ISpeechRecognition;
  }
}

type RecognitionStatus = 'idle' | 'listening' | 'processing' | 'error';

export interface SpeechRecognitionOptions {
  lang?: string;
  /**
   * Called with the words currently being recognised, before they are final.
   * Pushed rather than exposed as state so consumers in legacy (non-runes)
   * components can react to it - a `$:` statement resolves its dependencies at
   * compile time and would never see a rune getter change.
   */
  onInterim?: (text: string) => void;
}

/** Errors the engine raises routinely; they must not end the session. */
const TRANSIENT_ERRORS = new Set(['no-speech', 'aborted']);

export const DEFAULT_RECOGNITION_LANG = 'de-DE';

/**
 * Wraps the Web Speech API. Firefox implements no part of it, so `isSupported`
 * is false there from the very first render - consumers must offer an
 * explanation instead of silently hiding the microphone button.
 */
export function useSpeechRecognition() {
  const checkSupport = (): boolean => {
    if (typeof window === 'undefined') return false;
    return !!(window.SpeechRecognition || window.webkitSpeechRecognition);
  };

  // Not $state: a native host object does not belong in Svelte's proxy, and it
  // is never read reactively.
  let recognition: ISpeechRecognition | null = null;

  // Resolved eagerly so the UI can render the correct state before initialize()
  // runs (both consumers call it only after loading their data).
  let isSupported = $state(checkSupport());
  let isListening = $state(false);
  let status: RecognitionStatus = $state('idle');
  let error = $state<string | null>(null);
  let currentTranscript = $state('');

  // Kept separate from `error`: consumers render `error` as a red banner in a
  // slot shared with other messages, and a permanent "browser can't do this"
  // banner would mask them for the whole session.
  let unsupportedReason = $state<'no-api' | null>(checkSupport() ? null : 'no-api');

  let onTranscriptCallback: ((text: string) => void) | null = null;
  let onInterimCallback: ((text: string) => void) | null = null;
  let shouldRestart = false;
  let restartTimer: number | null = null;

  const clearRestartTimer = (): void => {
    if (restartTimer !== null) {
      clearTimeout(restartTimer);
      restartTimer = null;
    }
  };

  const detach = (instance: ISpeechRecognition): void => {
    instance.onstart = null;
    instance.onresult = null;
    instance.onerror = null;
    instance.onend = null;
  };

  const initialize = (
    onTranscript: (text: string) => void,
    options: SpeechRecognitionOptions = {}
  ): void => {
    if (typeof window === 'undefined') return;

    onTranscriptCallback = onTranscript;
    onInterimCallback = options.onInterim ?? null;

    const SpeechRecognitionAPI = window.SpeechRecognition || window.webkitSpeechRecognition;

    if (!SpeechRecognitionAPI) {
      isSupported = false;
      unsupportedReason = 'no-api';
      return;
    }

    // Idempotent: a second call must not leave a first, still-listening
    // instance running in the background.
    if (recognition) {
      shouldRestart = false;
      clearRestartTimer();
      detach(recognition);
      try {
        recognition.abort();
      } catch {
        /* already inactive */
      }
      recognition = null;
    }

    isSupported = true;
    unsupportedReason = null;

    const instance = new SpeechRecognitionAPI();
    recognition = instance;

    instance.continuous = true;
    instance.interimResults = true;
    instance.lang = options.lang ?? DEFAULT_RECOGNITION_LANG;
    instance.maxAlternatives = 1;

    instance.onstart = () => {
      isListening = true;
      status = 'listening';
      error = null;
    };

    instance.onresult = (event: SpeechRecognitionEvent) => {
      let finalized = '';
      let interim = '';

      // Only results from resultIndex onwards are new. Re-reading the whole
      // list glued unstable interim text onto already-finalised text and
      // produced duplicated, run-together words.
      for (let i = event.resultIndex; i < event.results.length; i++) {
        const result = event.results[i];
        const text = result[0]?.transcript ?? '';
        if (result.isFinal) {
          finalized += text;
        } else {
          interim += text;
        }
      }

      currentTranscript = interim.trim();
      onInterimCallback?.(currentTranscript);

      // Emitted as soon as a segment is final. The engine ends a continuous
      // session on its own after a pause, so anything held back until the user
      // presses stop would be lost on that automatic cut.
      const trimmed = finalized.trim();
      if (trimmed && onTranscriptCallback) {
        // The interim buffer is cleared first so a consumer that shows both
        // cannot briefly display the same words twice.
        currentTranscript = '';
        onInterimCallback?.('');
        onTranscriptCallback(trimmed);
      }
    };

    instance.onerror = (event: SpeechRecognitionErrorEvent) => {
      if (TRANSIENT_ERRORS.has(event.error)) {
        // Chrome fires `no-speech` after every thinking pause. Treating it as
        // fatal ended dictation and left a red banner that never cleared.
        console.debug('Speech recognition transient error:', event.error);
        return;
      }

      console.error('Speech recognition error:', event.error);

      if (event.error === 'audio-capture') {
        error = t('scripts.speech.micFailed');
      } else if (event.error === 'not-allowed' || event.error === 'service-not-allowed') {
        error = t('scripts.speech.micDenied');
      } else if (event.error === 'network') {
        error = t('scripts.speech.network');
      } else {
        error = t('scripts.speech.error', { error: event.error });
      }

      status = 'error';
      isListening = false;
      shouldRestart = false;
    };

    instance.onend = () => {
      currentTranscript = '';
      onInterimCallback?.('');

      if (shouldRestart) {
        // Restarting synchronously inside onend throws InvalidStateError in
        // Chrome, which silently ended dictation.
        clearRestartTimer();
        restartTimer = window.setTimeout(() => {
          restartTimer = null;
          if (!shouldRestart || recognition !== instance) return;
          try {
            instance.start();
          } catch (err) {
            console.error('Failed to restart recognition:', err);
            shouldRestart = false;
            isListening = false;
            status = 'idle';
          }
        }, 100);
        return;
      }

      isListening = false;
      if (status === 'listening' || status === 'processing') {
        status = 'idle';
      }
    };
  };

  const start = (): void => {
    if (!recognition || !isSupported || isListening) return;

    try {
      error = null;
      currentTranscript = '';
      status = 'processing';
      shouldRestart = true;
      recognition.start();
    } catch (err) {
      console.error('Failed to start recognition:', err);
      error = t('scripts.speech.startFailed');
      status = 'error';
      isListening = false;
      shouldRestart = false;
    }
  };

  const stop = (): void => {
    if (!recognition) return;

    shouldRestart = false;
    clearRestartTimer();

    try {
      recognition.stop();
    } catch (err) {
      console.error('Failed to stop recognition:', err);
    }
  };

  const toggle = (): void => {
    if (isListening) {
      stop();
    } else {
      start();
    }
  };

  /**
   * Must be called from the consumer's onDestroy. Without it the recogniser
   * keeps auto-restarting after navigation and the microphone indicator stays lit.
   */
  const destroy = (): void => {
    shouldRestart = false;
    clearRestartTimer();
    onTranscriptCallback = null;
    onInterimCallback = null;

    if (recognition) {
      detach(recognition);
      try {
        recognition.abort();
      } catch {
        /* already inactive */
      }
      recognition = null;
    }

    isListening = false;
    currentTranscript = '';
    status = 'idle';
  };

  return {
    get isSupported() { return isSupported; },
    get unsupportedReason() { return unsupportedReason; },
    /** currentTranscript holds unconfirmed words that grow as you speak, so a
     *  consumer can follow the position without waiting for a final result. */
    get supportsInterim() { return true; },
    get isListening() { return isListening; },
    get status() { return status; },
    get error() { return error; },
    get currentTranscript() { return currentTranscript; },
    initialize,
    start,
    stop,
    toggle,
    destroy,
    checkSupport
  };
}
