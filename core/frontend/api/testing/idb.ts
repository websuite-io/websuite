/**
 * A very small IndexedDB wrapper. Only what the local data layer needs:
 * whole-store reads, single writes, deletes. No indexes, no cursors - the
 * data in a test is tiny.
 *
 * Welche Tabellen es gibt, weiss das Doppel nicht von selbst: die der Plattform
 * stehen hier, die eines Moduls meldet dessen Test an (`registerStores`), bevor
 * er zum ersten Mal zugreift. Bis zum Umbau nach dem White Paper stand hier die
 * Liste von „Skript üben".
 */

const DB_NAME = 'modulstack';
const DB_VERSION = 2;

/** Was der Plattform gehört, plus der Ablageort für Dateien. */
const PLATFORM_STORES = ['user_settings', 'module_settings', 'users', 'files'] as const;

const stores = new Set<string>(PLATFORM_STORES);

export type StoreName = string;

let dbPromise: Promise<IDBDatabase> | null = null;

/**
 * Die Tabellen eines Moduls anmelden - vor dem ersten Zugriff.
 *
 * Danach geht es nicht mehr: IndexedDB legt Speicher nur beim Öffnen an, und ein
 * still fehlender Speicher zeigte sich erst als `NotFoundError` mitten im Test.
 */
export function registerStores(names: readonly string[]): void {
  const neu = names.filter((name) => !stores.has(name));
  if (neu.length === 0) return;
  if (dbPromise) {
    throw new Error(`Tabellen erst nach dem ersten Zugriff angemeldet: ${neu.join(', ')}`);
  }
  for (const name of neu) stores.add(name);
}

function open(): Promise<IDBDatabase> {
  if (dbPromise) return dbPromise;

  dbPromise = new Promise((resolve, reject) => {
    const request = indexedDB.open(DB_NAME, DB_VERSION);

    request.onupgradeneeded = () => {
      const db = request.result;
      for (const name of stores) {
        if (!db.objectStoreNames.contains(name)) {
          // `user_settings` is keyed by user_id, everything else by id.
          db.createObjectStore(name, { keyPath: name === 'user_settings' ? 'user_id' : 'id' });
        }
      }
    };

    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error ?? new Error('IndexedDB nicht verfügbar'));
  });

  return dbPromise;
}

function run<T>(store: StoreName, mode: IDBTransactionMode, fn: (s: IDBObjectStore) => IDBRequest): Promise<T> {
  return open().then(
    (db) =>
      new Promise<T>((resolve, reject) => {
        const tx = db.transaction(store, mode);
        const request = fn(tx.objectStore(store));
        request.onsuccess = () => resolve(request.result as T);
        request.onerror = () => reject(request.error);
      })
  );
}

export function readAll<T>(store: StoreName): Promise<T[]> {
  return run<T[]>(store, 'readonly', (s) => s.getAll()).then((rows) => rows ?? []);
}

export function readOne<T>(store: StoreName, key: string): Promise<T | undefined> {
  return run<T | undefined>(store, 'readonly', (s) => s.get(key));
}

export function put<T>(store: StoreName, value: T): Promise<void> {
  return run<void>(store, 'readwrite', (s) => s.put(value as never)).then(() => undefined);
}

export function remove(store: StoreName, key: string): Promise<void> {
  return run<void>(store, 'readwrite', (s) => s.delete(key)).then(() => undefined);
}

export async function clearAll(): Promise<void> {
  const db = await open();
  await Promise.all(
    [...stores].map(
      (name) =>
        new Promise<void>((resolve, reject) => {
          const tx = db.transaction(name, 'readwrite');
          const request = tx.objectStore(name).clear();
          request.onsuccess = () => resolve();
          request.onerror = () => reject(request.error);
        })
    )
  );
}
