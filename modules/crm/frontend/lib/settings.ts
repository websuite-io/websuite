import { loadSettings, saveSettings } from '#core/api/account.ts';
import type { ModuleSettingsSpec, ModuleValues, SettingsPayload } from '#core/platform/settingsDraft.ts';

/**
 * Was man im CRM für sich einstellt - gespeichert je Konto in
 * `core.ModuleSettings` unter `crm`. Nur Darstellung: die Daten selbst sind
 * gemeinsam, wie man sie sieht, entscheidet jeder.
 */

export const MODULE_ID = 'crm';

export interface CrmSettings {
  /** Die Webseite der Organisation auf der Seite eines Leads einbetten. */
  show_website: boolean;
  /** Anruftyp -> eigenes Telefonskript (`crm.anrufe`). Skripte gehören einem Konto, deshalb hier und nicht am Typ. */
  call_scripts: Record<string, string>;
  /** Der zuletzt gewählte Anruftyp - die Vorauswahl beim nächsten Mal. */
  last_call_type: string;
}

export function defaultCrmSettings(): CrmSettings {
  return { show_website: false, call_scripts: {}, last_call_type: '' };
}

export function crmSettingsFromApi(values: Record<string, unknown> | null | undefined): CrmSettings {
  const own = values ?? {};
  const scripts = own.call_scripts && typeof own.call_scripts === 'object' ? (own.call_scripts as Record<string, unknown>) : {};
  return {
    show_website: typeof own.show_website === 'boolean' ? own.show_website : false,
    call_scripts: Object.fromEntries(Object.entries(scripts).filter(([, v]) => typeof v === 'string')) as Record<string, string>,
    last_call_type: typeof own.last_call_type === 'string' ? own.last_call_type : ''
  };
}

export const crmSettingsSpec: ModuleSettingsSpec = {
  module: MODULE_ID,
  defaults: () => defaultCrmSettings() as unknown as ModuleValues,
  fromApi: (values) => crmSettingsFromApi(values) as unknown as ModuleValues,
  // `call_scripts` und `last_call_type` gehören der Erweiterung „Anrufe“; sie speichert sie hier
  // (`patchCrmSettings`), damit vorhandene Zuordnungen bleiben - ohne eigenen Abschnitt.
  sections: { display: ['show_website'] }
};

/** Die Einstellungen für die Seiten; bei einem Fehler die Vorgaben. */
export async function loadCrmSettings(): Promise<CrmSettings> {
  try {
    const payload = (await loadSettings()) as SettingsPayload | null;
    return crmSettingsFromApi(payload?.modules?.[MODULE_ID]);
  } catch {
    return defaultCrmSettings();
  }
}

/**
 * Einzelne Werte ändern, ohne die Einstellungsseite - etwa den zuletzt gewählten
 * Anruftyp. Der Server ersetzt die Werte eines Moduls ganz, deshalb erst lesen.
 */
export async function patchCrmSettings(change: Partial<CrmSettings>): Promise<CrmSettings> {
  const next = { ...(await loadCrmSettings()), ...change };
  await saveSettings({ modules: { [MODULE_ID]: next } });
  return next;
}

