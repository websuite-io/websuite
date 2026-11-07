import { db } from '#core/api/db.ts';
import type { RecordingKind } from '#modules/scripts/frontend/types.ts';

interface Target {
  bucket: string;
  table: string;
  /** practice_attempts.mode */
  mode: number;
  fallbackMimeType: string;
}

const TARGETS: Record<RecordingKind, Target> = {
  audio: {
    bucket: 'audio-recordings',
    table: 'audio_recordings',
    mode: 4,
    fallbackMimeType: 'audio/webm'
  },
  video: {
    bucket: 'video-recordings',
    table: 'video_recordings',
    mode: 5,
    fallbackMimeType: 'video/webm'
  }
};

export function recordingBucket(kind: RecordingKind): string {
  return TARGETS[kind].bucket;
}

export function recordingTable(kind: RecordingKind): string {
  return TARGETS[kind].table;
}

function fileExtensionFor(mimeType: string): string {
  if (mimeType.includes('webm')) return 'webm';
  if (mimeType.includes('ogg')) return 'ogg';
  return 'mp4';
}

export interface SaveRecordingInput {
  kind: RecordingKind;
  blob: Blob;
  durationMs: number;
  userId: string;
  scriptId: string;
  sectionId: string;
}

export interface SaveRecordingResult {
  ok: boolean;
  /** A message ready to show the user. */
  error?: string;
}

/**
 * Uploads a practice recording and writes its metadata, rolling back whatever
 * already succeeded if a later step fails - a stored object with no row
 * pointing at it would be invisible and impossible to clean up from the UI.
 *
 * Used by the audio practice page.
 */
export async function saveRecording(input: SaveRecordingInput): Promise<SaveRecordingResult> {
  const { kind, blob, durationMs, userId, scriptId, sectionId } = input;
  const target = TARGETS[kind];

  // MediaRecorder meldet einen Typ mit Parametern wie "audio/webm;codecs=opus";
  // der Server will den nackten Medientyp. `blob.type` ist verlaesslich, weil
  // `mediaRecorder.svelte.ts` den Blob mit `recorder.mimeType` baut.
  const contentType = blob.type.split(';')[0] || target.fallbackMimeType;
  const durationSeconds = Math.round(durationMs / 1000);
  const path = `${userId}/${scriptId}/${Date.now()}.${fileExtensionFor(blob.type)}`;

  /*
   * `sectionId`, `kind` und die Dauer gehen **schon hier** mit.
   *
   * Der Server legt die Zeile bereits in diesem Schritt an, nicht erst im
   * dritten - deshalb muss er den Abschnitt hier kennen. Fehlte er, blieb eine
   * Aufnahme ohne Abschnitt zurueck, die `RecordingsList` nie zeigt, weil sie
   * nach `section_id` filtert. Der dritte Schritt findet dieselbe Zeile ueber
   * `upsert_on="storage_path"` wieder und ergaenzt den Rest.
   */
  const { error: storageError } = await db.storage.from(target.bucket).upload(path, blob, {
    contentType,
    upsert: false,
    sectionId,
    kind,
    durationSeconds
  });

  if (storageError) {
    console.error('[recordingStorage] upload failed:', storageError);
    return { ok: false, error: 'scripts.err.upload' };
  }

  const { data: attempt, error: attemptError } = await db
    .from('practice_attempts')
    .insert({
      user_id: userId,
      section_id: sectionId,
      mode: target.mode,
      error_count: 0,
      typed_text: ''
    })
    .select('id')
    .maybeSingle();

  if (attemptError || !attempt) {
    console.error('[recordingStorage] practice_attempts insert failed:', attemptError);
    await db.storage.from(target.bucket).remove([path]);
    return { ok: false, error: 'scripts.err.attempt' };
  }

  const { error: dbError } = await db.from(target.table).insert({
    user_id: userId,
    section_id: sectionId,
    practice_attempt_id: attempt.id,
    storage_path: path,
    duration: durationSeconds,
    file_size: blob.size,
    mime_type: contentType
  });

  if (dbError) {
    console.error('[recordingStorage] metadata insert failed:', dbError);
    await db.storage.from(target.bucket).remove([path]);
    await db.from('practice_attempts').delete().eq('id', attempt.id);
    return { ok: false, error: 'scripts.err.metadata' };
  }

  return { ok: true };
}
