/**
 * Was die Oberfläche der Gespräche rechnet, ohne `$state` - damit es unter `environment: 'node'`
 * prüfbar bleibt (`logic.test.ts`).
 */

/** Ein Stück Text, markiert, wenn es die Suche trifft - gezeichnet mit `<mark>`, nie als HTML. */
export interface Segment {
  text: string;
  hit: boolean;
}

/** Den Text in Stücke teilen, Treffer ohne Rücksicht auf Gross- und Kleinschreibung. */
export function highlight(text: string, query: string): Segment[] {
  const needle = query.trim().toLowerCase();
  if (!needle || !text) return text ? [{ text, hit: false }] : [];
  const lower = text.toLowerCase();
  const out: Segment[] = [];
  let at = 0;
  while (at < text.length) {
    const found = lower.indexOf(needle, at);
    if (found < 0) {
      out.push({ text: text.slice(at), hit: false });
      break;
    }
    if (found > at) out.push({ text: text.slice(at, found), hit: false });
    out.push({ text: text.slice(found, found + needle.length), hit: true });
    at = found + needle.length;
  }
  return out;
}

export function countHits(text: string, query: string): number {
  return highlight(text, query).filter((s) => s.hit).length;
}

/** Die Farbe einer Art als Klasse - nur Tokens (`chart-1` … `chart-5`). */
const TONES = ['bg-chart-1', 'bg-chart-2', 'bg-chart-3', 'bg-chart-4', 'bg-chart-5'] as const;
export function toneClass(tone: number | undefined): string {
  const index = Math.min(5, Math.max(1, Math.round(tone ?? 1))) - 1;
  return TONES[index];
}

export function sizeLabel(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${Math.round(bytes / 1024)} KB`;
  if (bytes < 1024 * 1024 * 1024) return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  return `${(bytes / (1024 * 1024 * 1024)).toFixed(2)} GB`;
}

/** `2026-10-28T10:00` für `<input type="datetime-local">` - in der Ortszeit des Browsers. */
export function toLocalInput(iso: string | Date): string {
  const date = typeof iso === 'string' ? new Date(iso) : iso;
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

/** Zurück aus dem Feld: ISO 8601 mit Zeitzone, damit der Server die Ortszeit nicht raten muss. */
export function fromLocalInput(value: string): string {
  if (!value) return '';
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? '' : date.toISOString();
}

/** Welche Dateien die Auswahl nimmt - wie `files.ALLOWED` am Server; geprüft wird dort. */
export const ACCEPT = '.txt,.vtt,.srt,.md,.docx,.pdf,.mp4,.webm,.m4a,.mp3';

export function fileFamily(name: string): 'transcript' | 'video' | 'audio' | null {
  const ext = name.slice(name.lastIndexOf('.')).toLowerCase();
  if (['.txt', '.vtt', '.srt', '.md', '.docx', '.pdf'].includes(ext)) return 'transcript';
  if (['.mp4', '.webm'].includes(ext)) return 'video';
  if (['.m4a', '.mp3'].includes(ext)) return 'audio';
  return null;
}

/** Dateien, die vorab nicht gehen: falsche Endung, leer oder grösser als die Grenze. */
export function rejected(files: File[], maxMb: number): { file: File; reason: 'type' | 'size' | 'empty' }[] {
  const out: { file: File; reason: 'type' | 'size' | 'empty' }[] = [];
  for (const file of files) {
    if (!fileFamily(file.name)) out.push({ file, reason: 'type' });
    else if (file.size === 0) out.push({ file, reason: 'empty' });
    else if (file.size > maxMb * 1024 * 1024) out.push({ file, reason: 'size' });
  }
  return out;
}

/** Zeitraum für die Liste: „30 Tage“ usw. als `from` (JJJJ-MM-TT), leer für alles. */
export function rangeStart(days: number | null, now = new Date()): string {
  if (!days) return '';
  const start = new Date(now.getTime() - days * 24 * 60 * 60 * 1000);
  return toLocalInput(start).slice(0, 10);
}
