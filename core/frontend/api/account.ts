/**
 * Handlungen am Konto: Passwort wechseln, Sicherung herunterladen und einlesen.
 *
 * Bewusst **nicht** in die Supabase-Huelle gepresst. Jene Huelle hat genau einen
 * Zweck - zwei austauschbare Umsetzungen desselben Tabellen-Dialekts, damit die
 * Seiten nicht wissen muessen, welche sie bekommen. Keine Funktion hier hat ein
 * Gegenstueck im Browser-Modus: ein Passwort gibt es dort nicht, und die
 * Sicherung laeuft dort ueber `local/backup.ts`. Sie hineinzuzwingen hiesse, der
 * Huelle eine zweite Aufgabe zu geben.
 */

import { csrfToken } from './csrf';
import { apiFetch, failureMessage, readJson } from './http';

const BASE = '/api';

export interface AccountResult {
  ok: boolean;
  /** Die echte Meldung des Servers, nicht eine erfundene. */
  message: string;
}

/**
 * Antwort auspacken, mit der Meldung, die der Server wirklich geschickt hat.
 *
 * django-ninja meldet Fehler als `{detail: "…"}`. Die durchzureichen statt sie
 * durch „Es ist ein Fehler aufgetreten" zu ersetzen ist der ganze Punkt: bei
 * einem Passwortwechsel steht in `detail`, *welche* Regel verletzt wurde.
 */
async function unwrap(response: Response): Promise<AccountResult> {
  const parsed = await readJson(response);
  if (!response.ok) return { ok: false, message: failureMessage(response, parsed) };
  return { ok: true, message: '' };
}

export async function changePassword(
  currentPassword: string,
  newPassword: string
): Promise<AccountResult> {
  try {
    const response = await apiFetch(`${BASE}/auth/password`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'X-CSRFToken': csrfToken()
      },
      body: JSON.stringify({
        current_password: currentPassword,
        new_password: newPassword
      })
    });
    return await unwrap(response);
  } catch (error) {
    // Ein totes Netz muss aussehen wie jeder andere Fehlschlag, weil die
    // Aufrufstelle `ok` prueft und nicht faengt.
    return { ok: false, message: (error as Error).message };
  }
}

// --- Sicherung -------------------------------------------------------------

export interface ExportEstimate {
  /** Zeilen je Tabelle, mit den Namen aus der Sicherungsdatei. */
  rows: Record<string, number>;
  files: number;
  bytes: number;
}

/**
 * Wie gross die Sicherung wird - **vor** dem Klick.
 *
 * Der eigentliche Gewinn daran, den Export serverseitig zu machen: die
 * Oberfläche kann „ungefähr 1,4 GB" sagen, statt einen Download anzustossen,
 * von dem niemand weiss, wie lange er läuft.
 */
export async function exportEstimate(): Promise<ExportEstimate | null> {
  try {
    const response = await apiFetch(`${BASE}/account/export/estimate`, {});
    if (!response.ok) return null;
    return (await response.json()) as ExportEstimate;
  } catch {
    return null;
  }
}

/**
 * Die Adresse des Downloads.
 *
 * Bewusst eine Adresse und kein `fetch`: ein Export kann zwei Gigabyte sein, und
 * den durch JavaScript zu schleifen hiesse, ihn vorher komplett in den Speicher
 * zu legen. So lädt ihn der Browser selbst, mit Fortschrittsanzeige und
 * Wiederaufnahme.
 */
export function exportUrl(format: 'zip' | 'json' = 'zip'): string {
  return `${BASE}/account/export?format=${format}`;
}

export interface ImportResult extends AccountResult {
  /** Was geschrieben wurde, je Tabelle: „12 Skripte, 340 Abschnitte". */
  written: Record<string, number>;
  warnings: string[];
  /** True, wenn der Client neu laden soll - und vorher die lokalen Kopien wegräumen. */
  reload: boolean;
}

