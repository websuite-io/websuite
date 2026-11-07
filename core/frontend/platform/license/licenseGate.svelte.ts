import { loadLicense, type LicenseStatus } from '#core/api/license.ts';

/**
 * Ist die Lizenz dieser Installation bestätigt? - für die Sperre in der Hülle.
 *
 * `null` heisst: noch nicht gefragt oder der Server hat nicht geantwortet. Dann
 * sperrt die Hülle nicht - eine Verbindungsstörung soll nicht wie eine
 * Einrichtung aussehen; die Verbindungsanzeige meldet sie ohnehin.
 */
function createGate() {
  let status = $state<LicenseStatus | null>(null);

  return {
    get status() {
      return status;
    },
    /** Muss eingerichtet werden? Nur, wenn der Server es sicher sagt. */
    get pending(): boolean {
      return status !== null && !status.accepted;
    },
    async refresh() {
      try {
        status = await loadLicense();
      } catch {
        status = null;
      }
    },
    set(next: LicenseStatus) {
      status = next;
    },
    reset() {
      status = null;
    }
  };
}

export const licenseGate = createGate();
