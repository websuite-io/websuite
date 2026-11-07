/**
 * Die öffentliche Schnittstelle des CRM im Frontend - für Module mit `crm` in `depends_on` und für
 * die Erweiterungen des CRM. Alles andere in `modules/crm/` darf sich ohne Ankündigung ändern.
 */

export { LEAD_STATUSES, OPEN_STATUSES, type LeadStatus } from '../frontend/lib/status';
export type { Organization, TeamMember } from '../frontend/types';
// Für Erweiterungen, die mit der Liste arbeiten - die Anrufe (`crm.anrufe`), die Liste fürs Handy (`crm.handy`):
export { loadOrganization, loadPage, loadTeam } from '../frontend/lib/api';
export { contactPhone } from '../frontend/lib/phone';
export { formatDuration } from '../frontend/lib/chronicle';
export { organizationTableConfig } from '../frontend/lib/organizationTable';
export { expandStatusAlias } from '../frontend/lib/organizationQuery';
export { loadCrmSettings, patchCrmSettings, type CrmSettings } from '../frontend/lib/settings';
export { default as PhoneLink } from '../frontend/components/PhoneLink.svelte';
export { default as StatusBadge } from '../frontend/components/StatusBadge.svelte';
