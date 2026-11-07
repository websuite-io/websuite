/**
 * Signal analysis of a recorded take. Pure functions over mono PCM - no DOM,
 * no browser APIs - so the maths can be exercised outside a browser.
 *
 * Everything here measures how something was said, never what it means.
 */

export const ANALYSIS_SAMPLE_RATE = 16000;

const FRAME_MS = 30;
const HOP_MS = 10;
/** Silence shorter than this is articulation, not a breath. */
const MIN_PAUSE_MS = 300;
/** Human speech range; below/above this an autocorrelation peak is noise. */
const F0_MIN_HZ = 70;
const F0_MAX_HZ = 350;
const PITCH_WINDOW_MS = 40;
/** Every second frame - pitch does not need 10 ms resolution and it is costly. */
const PITCH_HOP_FRAMES = 2;
/** Normalised autocorrelation below this is not a periodic (voiced) frame. */
const VOICING_THRESHOLD = 0.3;

export interface Pause {
  startSec: number;
  durationSec: number;
}

export interface AudioMetrics {
  durationSec: number;
  /** Time between the first and last sound, minus the pauses. */
  speechSec: number;
  pauses: Pause[];
  longestPauseSec: number;
  pauseRatio: number;
  loudness: {
    /** Mean level of the speech frames, in dBFS (negative). */
    meanDb: number;
    /** Standard deviation of the speech frames - the dynamics. */
    variationDb: number;
    noiseFloorDb: number;
  };
  pitch: {
    medianHz: number;
    /** Span between the 10th and 90th percentile, in semitones. */
    rangeSemitones: number;
    /** Share of speech frames with a detectable pitch. */
    voicedRatio: number;
  } | null;
  /** Downsampled for drawing; roughly 200 points. */
  timeline: { t: number; db: number; f0: number | null }[];
}

function percentile(sorted: number[], p: number): number {
  if (sorted.length === 0) return 0;
  const index = Math.min(sorted.length - 1, Math.max(0, Math.round((p / 100) * (sorted.length - 1))));
  return sorted[index];
}

/**
 * Fundamental frequency by normalised autocorrelation. Simple and robust
 * enough for "is the delivery monotone", which is all we ask of it.
 */
function estimateF0(samples: Float32Array, start: number, length: number, sampleRate: number): number | null {
  const minLag = Math.floor(sampleRate / F0_MAX_HZ);
  const maxLag = Math.min(Math.floor(sampleRate / F0_MIN_HZ), length - 1);
  if (maxLag <= minLag) return null;

  let energy = 0;
  for (let i = 0; i < length; i++) {
    const v = samples[start + i];
    energy += v * v;
  }
  if (energy <= 0) return null;

  let bestLag = -1;
  let bestScore = 0;

  for (let lag = minLag; lag <= maxLag; lag++) {
    let correlation = 0;
    let lagEnergy = 0;
    const count = length - lag;
    for (let i = 0; i < count; i++) {
      const a = samples[start + i];
      const b = samples[start + i + lag];
      correlation += a * b;
      lagEnergy += b * b;
    }
    if (lagEnergy <= 0) continue;

    const score = correlation / Math.sqrt(energy * lagEnergy);
    if (score > bestScore) {
      bestScore = score;
      bestLag = lag;
    }
  }

  if (bestLag < 0 || bestScore < VOICING_THRESHOLD) return null;
  return sampleRate / bestLag;
}

