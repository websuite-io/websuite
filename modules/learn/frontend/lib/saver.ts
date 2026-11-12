/**
 * Automatisch speichern im Editor einer Lektion (`docs/module/learn/roadmap/v0-1/bauplan.md#seiten`).
 *
 * - `DELAY` nach der letzten Änderung, **höchstens ein Speichern gleichzeitig**; was währenddessen kommt, geht danach.
 * - Gleiches wird nicht zweimal geschickt (verglichen als JSON).
 * - Die `revision` hält der Saver: jedes Speichern schickt die zuletzt bestätigte mit. Bei **409** hält er an und
 *   meldet `conflict` - weiter geht es erst mit `keepMine` (mit der Revision des Servers) oder `takeTheirs`.
 * - Bei einem anderen Fehler (400, Netz) meldet er `failed` und behält die lokale Fassung; das nächste `schedule`
 *   versucht es wieder.
 *
 * Ohne Svelte - Vitest prüft es mit einem falschen `send`.
 */

export const DELAY = 1500;

export type SaveState = 'saved' | 'pending' | 'saving' | 'conflict' | 'failed';

export interface Conflict<T> {
  content: T;
  revision: number;
  updated_by_name: string;
}

export interface SaveResult<T> {
  ok: boolean;
  revision?: number;
  conflict?: Conflict<T>;
  error?: string;
}

export class LessonSaver<T> {
  private timer: ReturnType<typeof setTimeout> | undefined;
  private pending: T | null = null;
  private last: string;
  private running: Promise<void> | null = null;
  state: SaveState = 'saved';
  conflict: Conflict<T> | null = null;

  constructor(
    private readonly send: (content: T, revision: number) => Promise<SaveResult<T>>,
    public revision: number,
    initial: T,
    private readonly onchange: (state: SaveState) => void = () => {},
    private readonly delay = DELAY
  ) {
    this.last = JSON.stringify(initial);
  }

  private set(state: SaveState) {
    this.state = state;
    this.onchange(state);
  }

  /** Eine Änderung - gespeichert wird nach `delay`, ohne weitere Änderung. */
  schedule(content: T): void {
    if (this.state === 'conflict') {
      this.pending = content;
      return;
    }
    if (JSON.stringify(content) === this.last && this.pending === null) return;
    this.pending = content;
    this.set('pending');
    clearTimeout(this.timer);
    this.timer = setTimeout(() => void this.flush(), this.delay);
  }

  /** Sofort speichern (vor dem Verlassen der Seite). Wartet auf ein laufendes Speichern. */
  async flush(): Promise<void> {
    clearTimeout(this.timer);
    while (this.running) await this.running;
    if (this.state === 'conflict' || this.pending === null) return;
    const content = this.pending;
    this.pending = null;
    if (JSON.stringify(content) === this.last) {
      this.set('saved');
      return;
    }
    this.running = this.save(content);
    await this.running;
    this.running = null;
    // Was während des Speicherns kam, geht gleich hinterher - nach einem Fehler erst beim nächsten Anlass.
    if (this.pending !== null && this.state === 'pending') await this.flush();
  }

  private async save(content: T): Promise<void> {
    this.set('saving');
    let result: SaveResult<T>;
    try {
      result = await this.send(content, this.revision);
    } catch (error) {
      result = { ok: false, error: error instanceof Error ? error.message : String(error) };
    }
    if (result.ok) {
      this.revision = result.revision ?? this.revision + 1;
      this.last = JSON.stringify(content);
      this.set(this.pending === null ? 'saved' : 'pending');
    } else if (result.conflict) {
      this.conflict = result.conflict;
      this.pending = this.pending ?? content;
      this.set('conflict');
    } else {
      this.pending = this.pending ?? content;
      this.set('failed');
    }
  }

  /** „Meine Fassung behalten“: mit der Revision des Servers erneut speichern - überschreibt bewusst. */
  async keepMine(): Promise<void> {
    if (!this.conflict) return;
    this.revision = this.conflict.revision;
    this.conflict = null;
    this.set('pending');
    await this.flush();
  }

  /** „Neu laden“: die Fassung des Servers übernehmen, die lokale verwerfen. Gibt sie zurück. */
  takeTheirs(): T | null {
    if (!this.conflict) return null;
    const theirs = this.conflict.content;
    this.revision = this.conflict.revision;
    this.last = JSON.stringify(theirs);
    this.conflict = null;
    this.pending = null;
    this.set('saved');
    return theirs;
  }

  get dirty(): boolean {
    return this.pending !== null || this.state === 'saving';
  }

  cancel(): void {
    clearTimeout(this.timer);
  }
}
