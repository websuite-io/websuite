import { ANALYSIS_SAMPLE_RATE, type AudioMetrics } from './audioMetrics';

/**
 * Decodes a recorded take and measures it. Decoding and resampling need the
 * Web Audio API and therefore the main thread; the heavy analysis runs in a
 * worker.
 */
export async function analyzeRecording(blob: Blob): Promise<AudioMetrics> {
  const arrayBuffer = await blob.arrayBuffer();

  const decodeContext = new AudioContext();
  let decoded: AudioBuffer;
  try {
    decoded = await decodeContext.decodeAudioData(arrayBuffer);
  } finally {
    void decodeContext.close();
  }

  // Resampled to 16 kHz mono: the pitch search is proportional to the sample
  // rate, and nothing in speech analysis needs more.
  const frames = Math.max(
    1,
    Math.round((decoded.duration * ANALYSIS_SAMPLE_RATE))
  );
  const offline = new OfflineAudioContext(1, frames, ANALYSIS_SAMPLE_RATE);
  const source = offline.createBufferSource();
  source.buffer = decoded;
  source.connect(offline.destination);
  source.start();
  const resampled = await offline.startRendering();
  const samples = resampled.getChannelData(0).slice();

  return runInWorker(samples);
}

function runInWorker(samples: Float32Array): Promise<AudioMetrics> {
  return new Promise((resolve, reject) => {
    const worker = new Worker(new URL('./audioMetrics.worker.ts', import.meta.url), {
      type: 'module'
    });

    worker.onmessage = (event: MessageEvent<{ ok: boolean; metrics?: AudioMetrics; error?: string }>) => {
      worker.terminate();
      if (event.data.ok && event.data.metrics) resolve(event.data.metrics);
      else reject(new Error(event.data.error ?? 'scripts.err.analysis'));
    };
    worker.onerror = (event) => {
      worker.terminate();
      reject(new Error(event.message || 'scripts.err.analysis'));
    };

    // Transferred, not copied - a few minutes of audio is several megabytes.
    worker.postMessage({ samples, sampleRate: ANALYSIS_SAMPLE_RATE }, [samples.buffer]);
  });
}