export function analyzeAudio(
  samples: Float32Array,
  sampleRate: number = ANALYSIS_SAMPLE_RATE
): AudioMetrics {
  const frameSize = Math.round((FRAME_MS / 1000) * sampleRate);
  const hop = Math.round((HOP_MS / 1000) * sampleRate);
  const pitchWindow = Math.round((PITCH_WINDOW_MS / 1000) * sampleRate);
  const durationSec = samples.length / sampleRate;

  const db: number[] = [];
  for (let start = 0; start + frameSize <= samples.length; start += hop) {
    let sum = 0;
    for (let i = 0; i < frameSize; i++) {
      const v = samples[start + i];
      sum += v * v;
    }
    db.push(20 * Math.log10(Math.sqrt(sum / frameSize) + 1e-10));
  }

  if (db.length === 0) {
    return {
      durationSec,
      speechSec: 0,
      pauses: [],
      longestPauseSec: 0,
      pauseRatio: 0,
      loudness: { meanDb: -100, variationDb: 0, noiseFloorDb: -100 },
      pitch: null,
      timeline: []
    };
  }

  const sortedDb = [...db].sort((a, b) => a - b);
  const noiseFloorDb = percentile(sortedDb, 5);
  const peakDb = percentile(sortedDb, 95);

  // Relative to the loud end, not to the quiet end. Deriving the threshold
  // from the noise floor fails in both directions: a take with no silence at
  // all has its floor *at* speech level and everything is classified as
  // silence, and a genuinely quiet passage sits close enough to the floor to
  // be cut out - which would erase the very dynamics we want to measure.
  // Close-mic speech stays within about 25 dB of its own peak; room noise
  // does not.
  const threshold = Math.max(peakDb - 25, -60);
  const isSpeech = db.map((value) => value > threshold);

  // Leading and trailing silence is dead air, not a pause in the delivery.
  let first = isSpeech.indexOf(true);
  let last = isSpeech.lastIndexOf(true);
  if (first === -1) {
    first = 0;
    last = -1;
  }

  const pauses: Pause[] = [];
  let runStart = -1;
  for (let i = first; i <= last; i++) {
    if (!isSpeech[i]) {
      if (runStart === -1) runStart = i;
    } else if (runStart !== -1) {
      const durationSecRun = ((i - runStart) * hop) / sampleRate;
      if (durationSecRun * 1000 >= MIN_PAUSE_MS) {
        pauses.push({ startSec: (runStart * hop) / sampleRate, durationSec: durationSecRun });
      }
      runStart = -1;
    }
  }

  const speechFrames: number[] = [];
  for (let i = first; i <= last; i++) if (isSpeech[i]) speechFrames.push(i);

  const speechDb = speechFrames.map((i) => db[i]);
  const meanDb = speechDb.length
    ? speechDb.reduce((a, b) => a + b, 0) / speechDb.length
    : -100;
  const variationDb = speechDb.length
    ? Math.sqrt(speechDb.reduce((acc, v) => acc + (v - meanDb) ** 2, 0) / speechDb.length)
    : 0;

  const spanSec = last >= first ? ((last - first + 1) * hop) / sampleRate : 0;
  const pausedSec = pauses.reduce((acc, p) => acc + p.durationSec, 0);

  const f0ByFrame = new Map<number, number>();
  for (let k = 0; k < speechFrames.length; k += PITCH_HOP_FRAMES) {
    const frame = speechFrames[k];
    const start = frame * hop;
    if (start + pitchWindow > samples.length) continue;
    const f0 = estimateF0(samples, start, pitchWindow, sampleRate);
    if (f0 !== null) f0ByFrame.set(frame, f0);
  }

  const f0Values = [...f0ByFrame.values()].sort((a, b) => a - b);
  const attempted = Math.ceil(speechFrames.length / PITCH_HOP_FRAMES);
  const pitch = f0Values.length >= 5
    ? {
        medianHz: percentile(f0Values, 50),
        rangeSemitones:
          12 * Math.log2(Math.max(percentile(f0Values, 90), 1) / Math.max(percentile(f0Values, 10), 1)),
        voicedRatio: attempted > 0 ? f0Values.length / attempted : 0
      }
    : null;

  const step = Math.max(1, Math.ceil(db.length / 200));
  const timeline: AudioMetrics['timeline'] = [];
  for (let i = 0; i < db.length; i += step) {
    timeline.push({
      t: (i * hop) / sampleRate,
      db: db[i],
      f0: f0ByFrame.get(i) ?? null
    });
  }

  return {
    durationSec,
    speechSec: Math.max(0, spanSec - pausedSec),
    pauses,
    longestPauseSec: pauses.reduce((m, p) => Math.max(m, p.durationSec), 0),
    pauseRatio: spanSec > 0 ? pausedSec / spanSec : 0,
    loudness: { meanDb, variationDb, noiseFloorDb },
    pitch,
    timeline
  };
}
