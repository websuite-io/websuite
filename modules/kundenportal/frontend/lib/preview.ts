/**
 * Die Kundenansicht (Kunden-Portal 0.5): ein Konto des Teams sieht das Portal so, wie der Kunde es
 * sieht - nur lesen. Ob sie läuft, sagt `/api/auth/me` (`preview`, `core/backend/platform/portal.py`);
 * die Seiten blenden dann aus, was schreibt. Abgewiesen wird es ohnehin am Server.
 */

export const MODULE = 'kundenportal';

/** Läuft für dieses Konto gerade die Kundenansicht des Portals? Ein Portal-Konto ist nie in ihr. */
export function isPreview(user: { portal?: unknown; preview?: unknown } | null | undefined): boolean {
  return !!user && !user.portal && Array.isArray(user.preview) && user.preview.includes(MODULE);
}

/** Wohin „Ansicht beenden“ führt, wenn sich der Tab nicht schließen lässt: zur Organisation im CRM. */
export function organizationHref(organizationId: string | undefined | null): string {
  return organizationId ? `/crm/organisation/${encodeURIComponent(organizationId)}` : '/crm';
}
