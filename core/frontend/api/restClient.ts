/**
 * Die Datenschicht: derselbe Abfrage-Dialekt, aber gegen Django.
 *
 * Herausgegeben wird sie über `core/frontend/api/db.ts`, und die siebenundzwanzig Dateien,
 * die lesen oder schreiben, gehen alle dort durch - das ist der Grund, warum
 * der Umzug weg vom Browser-Speicher überhaupt bezahlbar war.
 *
 * Das Format auf der Leitung ist der Ausschnitt aus PostgREST, den der Builder
 * ohnehin nahelegt - `?id=eq.x`, `?section_id=in.(a,b)`,
 * `?order=section_order.asc`. Nichts davon musste erfunden werden; der Zustand
 * der Abfrage wird serialisiert statt im Speicher ausgeführt. Was er bedient,
 * melden die Module an - etwa in `modules/scripts/backend/tables.py`.
 *
 * Für Listen, die nicht mehr ganz geladen werden (die Leads im CRM): `search()`
 * sucht über die Suchspalten der Tabelle, `range(from, to)` blättert, und
 * `select('*', { count: 'exact' })` liefert die Gesamtzahl ohne Blättern als
 * `count` - der Server schickt sie im Kopf `X-Total-Count`.
 */

import { csrfToken } from './csrf';
import { apiFetch, apiText, failureMessage, readJson } from './http';

type Row = Record<string, unknown>;
type Result<T> = { data: T; error: { message: string } | null; count?: number };

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type Loose = any;

const BASE = '/api';

/**
 * Svelte 5 wraps `$state` objects in a Proxy. `JSON.stringify` copes, but
 * Blobs and Dates inside one do not survive it, and the local client had to
 * unwrap for the same reason - so the two behave alike.
 */
function toPlain<T>(value: T): T {
  if (value === null || typeof value !== 'object') return value;
  if (value instanceof Date) return value.toISOString() as unknown as T;
  if (Array.isArray(value)) return value.map(toPlain) as unknown as T;

  const out: Record<string, unknown> = {};
  for (const [key, item] of Object.entries(value as Record<string, unknown>)) {
    out[key] = toPlain(item);
  }
  return out as T;
}

async function request(
  method: string,
  path: string,
  body?: unknown
): Promise<{ ok: boolean; data: Loose; message: string; total?: number }> {
  try {
    const response = await apiFetch(`${BASE}${path}`, {
      method,
      headers: {
        'Content-Type': 'application/json',
        ...(method === 'GET' ? {} : { 'X-CSRFToken': csrfToken() })
      },
      body: body === undefined ? undefined : JSON.stringify(toPlain(body))
    });

    const parsed = await readJson<Loose>(response);

    if (!response.ok) {
      return { ok: false, data: null, message: failureMessage(response, parsed) };
    }
    const total = response.headers?.get?.('X-Total-Count');
    return { ok: true, data: parsed, message: '', ...(total != null ? { total: Number(total) } : {}) };
  } catch (error) {
    // A dead network must look like any other failure, because every call
    // site checks `error` and none of them catches.
    return { ok: false, data: null, message: (error as Error).message };
  }
}

type Filter = { op: string; column: string; value: unknown };

function encode(value: unknown): string {
  if (value === null || value === undefined) return 'null';
  return String(value);
}

class Query implements PromiseLike<Result<Loose[]>> {
  private filters: Filter[] = [];
  private sort: { column: string; ascending: boolean } | null = null;
  private max: number | null = null;
  private skip = 0;
  private text = '';
  private headOnly = false;
  private wantCount = false;

  private action:
    | { kind: 'select' }
    | { kind: 'insert'; rows: Row[] }
    | { kind: 'update'; patch: Row }
    | { kind: 'delete' } = { kind: 'select' };

  constructor(private table: string) {}

  select(_columns?: string, options?: { count?: string; head?: boolean }) {
    if (options?.head) this.headOnly = true;
    if (options?.count) this.wantCount = true;
    return this;
  }

  insert(rows: Row | Row[]) {
    this.action = { kind: 'insert', rows: Array.isArray(rows) ? rows : [rows] };
    return this;
  }

