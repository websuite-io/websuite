import { analyzeAudio, type AudioMetrics } from './audioMetrics';

/**
 * Keeps the autocorrelation off the main thread - a few minutes of audio is
 * one to two seconds of work, which would otherwise freeze the page.
 */
self.onmessage = (event: MessageEvent<{ samples: Float32Array; sampleRate: number }>) => {
  try {
    const metrics: AudioMetrics = analyzeAudio(event.data.samples, event.data.sampleRate);
    self.postMessage({ ok: true, metrics });
  } catch (error) {
    self.postMessage({ ok: false, error: (error as Error).message });
  }
};
