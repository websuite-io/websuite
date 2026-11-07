import type { AudioMetrics } from './audioMetrics';
import { countFillers, fillerBreakdown } from './fillers';

/**
 * Turns the measurements into the delivery rules of the training method:
 * langsam reden · Luft holen · laut · sauber erkannt · kräftige Tonalität,
 * and the filler words that sit between the sentences.
 *
 * The thresholds are orientation values, not science. They are gathered here
 * so they can be adjusted in one place once there is experience with them.
 */

export type Rating = 'good' | 'ok' | 'weak' | 'unknown';

export interface SeriesPoint {
  t: number;
  v: number;
}

/** The course of one rule over the run, for the detail view. */
export interface RuleSeries {
  unit: string;
  /** 'time' plots seconds within a run, 'run' plots consecutive runs. */
  xKind?: 'time' | 'run';
  points: SeriesPoint[];
  /** Shaded band showing where the value should sit. */
  band?: { from: number; to: number };
  /** Spans on the time axis, used for the breathing pauses. */
  spans?: { from: number; to: number }[];
}

export interface RuleResult {
  id: string;
  /** A key for `t()` - translated where it is shown (`DeliveryReport.svelte`). */
  label: string;
  /** The measured value: a key for `t()` with `vars`, or `—`. */
  value: string;
  /** Numbers for `value` and `hint` (`t(key, vars)`). */
  vars?: Record<string, string | number>;
  /** The same value as a number, for storing and plotting the trend. */
  metric?: number;
  rating: Rating;
  /** What the number means, in one short sentence - a key for `t()` with `vars`. */
  hint: string;
  /** Only for `unknown`: why it could not be measured. Typed rather than
   *  inferred from the German hint, which a consumer should not parse. */
  missing?: 'audio' | 'data';
  series?: RuleSeries;
}

export interface DeliveryInput {
  audio: AudioMetrics | null;
  /** Wall-clock length of the run, also available without a recording. */
  durationSec: number;
  /** Words matched exactly against the script. */
  exactWords: number;
  /** Words that only matched approximately - close, but not cleanly spoken. */
  approximateWords: number;
  /** Recognised words that matched nothing in the script. */
  unmatchedWords: number;
  /**
   * Those same words, as they were heard. The tracker discards them; most of
   * them are filler, which is worth a rule of its own.
   */
  ignoredWords?: string[];
  /** When the cursor reached which word, in seconds from the start. */
  wordTimings?: { t: number; cursor: number }[];
  /** Per-word outcome, indexed like the script. */
  statuses?: string[];
}

/** Rolling window for the over-time curves, in seconds. */
const WINDOW_SEC = 20;
/** More points than the chart is wide is noise, not detail. */
const MAX_POINTS = 150;

function downsample(points: SeriesPoint[]): SeriesPoint[] {
  if (points.length <= MAX_POINTS) return points;
  const step = points.length / MAX_POINTS;
  const out: SeriesPoint[] = [];
  for (let i = 0; i < MAX_POINTS; i++) out.push(points[Math.floor(i * step)]);
  out.push(points[points.length - 1]);
  return out;
}

/**
 * Walks both ends of the sliding window forward together instead of
 * re-scanning the list for every point, which would be quadratic on a long
 * run.
 */
function slidingWindow(
  timings: { t: number; cursor: number }[],
  compute: (from: { t: number; cursor: number }, to: { t: number; cursor: number }) => number | null
): SeriesPoint[] {
  const points: SeriesPoint[] = [];
  let start = 0;

  for (let end = 0; end < timings.length; end++) {
    const to = timings[end];
    if (to.t < WINDOW_SEC / 2) continue;
    while (start < end && timings[start].t < to.t - WINDOW_SEC) start++;

    const from = timings[start];
    if (to.t - from.t < 5) continue;

    const value = compute(from, to);
    if (value !== null && Number.isFinite(value)) points.push({ t: to.t, v: value });
  }

  return points;
}

/**
 * Words per minute in a sliding window. A single number for the whole run
 * hides that most people start calmly and then accelerate.
 */
function paceSeries(timings: { t: number; cursor: number }[], band: [number, number]): RuleSeries | undefined {
  if (timings.length < 4) return undefined;

  const points = downsample(
    slidingWindow(timings, (from, to) => ((to.cursor - from.cursor) / (to.t - from.t)) * 60)
  );

  return points.length >= 2
    ? { unit: 'scripts.rules.unit.wpm', xKind: 'time', points, band: { from: band[0], to: band[1] } }
    : undefined;
}

