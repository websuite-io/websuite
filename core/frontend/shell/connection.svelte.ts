/**
 * Ist der Server da? - der Zustand hinter dem Verbindungs-Banner.
 *
 * Die Übergänge stehen rein in `connectionState.ts`; hier kommen Zeitgeber
 * und Abfrage dazu.
 *
 * Gespeist wird er aus zwei Quellen: jeder Anfrage über `apiFetch`
 * (`core/frontend/api/http.ts` meldet `up`/`down`) und den Ereignissen
 * `online`/`offline` des Browsers. Ist die Verbindung weg, fragt er selbst
 * `/api/health` ab - sonst merkte niemand, dass sie wieder da ist, bis man
 * zufällig klickt.
 *
 * `restarting` ist ein angekündigter Ausfall (der Installer startet den Server
 * neu): blau statt rot, weil nichts kaputt ist.
 */

import { onServerSignal } from '#core/api/http.ts';
import { needsProbe, nextStatus, type ConnectionStatus } from './connectionState';

export type { ConnectionStatus };

/** Wie lange „Wieder verbunden" stehen bleibt. */
export const RESTORED_MS = 3000;

/** Abfragetakt: erst schnell, nach einer halben Minute ruhiger. */
const FAST_MS = 2000;
const SLOW_MS = 5000;
const FAST_FOR_MS = 30_000;

export const HEALTH_URL = '/api/health';

class Connection {
  status = $state<ConnectionStatus>('ok');

  private probeTimer: ReturnType<typeof setTimeout> | null = null;
  private restoredTimer: ReturnType<typeof setTimeout> | null = null;
  private lostSince = 0;
  private waiters: Array<() => void> = [];
  private started = false;

  /**
   * Zuhören. Einmal, aus der Shell; gibt die Abmeldung zurück. Ohne Browser
   * (Tests, Bauen) tut es nichts.
   */
  start(): () => void {
    if (this.started || typeof window === 'undefined') return () => {};
    this.started = true;
    const stopSignals = onServerSignal((signal) => {
      if (signal.kind === 'down') this.down();
      else if (signal.kind === 'up') this.up();
    });
    const onOffline = () => this.down();
    const onOnline = () => this.probeSoon(0);
    window.addEventListener('offline', onOffline);
    window.addEventListener('online', onOnline);
    return () => {
      stopSignals();
      window.removeEventListener('offline', onOffline);
      window.removeEventListener('online', onOnline);
      this.clearTimers();
      this.started = false;
    };
  }

  /** Der Server ist nicht erreichbar. */
  down(): void {
    const next = nextStatus(this.status, 'down');
    if (next !== this.status) this.lostSince = Date.now();
    this.status = next;
    if (this.restoredTimer) {
      clearTimeout(this.restoredTimer);
      this.restoredTimer = null;
    }
    this.probeSoon(FAST_MS);
  }

  /** Der Server hat geantwortet. */
  up(): void {
    if (needsProbe(this.status)) {
      this.status = nextStatus(this.status, 'up');
      this.stopProbing();
      this.restoredTimer = setTimeout(() => {
        this.restoredTimer = null;
        this.status = nextStatus(this.status, 'settled');
      }, RESTORED_MS);
      const waiting = this.waiters;
      this.waiters = [];
      for (const resolve of waiting) resolve();
    }
  }

  /**
   * Ein Neustart ist angekündigt: blau zeigen und abfragen, bis der Server
   * wieder antwortet. Das Versprechen erfüllt sich dann.
   */
  expectRestart(): Promise<void> {
    this.status = nextStatus(this.status, 'restart');
    this.lostSince = Date.now();
    this.probeSoon(FAST_MS);
    return new Promise((resolve) => this.waiters.push(resolve));
  }

  /** Jetzt gleich nachsehen - für den Knopf „Erneut versuchen". */
  retry(): void {
    this.probeSoon(0);
  }

  private probeSoon(delay: number): void {
    if (typeof window === 'undefined') return;
    if (this.probeTimer) clearTimeout(this.probeTimer);
    this.probeTimer = setTimeout(() => void this.probe(), delay);
  }

  private async probe(): Promise<void> {
    this.probeTimer = null;
    if (!needsProbe(this.status)) return;
    try {
      // Bewusst nicht über `apiFetch`: die Abfrage selbst soll keine Signale
      // auslösen, sondern nur dieses eine Ergebnis liefern.
      const response = await fetch(HEALTH_URL, { cache: 'no-store', credentials: 'same-origin' });
      if (response.ok) {
        this.up();
        return;
      }
    } catch {
      /* Weiter warten. */
    }
    const slow = Date.now() - this.lostSince > FAST_FOR_MS;
    this.probeSoon(slow ? SLOW_MS : FAST_MS);
  }

  private stopProbing(): void {
    if (this.probeTimer) clearTimeout(this.probeTimer);
    this.probeTimer = null;
  }

  private clearTimers(): void {
    this.stopProbing();
    if (this.restoredTimer) clearTimeout(this.restoredTimer);
    this.restoredTimer = null;
  }
}

export const connection = new Connection();
