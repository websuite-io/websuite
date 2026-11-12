/**
 * Alle englischen Texte des Core - dieselben Schlüssel wie `de.ts`.
 *
 * Der Typ sorgt dafür, dass keiner fehlt: jede Datei in `messages/` gibt ihr
 * `en` als `Record<keyof typeof de, string>` an, und `svelte-check` meldet eine
 * Lücke.
 */
import type { MessageKey } from './de';
import * as common from './messages/common';
import * as language from './messages/language';
import * as license from './messages/license';
import * as edition from './messages/edition';
import * as setup from './messages/setup';
import * as shell from './messages/shell';
import * as auth from './messages/auth';
import * as ui from './messages/ui';
import * as settings from './messages/settings';
import * as design from './messages/design';
import * as backup from './messages/backup';
import * as devices from './messages/devices';
import * as modules from './messages/modules';
import * as api_ from './messages/api';
import * as groups from './messages/groups';
import * as datatable from './messages/datatable';
import * as imports from './messages/imports';
import * as connections from './messages/connections';
import * as events from './messages/events';
import * as appTemplates from './messages/appTemplates';
import * as looks from './messages/looks';
import * as sharing from './messages/sharing';
import * as records from './messages/records';
import * as notifications from './messages/notifications';
import * as whatsnew from './messages/whatsnew';
import * as bugreport from './messages/bugreport';
import * as customFields from './messages/customFields';
import * as customTables from './messages/customTables';
import * as terms from './messages/terms';
import * as companies from './messages/companies';
import * as editor from './messages/editor';

export const en: Record<MessageKey, string> = {
  ...common.en,
  ...language.en,
  ...license.en,
  ...edition.en,
  ...setup.en,
  ...shell.en,
  ...auth.en,
  ...ui.en,
  ...settings.en,
  ...design.en,
  ...backup.en,
  ...devices.en,
  ...modules.en,
  ...api_.en,
  ...groups.en,
  ...datatable.en,
  ...imports.en,
  ...connections.en,
  ...events.en,
  ...appTemplates.en,
  ...looks.en,
  ...sharing.en,
  ...records.en,
  ...notifications.en,
  ...whatsnew.en,
  ...bugreport.en,
  ...customFields.en,
  ...customTables.en,
  ...terms.en,
  ...companies.en,
  ...editor.en
};