/** Share of cleanly matched words in a sliding window. */
function claritySeries(
  timings: { t: number; cursor: number }[],
  statuses: string[]
): RuleSeries | undefined {
  if (timings.length < 4 || statuses.length === 0) return undefined;

  const points = downsample(
    slidingWindow(timings, (from, to) => {
      const slice = statuses.slice(from.cursor, to.cursor);
      if (slice.length < 5) return null;
      return (slice.filter((x) => x === 'correct').length / slice.length) * 100;
    })
  );

  return points.length >= 2 ? { unit: '% sauber', xKind: 'time', points } : undefined;
}

const THRESHOLDS = {
  /** Words per minute. The method asks for slow, so the band sits low. */
  paceGood: [95, 140],
  paceOk: [85, 165],
  /** Breathing pauses per minute of speech. */
  pausesPerMinGood: 6,
  pausesPerMinOk: 3,
  /** Mean level of the speech frames, dBFS. */
  loudGood: -22,
  loudOk: -30,
  /** Share of cleanly recognised words. */
  clarityGood: 0.85,
  clarityOk: 0.7,
  /** Filler words per minute. Below one is barely noticeable. */
  fillersPerMinGood: 1,
  fillersPerMinOk: 3,
  /** Pitch span between the 10th and 90th percentile, in semitones. */
  toneGood: 5,
  toneOk: 3
} as const;

function band(value: number, good: number, ok: number): Rating {
  if (value >= good) return 'good';
  if (value >= ok) return 'ok';
  return 'weak';
}

