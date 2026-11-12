/**
 * Alle deutschen Texte des Core. Deutsch ist die Vorgabe und vollständig.
 *
 * Die Texte selbst stehen je Bereich in `messages/`, Deutsch und Englisch in
 * derselben Datei nebeneinander - wer einen Text ändert, sieht die Übersetzung
 * gleich darunter. Wie man übersetzt: `docs/frontend/sprachen.md`.
 */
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

export const de = {
  ...common.de,
  ...language.de,
  ...license.de,
  ...edition.de,
  ...setup.de,
  ...shell.de,
  ...auth.de,
  ...ui.de,
  ...settings.de,
  ...design.de,
  ...backup.de,
  ...devices.de,
  ...modules.de,
  ...api_.de,
  ...groups.de,
  ...datatable.de,
  ...imports.de,
  ...connections.de,
  ...events.de,
  ...appTemplates.de,
  ...looks.de,
  ...sharing.de,
  ...records.de,
  ...notifications.de,
  ...whatsnew.de,
  ...bugreport.de,
  ...customFields.de,
  ...customTables.de,
  ...terms.de,
  ...companies.de,
  ...editor.de
};

export type MessageKey = keyof typeof de;
