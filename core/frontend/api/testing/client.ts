import { readAll, readOne, put, remove, type StoreName } from './idb';

/**
 * Die Datenschicht als Test-Doppel - **nur für Tests**, nicht für die App.
 *
 * Das war einmal der Browser-Modus: die ganze App lief wahlweise gegen
 * IndexedDB statt gegen Django, umgeschaltet über eine Umgebungsvariable.
 * Dieser Modus ist weg, der Client nicht - weil er dieselbe Scheibe der
 * Abfragesprache spricht wie `core/frontend/api/restClient.ts` (`.from().select().eq()
 * .order().maybeSingle()` und eine Handvoll mehr) und damit das einzige
 * Doppel ist, gegen das sich `modules/scripts/frontend/lib/scriptVersions.ts` vollständig prüfen
 * lässt.
 *
 * Warum das die Mühe wert ist, steht in `modules/scripts/frontend/lib/scriptVersions.test.ts`: geht
 * die Zuordnung alt ↔ neu beim Versionsimport schief, bekommt jeder Abschnitt
 * eine neue id und wochenlanges Üben ist stillschweigend weg. Ein Fehler, der
 * nicht auffällt - gegen den hilft nur ein echter Durchlauf.
 *
 * Er ist bewusst **nicht** neu geschrieben worden, als der Browser-Modus
 * fiel: eine frisch gebaute Attrappe hätte genau in dem Test geraten, der
 * nichts raten darf. Sein eigener Test liegt daneben.
 *
 * Was er nicht ist: ein Postgres-Ersatz. Er filtert im Speicher, kennt keine
 * Joins, keine Transaktionen und keine Bedingungen.
 */

type Row = Record<string, unknown>;
type Result<T> = { data: T; error: { message: string } | null; count?: number };

/**
 * Rows come back untyped, exactly as the Supabase client does without
 * generated database types. Typing them as `Row` instead would make every
 * existing call site fail to compile for no gain in safety.
 */
// eslint-disable-next-line @typescript-eslint/no-explicit-any
type Loose = any;

/** Der eine Benutzer im Test. Es gibt niemanden zu unterscheiden. */
export const FAKE_USER_ID = 'local-user';

function uuid(): string {
  return crypto.randomUUID();
}

/**
 * Copies a value into plain objects and arrays before it is stored.
 *
 * Svelte 5 wraps `$state` objects and arrays in a Proxy, and IndexedDB stores
 * values with the structured clone algorithm, which refuses a Proxy outright
 * ("could not be cloned"). Anything reactive - a tags array, a metrics object -
 * would otherwise fail to save with a message that points nowhere near the
 * cause. Blobs and Dates are handed through untouched; they clone fine.
 */
function toPlain<T>(value: T): T {
  if (value === null || typeof value !== 'object') return value;
  if (value instanceof Blob || value instanceof Date || value instanceof ArrayBuffer) return value;
  if (Array.isArray(value)) return value.map(toPlain) as unknown as T;

  const out: Record<string, unknown> = {};
  for (const [key, item] of Object.entries(value as Record<string, unknown>)) {
    out[key] = toPlain(item);
  }
  return out as T;
}

/** Zahlen als Zahlen, alles andere als Text - so vergleicht auch der Server ISO-Zeiten. */
function compare(a: unknown, b: unknown): number {
  if (typeof a === 'number') return a - Number(b);
  const x = String(a ?? '');
  const y = String(b ?? '');
  return x < y ? -1 : x > y ? 1 : 0;
}

function matches(row: Row, filters: Filter[]): boolean {
  return filters.every((filter) => {
    const value = row[filter.column];
    switch (filter.op) {
      case 'eq':
        return value === filter.value;
      case 'neq':
        return value !== filter.value;
      case 'in':
        return (filter.value as unknown[]).includes(value);
      case 'gte':
        return compare(value, filter.value) >= 0;
      case 'lte':
        return compare(value, filter.value) <= 0;
      case 'gt':
        return compare(value, filter.value) > 0;
      case 'lt':
        return compare(value, filter.value) < 0;
      case 'ilike':
        return String(value ?? '').toLowerCase().includes(String(filter.value).toLowerCase());
      case 'contains':
        return Array.isArray(value) && (filter.value as unknown[]).every((v) => value.includes(v));
      default:
        return true;
    }
  });
}

