/** Die Rechte eines Zugangs in einer Zeile - mit den Texten der App (`rights.ts` `summary`). */
import { t } from '#core/i18n/i18n.svelte.ts';
import type { PortalProjectChoice, PortalRights } from '../types';
import { summary } from './rights';

export function rightsLine(rights: PortalRights, projects: PortalProjectChoice[]): string {
  return summary(rights, projects, {
    admin: t('kundenportal.rights.admin'),
    allProjects: t('kundenportal.rights.summary.allProjects'),
    projects: (count, names) => (count ? names || String(count) : t('kundenportal.rights.summary.noProjects')),
    invoices: {
      none: t('kundenportal.rights.summary.invoice.none'),
      projects: t('kundenportal.rights.summary.invoice.projects'),
      all: t('kundenportal.rights.summary.invoice.all')
    },
    readOnly: t('kundenportal.rights.summary.readOnly'),
    manage: t('kundenportal.rights.summary.manage')
  });
}
