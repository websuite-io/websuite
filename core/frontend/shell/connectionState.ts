/**
 * Die Übergänge des Verbindungszustands - rein, ohne Zeitgeber und ohne Runes,
 * damit sie sich ohne Browser prüfen lassen. Der Zustand selbst lebt in
 * `connection.svelte.ts`.
 *
 *   ok ──down──▶ lost ──up──▶ restored ──settled──▶ ok
 *   ok ──restart──▶ restarting ──up──▶ restored
 */

export type ConnectionStatus = 'ok' | 'lost' | 'restored' | 'restarting';
export type ConnectionEvent = 'down' | 'up' | 'restart' | 'settled';

export function nextStatus(status: ConnectionStatus, event: ConnectionEvent): ConnectionStatus {
  switch (event) {
    case 'down':
      // Ein angekündigter Neustart bleibt blau, auch wenn Anfragen scheitern.
      return status === 'restarting' ? 'restarting' : 'lost';
    case 'up':
      return status === 'lost' || status === 'restarting' ? 'restored' : status;
    case 'restart':
      return 'restarting';
    case 'settled':
      return status === 'restored' ? 'ok' : status;
  }
}

/** Ob der Server gerade abgefragt werden muss. */
export function needsProbe(status: ConnectionStatus): boolean {
  return status === 'lost' || status === 'restarting';
}
