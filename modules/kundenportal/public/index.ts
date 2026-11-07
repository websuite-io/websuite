/**
 * Die öffentliche Schnittstelle des Kunden-Portals im Frontend - für seine Erweiterungen
 * (`kundenportal.projekte`). Alles andere in `modules/kundenportal/` darf sich ohne Ankündigung
 * ändern, das hier nicht.
 */

export { default as StatusBadge } from '../frontend/components/StatusBadge.svelte';
export { default as PortalSection } from '../frontend/components/PortalSection.svelte';
/** Ob der Zugang schreiben darf (Anliegen, Antworten) - nur fürs Ausblenden, geprüft wird am Server. */
export { canWrite } from '../frontend/lib/access.svelte';
/**
 * „Neues Anliegen“ öffnen, vorbelegt mit Betreff und Beschreibung - etwa „Daraus ein Anliegen machen“
 * im Chat der KI (`kundenportal.ki`). Das Sheet zeigt `PortalLayout` auf jeder Seite des Portals.
 */
export { openNewRequest, type NewRequestPrefill } from '../frontend/lib/newRequest.svelte';