  upsert(rows: Row | Row[]) {
    // Nothing in the app calls this; kept so the two clients stay swappable.
    this.action = { kind: 'insert', rows: Array.isArray(rows) ? rows : [rows] };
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
  /** Teilstring, ohne Groß/Klein - **kein** Muster mit `%`. */
  ilike(column: string, value: string) { this.filters.push({ op: 'ilike', column, value }); return this; }
  /** Volltext über die Suchspalten, die das Modul für diese Tabelle angemeldet hat. */
  search(text: string) { this.text = text.trim(); return this; }
  contains(column: string, value: unknown[]) { this.filters.push({ op: 'contains', column, value }); return this; }

  order(column: string, options?: { ascending?: boolean }) {
    this.sort = { column, ascending: options?.ascending !== false };
    return this;
  }

  limit(n: number) { this.max = n; return this; }

  /** Zeilen `from` bis `to`, beide eingeschlossen, ab 0 gezählt. */
  range(from: number, to: number) {
    this.skip = Math.max(0, from);
    this.max = Math.max(0, to - from + 1);
    return this;
  }

  async single(): Promise<Result<Loose>> {
    const { data, error } = await this.run();
    if (error) return { data: null, error };
    if (data.length !== 1) return { data: null, error: { message: apiText('ui.api.notUnique') } };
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

  /** The builder state as a query string, which is all the server needs. */
  /** Öffentlich nur für den Test: was auf der Leitung landet. */
  queryString(includeShaping: boolean): string {
    const params = new URLSearchParams();

    for (const filter of this.filters) {
      if (filter.op === 'in') {
        const items = (filter.value as unknown[]).map(encode).join(',');
        params.append(filter.column, `in.(${items})`);
      } else {
        params.append(filter.column, `${filter.op}.${encode(filter.value)}`);
      }
    }

    if (includeShaping) {
      if (this.text) params.append('q', this.text);
      if (this.sort) {
        params.append('order', `${this.sort.column}.${this.sort.ascending ? 'asc' : 'desc'}`);
      }
      if (this.skip) params.append('offset', String(this.skip));
      if (this.max !== null) params.append('limit', String(this.max));
      if (this.wantCount) params.append('count', 'exact');
    }

    const query = params.toString();
    return query ? `?${query}` : '';
  }

  private async run(): Promise<Result<Loose[]>> {
    const path = `/db/${this.table}`;

    if (this.action.kind === 'insert') {
      const result = await request('POST', path, this.action.rows);
      return result.ok
        ? { data: result.data ?? [], error: null }
        : { data: [], error: { message: result.message } };
    }

    if (this.action.kind === 'update') {
      const result = await request('PATCH', `${path}${this.queryString(false)}`, this.action.patch);
      return result.ok
        ? { data: result.data ?? [], error: null }
        : { data: [], error: { message: result.message } };
    }

    if (this.action.kind === 'delete') {
      const result = await request('DELETE', `${path}${this.queryString(false)}`);
      return result.ok
        ? { data: [], error: null }
        : { data: [], error: { message: result.message } };
    }

    const result = await request('GET', `${path}${this.queryString(true)}`);
    if (!result.ok) return { data: [], error: { message: result.message } };

    const rows = (result.data ?? []) as Loose[];
    return {
      data: this.headOnly ? [] : rows,
      error: null,
      ...(this.wantCount ? { count: result.total ?? rows.length } : {})
    };
  }
}

/**
 * Recordings.
 *
 * The three-step upload with hand-rolled rollback that the browser build
 * needed becomes one request here, so `recordingStorage.ts` is the one place
 * that does change - see the media step. Until then reads work, which is
 * what the recordings list needs.
 */
const files = {
  from(bucket: string) {
    return {
      /**
       * Eine Aufnahme oder eine Skriptdatei hochladen.
       *
       * `sectionId`, `kind` und `durationSeconds` gehoeren **mit in diesen
       * ersten Schritt**, obwohl der zweite Schritt sie ohnehin nachtraegt.
       *
       * Vorher fehlten sie hier, und das war ein echter Fehler: der Server legt
       * die Zeile schon beim Hochladen an (`media.py:upload`), und
       * `Recording.section` war nicht nullable - **jedes** Speichern einer
       * Aufnahme endete in einem IntegrityError, Audio wie Video, und der
       * Benutzer sah nur „Fehler beim Hochladen der Aufnahme". Der Abschnitt ist
       * jetzt nullable, aber eine Zeile ohne ihn waere in der Oberflaeche
       * unsichtbar - `RecordingsList` filtert nach `section_id`. Deshalb beides:
       * die Spalte darf leer sein, der normale Weg laesst sie nie leer.
       */
      async upload(
        path: string,
        blob: Blob,
        options?: {
          contentType?: string;
          upsert?: boolean;
          sectionId?: string;
          kind?: string;
          durationSeconds?: number;
        }
      ) {
        const form = new FormData();
        form.append('file', blob, path.split('/').pop() ?? 'take.webm');
        form.append('path', path);
        form.append('bucket', bucket);
        if (options?.contentType) form.append('content_type', options.contentType);
        if (options?.sectionId) form.append('section_id', options.sectionId);
        if (options?.kind) form.append('kind', options.kind);
        if (options?.durationSeconds !== undefined) {
          form.append('duration', String(options.durationSeconds));
        }

        try {
          const response = await apiFetch(`${BASE}/media/upload`, {
            method: 'POST',
            headers: { 'X-CSRFToken': csrfToken() },
            body: form
          });
          const parsed = await readJson<Loose>(response);
          if (!response.ok) {
            return { data: null, error: { message: failureMessage(response, parsed) } };
          }
          return { data: parsed, error: null };
        } catch (error) {
          return { data: null, error: { message: (error as Error).message } };
        }
      },

      async remove(paths: string[]) {
        const result = await request('POST', '/media/remove', { paths });
        return result.ok
          ? { data: null, error: null }
          : { data: null, error: { message: result.message } };
      },

      /**
       * No signing needed: the file is served by a view that checks who is
       * asking. The "signed url" is simply that view's address.
       */
      async createSignedUrls(paths: string[], _expiresIn: number) {
        return {
          data: paths.map((path) => ({
            path,
            signedUrl: `${BASE}/media/file?path=${encodeURIComponent(path)}`,
            error: null
          })),
          error: null
        };
      },

      async createSignedUrl(path: string, expiresIn: number) {
        const [row] = (await files.from('').createSignedUrls([path], expiresIn)).data;
        return { data: { signedUrl: row.signedUrl }, error: null };
      }
    };
  }
};

type AuthResult = { data: Loose; error: { message: string } | null; twoFactor?: boolean };

const listeners = new Set<(event: string, session: Loose) => void>();

function announce(event: string, session: Loose) {
  for (const listener of listeners) listener(event, session);
}

const auth = {
  async getUser(): Promise<AuthResult> {
    const result = await request('GET', '/auth/me');
    return result.ok
      ? { data: { user: result.data }, error: null }
      : { data: { user: null }, error: { message: result.message } };
  },

  async getSession(): Promise<AuthResult> {
    const { data, error } = await auth.getUser();
    return data.user
      ? { data: { session: { user: data.user } }, error: null }
      : { data: { session: null }, error };
  },

  onAuthStateChange(callback: (event: string, session: Loose) => void) {
    listeners.add(callback);
    void auth.getUser().then(({ data }) => {
      callback(data.user ? 'SIGNED_IN' : 'SIGNED_OUT', data.user ? { user: data.user } : null);
    });
    return {
      data: { subscription: { unsubscribe: () => listeners.delete(callback) } }
    };
  },

  async signInWithPassword(credentials: { email?: string; username?: string; password: string }) {
    // Der Login prueft CSRF (Login-CSRF, Review 21.10.2026) - ohne Keks erst holen (`/auth/config`
    // setzt ihn, `ensure_csrf_cookie`). Die Anmeldeseite hat ihn meist schon.
    if (!csrfToken()) await request('GET', '/auth/config');
    const result = await request('POST', '/auth/login', {
      username: credentials.username ?? credentials.email,
      password: credentials.password
    });

    if (!result.ok) return { data: { user: null, session: null }, error: { message: result.message } };
    // Zweiter Faktor (Core 1.3.8): noch nicht angemeldet - die Seite fragt den Code (`/api/auth/2fa/verify`).
    if (result.data?.two_factor === true) return { data: { user: null, session: null }, error: null, twoFactor: true };

    announce('SIGNED_IN', { user: result.data });
    return { data: { user: result.data, session: { user: result.data } }, error: null };
  },

  async signUp(): Promise<AuthResult> {
    // Accounts are set up by an administrator. Saying so beats a silent no-op.
    return {
      data: { user: null, session: null },
      error: { message: apiText('ui.api.signUpDisabled') }
    };
  },

  async signOut(): Promise<{ error: { message: string } | null }> {
    const result = await request('POST', '/auth/logout');
    announce('SIGNED_OUT', null);
    return { error: result.ok ? null : { message: result.message } };
  }
};

export const restClient = {
  from: (table: string) => new Query(table),
  storage: files,
  auth
};
