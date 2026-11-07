/**
 * „Neues Anliegen“ von überall im Portal öffnen - auch aus einer Erweiterung (über `public/`), etwa
 * „Daraus ein Anliegen machen“ im Chat der KI (KI 0.3). `PortalLayout` zeigt dazu ein Sheet, das
 * mit Betreff und Beschreibung vorbelegt ist; die Seiten „Übersicht“ und „Anliegen“ haben ihr eigenes.
 */
export interface NewRequestPrefill {
  title: string;
  description: string;
}

export const newRequest = $state<{ open: boolean; prefill: NewRequestPrefill | null }>({ open: false, prefill: null });

export function openNewRequest(prefill: NewRequestPrefill | null = null): void {
  newRequest.prefill = prefill;
  newRequest.open = true;
}