export function evaluateDelivery(input: DeliveryInput): RuleResult[] {
  const { audio, durationSec } = input;
  const timings = input.wordTimings ?? [];
  const spokenWords = input.exactWords + input.approximateWords;
  const rules: RuleResult[] = [];

  // 1 - Langsam reden
  if (spokenWords > 0 && durationSec > 5) {
    const wpm = Math.round(spokenWords / (durationSec / 60));
    const [goodLow, goodHigh] = THRESHOLDS.paceGood;
    const [okLow, okHigh] = THRESHOLDS.paceOk;
    rules.push({
      id: 'pace',
      label: 'scripts.rules.pace',
      value: 'scripts.rules.pace.value',
      vars: { wpm },
      metric: wpm,
      rating:
        wpm >= goodLow && wpm <= goodHigh ? 'good' : wpm >= okLow && wpm <= okHigh ? 'ok' : 'weak',
      hint: wpm > goodHigh ? 'scripts.rules.pace.fast' : wpm < goodLow ? 'scripts.rules.pace.slow' : 'scripts.rules.pace.good',
      series: paceSeries(timings, [goodLow, goodHigh])
    });
  } else {
    rules.push({ id: 'pace', label: 'scripts.rules.pace', value: '—', rating: 'unknown', hint: 'scripts.rules.tooLittleSpoken', missing: 'data' });
  }

  // 2 - Luft holen
  if (audio && audio.speechSec > 10) {
    const perMinute = audio.pauses.length / (audio.speechSec / 60);
    rules.push({
      id: 'breath',
      label: 'scripts.rules.breath',
      value: 'scripts.rules.breath.value',
      vars: { count: audio.pauses.length, perMinute: perMinute.toFixed(1) },
      metric: perMinute,
      rating: band(perMinute, THRESHOLDS.pausesPerMinGood, THRESHOLDS.pausesPerMinOk),
      hint:
        perMinute < THRESHOLDS.pausesPerMinOk
          ? 'scripts.rules.breath.few'
          : 'scripts.rules.breath.good',
      series: {
        unit: 'dB',
        points: audio.timeline.map((p) => ({ t: p.t, v: p.db })),
        spans: audio.pauses.map((p) => ({ from: p.startSec, to: p.startSec + p.durationSec }))
      }
    });
  } else {
    rules.push({
      id: 'breath',
      label: 'scripts.rules.breath',
      value: '—',
      rating: 'unknown',
      hint: 'scripts.rules.noRecording',
      missing: audio ? 'data' : 'audio'
    });
  }

  // 3 - Laut
  if (audio && audio.speechSec > 2) {
    rules.push({
      id: 'volume',
      label: 'scripts.rules.volume',
      value: 'scripts.rules.volume.value',
      vars: { db: audio.loudness.meanDb.toFixed(0) },
      metric: audio.loudness.meanDb,
      rating: band(audio.loudness.meanDb, THRESHOLDS.loudGood, THRESHOLDS.loudOk),
      hint:
        audio.loudness.meanDb < THRESHOLDS.loudOk
          ? 'scripts.rules.volume.quiet'
          : 'scripts.rules.volume.good',
      series: {
        unit: 'dB',
        points: audio.timeline.map((p) => ({ t: p.t, v: p.db })),
        band: { from: THRESHOLDS.loudGood, to: 0 }
      }
    });
  } else {
    rules.push({
      id: 'volume',
      label: 'scripts.rules.volume',
      value: '—',
      rating: 'unknown',
      hint: 'scripts.rules.noRecording',
      missing: audio ? 'data' : 'audio'
    });
  }

  // 4 - Deutlich
  const recognised = spokenWords + input.unmatchedWords;
  if (recognised >= 10) {
    const clarity = input.exactWords / recognised;
    rules.push({
      id: 'clarity',
      // Not "deutlich": what this counts is how much of the speech the
      // recogniser could place in the script. That correlates with clear
      // articulation, but it is not the same thing, and a label that claims
      // otherwise sends people optimising for the microphone.
      label: 'scripts.rules.clarity',
      value: 'scripts.rules.clarity.value',
      vars: { percent: Math.round(clarity * 100) },
      metric: clarity * 100,
      rating: band(clarity, THRESHOLDS.clarityGood, THRESHOLDS.clarityOk),
      hint:
        clarity < THRESHOLDS.clarityOk
          ? 'scripts.rules.clarity.weak'
          : 'scripts.rules.clarity.good',
      series: claritySeries(timings, input.statuses ?? [])
    });
  } else {
    rules.push({ id: 'clarity', label: 'scripts.rules.clarity', value: '—', rating: 'unknown', hint: 'scripts.rules.tooLittleRecognised', missing: 'data' });
  }

  // 5 - Kräftige Tonalität
  if (audio?.pitch) {
    const semitones = audio.pitch.rangeSemitones;
    rules.push({
      id: 'tone',
      label: 'scripts.rules.tone',
      value: 'scripts.rules.tone.value',
      vars: { semitones: semitones.toFixed(1) },
      metric: semitones,
      rating: band(semitones, THRESHOLDS.toneGood, THRESHOLDS.toneOk),
      hint:
        semitones < THRESHOLDS.toneOk
          ? 'scripts.rules.tone.flat'
          : 'scripts.rules.tone.good',
      series: {
        unit: 'Hz',
        points: audio.timeline
          .filter((p): p is { t: number; db: number; f0: number } => p.f0 !== null)
          .map((p) => ({ t: p.t, v: p.f0 }))
      }
    });
  } else {
    rules.push({
      id: 'tone',
      label: 'scripts.rules.tone',
      value: '—',
      rating: 'unknown',
      hint: 'scripts.rules.noRecording',
      missing: audio ? 'data' : 'audio'
    });
  }

  // 6 - Füllwörter
  const heard = input.ignoredWords ?? [];
  if (durationSec > 20 && spokenWords > 0) {
    const fillers = countFillers(heard);
    const perMinute = fillers / (durationSec / 60);
    const worst = fillerBreakdown(heard)[0];

    rules.push({
      id: 'fillers',
      label: 'scripts.rules.fillers',
      value: 'scripts.rules.fillers.value',
      vars: { count: fillers, perMinute: perMinute.toFixed(1), word: worst?.word ?? '' },
      metric: perMinute,
      // The only rule where less is better, so the usual band is inverted.
      rating:
        perMinute <= THRESHOLDS.fillersPerMinGood
          ? 'good'
          : perMinute <= THRESHOLDS.fillersPerMinOk
            ? 'ok'
            : 'weak',
      hint:
        fillers === 0
          ? 'scripts.rules.fillers.none'
          : worst
            ? 'scripts.rules.fillers.worst'
            : 'scripts.rules.fillers.some'
    });
  } else {
    rules.push({
      id: 'fillers',
      label: 'scripts.rules.fillers',
      value: '—',
      rating: 'unknown',
      hint: 'scripts.rules.tooShort',
      missing: 'data'
    });
  }

  return rules;
}

/** How many of the rated rules came out well - the ATTITUDE roll-up. */
export function summarizeDelivery(rules: RuleResult[]): { good: number; rated: number } {
  const rated = rules.filter((r) => r.rating !== 'unknown');
  return { good: rated.filter((r) => r.rating === 'good').length, rated: rated.length };
}