/**
 * Eine Sicherung einlesen.
 *
 * `mode="merge"` ist die Vorgabe und löscht nichts. `mode="replace"` verlangt
 * den getippten Benutzernamen - der Server prüft das, nicht nur der Dialog.
 *
 * **Die Falle bei Multipart:** bei `FormData` darf **kein** `Content-Type`
 * gesetzt werden, sonst fehlt die Boundary. Der Fehler tarnt sich als „413"
 * oder „keine Datei dabei". `restClient.ts` macht es bei `/media/upload` schon
 * richtig; hier dasselbe Muster.
 */
export async function importBackup(
  file: File,
  options: { mode?: 'merge' | 'replace'; confirm?: string } = {}
): Promise<ImportResult> {
  const form = new FormData();
  form.append('file', file, file.name);
  form.append('mode', options.mode ?? 'merge');
  if (options.confirm) form.append('confirm', options.confirm);

  const empty = { written: {}, warnings: [], reload: false };

  try {
    const response = await apiFetch(`${BASE}/account/import`, {
      method: 'POST',
      // Nur das CSRF-Zeichen. Kein Content-Type - den setzt der Browser samt
      // Boundary selbst.
      headers: { 'X-CSRFToken': csrfToken() },
      body: form
    });

    const parsed = await readJson<{
      written?: Record<string, number>;
      warnings?: string[];
      reload?: boolean;
    }>(response);

    if (!response.ok) {
      return { ok: false, message: failureMessage(response, parsed), ...empty };
    }

    return {
      ok: true,
      message: '',
      written: parsed?.written ?? {},
      warnings: parsed?.warnings ?? [],
      reload: parsed?.reload === true
    };
  } catch (error) {
    return { ok: false, message: (error as Error).message, ...empty };
  }
}

/**
 * Die lokalen Kopien wegräumen, dann neu laden.
 *
 * Nach einem Import sind `design-theme`, `accent` und `theme` im localStorage
 * veraltet. Der alte Code lud nur neu und liess sie stehen - danach lag das alte
 * Design über den importierten Daten, und das sah aus, als wäre der Import
 * fehlgeschlagen.
 */
export function reloadAfterImport(): void {
  for (const key of ['design-theme', 'design-theme-draft', 'accent', 'theme']) {
    try {
      localStorage.removeItem(key);
    } catch {
      /* Privates Fenster: dann lag dort ohnehin nichts. */
    }
  }
  location.reload();
}

/** „1,4 GB" statt „1503238553". */
export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  const units = ['KB', 'MB', 'GB', 'TB'];
  let value = bytes / 1024;
  let unit = 0;
  while (value >= 1024 && unit < units.length - 1) {
    value /= 1024;
    unit += 1;
  }
  return `${value.toFixed(value < 10 ? 1 : 0).replace('.', ',')} ${units[unit]}`;
}

// --- Konto- und Modul-Einstellungen -----------------------------------------

/**
 * Beide Hälften in **einem** Aufruf.
 *
 * Seit Plattform- und Modulwerte in getrennten Zeilen stehen, wären das zwei
 * Anfragen - und scheitert die zweite, hätte man die Hälfte gespeichert, ohne es
 * zu merken. Der Endpunkt schreibt beides in einer Transaktion und hält damit
 * das Versprechen, das vorher aus „alles ist eine Zeile" kam.
 */
export async function loadSettings(): Promise<Record<string, unknown> | null> {
  try {
    const response = await apiFetch(`${BASE}/settings`);
    if (!response.ok) return null;
    return await response.json();
  } catch {
    return null;
  }
}

export async function saveSettings(payload: unknown): Promise<AccountResult> {
  try {
    const response = await apiFetch(`${BASE}/settings`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
      body: JSON.stringify(payload)
    });
    return await unwrap(response);
  } catch (error) {
    return { ok: false, message: (error as Error).message };
  }
}
