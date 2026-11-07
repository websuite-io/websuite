import { modules } from '#core/shell/registry.svelte.ts';

/**
 * Spracherkennung auf diesem Rechner - ein Platz für eine Erweiterung (1.0, `scripts.whisper`).
 *
 * Bis 1.0 lag Whisper im Modul, mit `@huggingface/transformers` als Paket. Nicht jeder Vertrieb
 * braucht es: Chrome und Safari erkennen selbst. Jetzt meldet die Erweiterung ihre Erkennung hier an
 * (`registerLocalRecognition` aus `public/`), und die Übungen nehmen sie nur, solange die
 * Erweiterung an ist. Ohne sie gibt `useLocalRecognition()` eine Erkennung, die nichts kann - die
 * Übung zeigt dann den Hinweis, dass dieses Gerät keine Erkennung hat.
 */

export type LocalRecognitionStatus = 'idle' | 'loading' | 'listening' | 'error';

export interface LocalRecognitionOptions {
  model?: string;
  language?: string;
  onInterim?: (text: string) => void;
}

/** Was eine Übung von einer Erkennung braucht - dieselbe Form wie `useSpeechRecognition`. */
export interface LocalRecognizer {
  readonly isSupported: boolean;
  readonly supportsInterim: boolean;
  readonly isListening: boolean;
  readonly status: LocalRecognitionStatus;
  readonly error: string | null;
  readonly currentTranscript: string;
  readonly loadProgress: number;
  readonly modelReady: boolean;
  readonly backend: 'webgpu' | 'wasm' | null;
  initialize: (onTranscript: (text: string) => void, options?: LocalRecognitionOptions) => void;
  start: () => Promise<void>;
  stop: () => Promise<void>;
  toggle: () => Promise<void>;
  destroy: () => void;
  checkSupport: () => boolean;
}

export interface LocalRecognitionProvider {
  /** Kennung der Erweiterung (`scripts.whisper`) - nur solange sie an ist. */
  id: string;
  /** Wählbare Modelle, kleinstes zuerst; `label` ist ein Schlüssel für `t()`. */
  models: readonly { id: string; label: string }[];
  /** Muss während der Initialisierung der Seite gerufen werden (Runes). */
  create: () => LocalRecognizer;
}

const providers: LocalRecognitionProvider[] = [];

export function registerLocalRecognition(provider: LocalRecognitionProvider): void {
  if (!providers.some((p) => p.id === provider.id)) providers.push(provider);
}

function active(): LocalRecognitionProvider | undefined {
  return providers.find((p) => modules.isAvailable(p.id));
}

/** Gibt es gerade eine Erkennung auf diesem Rechner? */
export function hasLocalRecognition(): boolean {
  return active() !== undefined;
}

/** Die Modelle der Erkennung - leer, wenn keine an ist. */
export function localModels(): readonly { id: string; label: string }[] {
  return active()?.models ?? [];
}

/** Eine Erkennung, die nichts kann - wenn keine Erweiterung sie stellt. */
function unavailable(): LocalRecognizer {
  return {
    isSupported: false,
    supportsInterim: false,
    isListening: false,
    status: 'idle',
    error: null,
    currentTranscript: '',
    loadProgress: 0,
    modelReady: false,
    backend: null,
    initialize: () => {},
    start: async () => {},
    stop: async () => {},
    toggle: async () => {},
    destroy: () => {},
    checkSupport: () => false
  };
}

export function useLocalRecognition(): LocalRecognizer {
  return active()?.create() ?? unavailable();
}
