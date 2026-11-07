import type { TableConfig } from '#core/design/data-table/dataTable.ts';
import { modules } from '#core/shell/registry.svelte.ts';
import { t, language } from '#core/i18n/i18n.svelte.ts';
import { withCustomFields, type CustomField } from '#core/api/customFields.ts';
import { buildOrganizationTableConfig } from './organizationQuery';
import type { TeamMember } from '../types';

/**
 * Was die Liste der Organisationen filtern und sortieren kann - die Beschreibung für die
 * Datentabelle des Core (seit CRM 0.7 die eine Liste; vorher die Lead-Liste). Gefiltert wird
 * **immer** am Server. Liste und Anrufrunde (`crm.anrufe`) nehmen dieselbe Beschreibung - ein
 * Filter gilt also auch beim Abtelefonieren.
 *
 * Dazu die Felder anderer Module (`listFields` unter `crm.organizations`): Spalten der Tabelle
 * `crm_organizations`, auch Merkmale in `attributes` (seit Stufe 2), etwa die Kampagne des ersten
 * Kontakts (`attributes.kampagnen.utm_campaign`).
 */

/** Die Felder anderer Module für die Liste - nur die eingeschalteten. */
export const extraOrganizationFields = () => modules.listFields('crm.organizations');

/**
 * `custom`: die Zusatzfelder von `crm_organizations` (Core 1.3.4) - als Filter und Sortierung.
 * Wer dieselbe Liste liest (die Anrufrunde), reicht sie mit, damit ein Filter `x_…` dort gilt.
 */
export function organizationTableConfig(team: Map<number, TeamMember>, custom: CustomField[] = []): TableConfig {
  return withCustomFields(buildOrganizationTableConfig(team, t, extraOrganizationFields()), custom, language.locale, {
    yes: t('customFields.yes'),
    no: t('customFields.no')
  });
}