interface Filter {
  op: 'eq' | 'neq' | 'in' | 'gte' | 'lte' | 'gt' | 'lt' | 'ilike' | 'contains';
  column: string;
  value: unknown;
}

class Query implements PromiseLike<Result<Loose[]>> {
  private filters: Filter[] = [];
  private sort: { column: string; ascending: boolean } | null = null;
  private max: number | null = null;
  private skip = 0;
  private text = '';
  private headOnly = false;
  private wantCount = false;

  private action: { kind: 'select' } | { kind: 'insert'; rows: Row[] } |
    { kind: 'update'; patch: Row } | { kind: 'delete' } | { kind: 'upsert'; rows: Row[] } =
    { kind: 'select' };

  constructor(private store: StoreName) {}

  select(_columns?: string, options?: { count?: string; head?: boolean }) {
    if (options?.head) this.headOnly = true;
    if (options?.count) this.wantCount = true;
    // `.select()` after insert/update only asks for the rows back, which this
    // implementation returns anyway.
    if (this.action.kind === 'select') this.action = { kind: 'select' };
    return this;
  }

  insert(rows: Row | Row[]) {
    this.action = { kind: 'insert', rows: Array.isArray(rows) ? rows : [rows] };
    return this;
  }

  upsert(rows: Row | Row[]) {
    this.action = { kind: 'upsert', rows: Array.isArray(rows) ? rows : [rows] };
    return this;
  }

  update(patch: Row) {
    this.action = { kind: 'update', patch };
    return this;
  }

  delete() {
    this.action = { kind: 'delete' };
    return this;
  }

  eq(column: string, value: unknown) { this.filters.push({ op: 'eq', column, value }); return this; }
  neq(column: string, value: unknown) { this.filters.push({ op: 'neq', column, value }); return this; }
  in(column: string, value: unknown[]) { this.filters.push({ op: 'in', column, value }); return this; }
  gte(column: string, value: unknown) { this.filters.push({ op: 'gte', column, value }); return this; }
  lte(column: string, value: unknown) { this.filters.push({ op: 'lte', column, value }); return this; }
  gt(column: string, value: unknown) { this.filters.push({ op: 'gt', column, value }); return this; }
  lt(column: string, value: unknown) { this.filters.push({ op: 'lt', column, value }); return this; }
  ilike(column: string, value: string) { this.filters.push({ op: 'ilike', column, value }); return this; }
  /** Das Doppel kennt die Suchspalten nicht und sucht deshalb in jedem Textfeld. */
  search(text: string) { this.text = text.trim().toLowerCase(); return this; }
  contains(column: string, value: unknown[]) { this.filters.push({ op: 'contains', column, value }); return this; }

  order(column: string, options?: { ascending?: boolean }) {
    this.sort = { column, ascending: options?.ascending !== false };
    return this;
  }

  limit(n: number) { this.max = n; return this; }

  range(from: number, to: number) {
    this.skip = Math.max(0, from);
    this.max = Math.max(0, to - from + 1);
    return this;
  }

  async single(): Promise<Result<Loose>> {
    const { data, error } = await this.run();
    if (error) return { data: null, error };
    if (data.length !== 1) return { data: null, error: { message: 'Kein eindeutiger Treffer' } };
    return { data: data[0], error: null };
  }

  async maybeSingle(): Promise<Result<Loose>> {
    const { data, error } = await this.run();
    if (error) return { data: null, error };
    return { data: data[0] ?? null, error: null };
  }

  then<R1 = Result<Loose[]>, R2 = never>(
    onfulfilled?: ((value: Result<Loose[]>) => R1 | PromiseLike<R1>) | null,
    onrejected?: ((reason: unknown) => R2 | PromiseLike<R2>) | null
  ): PromiseLike<R1 | R2> {
    return this.run().then(onfulfilled, onrejected);
  }

  private async run(): Promise<Result<Loose[]>> {
    try {
      const all = await readAll<Row>(this.store);

      if (this.action.kind === 'insert' || this.action.kind === 'upsert') {
        const stamped = this.action.rows.map((row) =>
          toPlain({
            id: (row.id as string) ?? uuid(),
            created_at: new Date().toISOString(),
            ...row
          })
        );
        for (const row of stamped) await put(this.store, row);
        return { data: stamped, error: null };
      }

      const hit = all.filter(
        (row) =>
          matches(row, this.filters) &&
          (!this.text ||
            Object.values(row).some(
              (value) => typeof value === 'string' && value.toLowerCase().includes(this.text)
            ))
      );

      if (this.action.kind === 'update') {
        const patched = hit.map((row) =>
          toPlain({ ...row, ...(this.action as { patch: Row }).patch })
        );
        for (const row of patched) await put(this.store, row);
        return { data: patched, error: null };
      }

      if (this.action.kind === 'delete') {
        for (const row of hit) await remove(this.store, row.id as string);
        return { data: hit, error: null };
      }

      let rows = hit;
      if (this.sort) {
        const { column, ascending } = this.sort;
        rows = [...rows].sort((a, b) => {
          const x = a[column] as never;
          const y = b[column] as never;
          if (x === y) return 0;
          return (x < y ? -1 : 1) * (ascending ? 1 : -1);
        });
      }
      const count = rows.length;
      rows = rows.slice(this.skip, this.max !== null ? this.skip + this.max : undefined);

      return { data: this.headOnly ? [] : rows, error: null, ...(this.wantCount ? { count } : {}) };
    } catch (err) {
      console.error('[localClient]', this.store, err);
      return { data: [], error: { message: (err as Error).message } };
    }
  }
}

/** Recordings live as blobs in the same database; "paths" are their keys. */
const files = {
  from(_bucket: string) {
    return {
      async upload(path: string, blob: Blob, _options?: unknown) {
        // The blob itself clones fine; only the wrapper is built here.
        await put('files', { id: path, blob });
        return { data: { path }, error: null };
      },
      async remove(paths: string[]) {
        for (const path of paths) await remove('files', path);
        return { data: null, error: null };
      },
      async createSignedUrls(paths: string[], _expiresIn: number) {
        const rows = await Promise.all(
          paths.map(async (path) => {
            const file = await readOne<{ blob: Blob }>('files', path);
            return file
              ? { path, signedUrl: URL.createObjectURL(file.blob), error: null }
              : { path, signedUrl: '', error: 'nicht gefunden' };
          })
        );
        return { data: rows, error: null };
      },
      async createSignedUrl(path: string, expiresIn: number) {
        const [row] = (await files.from('').createSignedUrls([path], expiresIn)).data;
        return { data: row?.signedUrl ? { signedUrl: row.signedUrl } : null, error: null };
      }
    };
  }
};

/** Ein Konto, keine Anmeldung - die Tests brauchen jemanden, dem Zeilen gehören. */
const FAKE_USER = {
  id: FAKE_USER_ID,
  email: 'lokal',
  app_metadata: {},
  user_metadata: {},
  aud: 'local',
  created_at: new Date(0).toISOString()
};

type AuthResult = { data: Loose; error: { message: string } | null };

const auth = {
  async getUser(): Promise<AuthResult> {
    return { data: { user: FAKE_USER }, error: null };
  },
  async getSession(): Promise<AuthResult> {
    return { data: { session: { user: FAKE_USER, access_token: 'local' } }, error: null };
  },
  onAuthStateChange(callback: (event: string, session: Loose) => void) {
    // Fired once so listeners settle, then never again - nothing can change.
    queueMicrotask(() => callback('SIGNED_IN', { user: FAKE_USER }));
    return { data: { subscription: { unsubscribe() {} } } };
  },
  // The credentials are accepted and ignored: there is one local account and
  // nothing to authenticate against.
  async signInWithPassword(_credentials?: Loose): Promise<AuthResult> {
    return { data: { user: FAKE_USER, session: { user: FAKE_USER } }, error: null };
  },
  async signUp(_credentials?: Loose): Promise<AuthResult> {
    return { data: { user: FAKE_USER, session: { user: FAKE_USER } }, error: null };
  },
  async signOut(): Promise<{ error: { message: string } | null }> {
    return { error: null };
  }
};

export const fakeDb = {
  from: (table: string) => new Query(table as StoreName),
  storage: files,
  auth
};
