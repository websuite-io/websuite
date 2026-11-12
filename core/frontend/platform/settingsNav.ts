import { de as settingsDe, en as settingsEn } from '#core/i18n/messages/settings.ts';
import type { PlatformSectionId } from '#core/platform/settingsDraft.ts';

/**
 * Der Aufbau der Einstellungen (Core 1.3.4, „Einstellungen übersichtlich“): wenige Hauptpunkte,
 * darunter eine zweite Ebene. Rein, ohne Runes und ohne Komponenten - damit Weiterleitung und
 * Suche prüfbar sind (`settingsNav.test.ts`). Symbole hängt die Seite an (`SettingsPage.svelte`).
 *
 * Die Adresse: `/settings?tab=<hauptpunkt>&bereich=<unterseite>` - teilbar, und Zurück/Vorwärts
 * des Browsers gehen Ebene für Ebene. Weitere Angaben (etwa `tabelle=t_…`) bleiben stehen.
 * Alte Adressen (`?tab=zusatzfelder` …) führen an die neue Stelle (`LEGACY`).
 */

type Key = keyof typeof settingsDe;

export interface SettingsSub {
  id: string;
  labelKey: Key;
  /** Die kurze Zeile auf der Kachel. */
  lineKey: Key;
  /** Suchwörter beider Sprachen (`….keywords` in `messages/settings.ts`). */
  keywordsKeys: Key[];
  staffOnly?: boolean;
  /** Abschnitte des Entwurfs auf dieser Seite - für den Punkt „geändert“ und den Speichern-Knopf. */
  sections?: readonly PlatformSectionId[];
}

export interface SettingsArea {
  id: string;
  labelKey: Key;
  staffOnly?: boolean;
  /** Suchwörter eines Hauptpunkts ohne Unterseiten. */
  keywordsKeys?: Key[];
  /** Leer: der Hauptpunkt ist selbst die Seite (Module und Apps, Über). */
  subs: SettingsSub[];
}

export const SETTINGS_AREAS: SettingsArea[] = [
  {
    id: 'konto',
    labelKey: 'settings.area.account',
    subs: [
      { id: 'profil', labelKey: 'settings.sub.profile', lineKey: 'settings.sub.profile.line', keywordsKeys: ['settings.sub.profile.keywords'] },
      { id: 'passwort', labelKey: 'settings.sub.password', lineKey: 'settings.sub.password.line', keywordsKeys: ['settings.sub.password.keywords'] },
      { id: 'sprache', labelKey: 'settings.sub.language', lineKey: 'settings.sub.language.line', keywordsKeys: ['settings.sub.language.keywords'], sections: ['language'] },
      {
        id: 'darstellung', labelKey: 'settings.tab.appearance', lineKey: 'settings.sub.appearance.line',
        keywordsKeys: ['settings.tab.appearance.keywords', 'settings.tab.devices.keywords'], sections: ['brightness', 'accent', 'design']
      },
      // Nur mit der Erweiterung `core.onboarding` (Core 1.3.8) - sonst `hidden`.
      { id: 'onboarding', labelKey: 'settings.sub.onboarding', lineKey: 'settings.sub.onboarding.line', keywordsKeys: ['settings.sub.onboarding.keywords'] }
    ]
  },
  {
    id: 'organisation',
    labelKey: 'settings.area.organisation',
    staffOnly: true,
    subs: [
      { id: 'unternehmen', labelKey: 'settings.tab.companies', lineKey: 'settings.sub.companies.line', keywordsKeys: ['settings.tab.companies.keywords'] },
      { id: 'gruppen', labelKey: 'settings.sub.groups', lineKey: 'settings.sub.groups.line', keywordsKeys: ['settings.tab.groups.keywords'] },
      { id: 'konten', labelKey: 'settings.sub.accounts', lineKey: 'settings.sub.accounts.line', keywordsKeys: ['settings.sub.accounts.keywords'] }
    ]
  },
  {
    id: 'anpassen',
    labelKey: 'settings.area.customize',
    staffOnly: true,
    subs: [
      {
        id: 'tabellen', labelKey: 'settings.sub.tables', lineKey: 'settings.sub.tables.line',
        keywordsKeys: ['settings.tab.customFields.keywords', 'settings.tab.customTables.keywords']
      },
      { id: 'begriffe', labelKey: 'settings.tab.terms', lineKey: 'settings.sub.terms.line', keywordsKeys: ['settings.tab.terms.keywords'] },
      // Gilt für alle - darum nicht unter „Mein Konto“ (bis 26.10.2026 oben in „Darstellung“).
      { id: 'marke', labelKey: 'settings.brand.section', lineKey: 'settings.sub.brand.line', keywordsKeys: ['settings.sub.brand.keywords'] }
    ]
  },
  {
    id: 'daten',
    labelKey: 'settings.tab.data',
    subs: [
      { id: 'sicherung', labelKey: 'settings.sub.backup', lineKey: 'settings.sub.backup.line', keywordsKeys: ['settings.tab.data.keywords'] },
      { id: 'import', labelKey: 'settings.sub.import', lineKey: 'settings.sub.import.line', keywordsKeys: ['settings.sub.import.keywords'] },
      { id: 'papierkorb', labelKey: 'settings.sub.trash', lineKey: 'settings.sub.trash.line', keywordsKeys: ['settings.sub.trash.keywords'] },
      // Aufbewahrungsfristen der Module (Core 1.3.8) - nur für Administratoren.
      { id: 'aufbewahrung', labelKey: 'settings.sub.retention', lineKey: 'settings.sub.retention.line', keywordsKeys: ['settings.sub.retention.keywords'], staffOnly: true }
    ]
  },
  {
    id: 'verbindungen',
    labelKey: 'settings.tab.connections',
    subs: [
      { id: 'dienste', labelKey: 'settings.sub.services', lineKey: 'settings.sub.services.line', keywordsKeys: ['settings.tab.connections.keywords'], staffOnly: true },
      { id: 'mcp-server', labelKey: 'settings.sub.mcpServers', lineKey: 'settings.sub.mcpServers.line', keywordsKeys: ['settings.sub.mcpServers.keywords'], staffOnly: true },
      { id: 'webhooks', labelKey: 'settings.sub.webhooks', lineKey: 'settings.sub.webhooks.line', keywordsKeys: ['settings.sub.webhooks.keywords'], staffOnly: true },
      { id: 'api', labelKey: 'settings.sub.api', lineKey: 'settings.sub.api.line', keywordsKeys: ['settings.tab.interfaces.keywords'] }
    ]
  },
  {
    id: 'module',
    labelKey: 'settings.tab.modulesApps',
    keywordsKeys: ['settings.tab.modules.keywords', 'settings.tab.apps.keywords'],
    subs: []
  },
  {
    id: 'ueber',
    labelKey: 'settings.tab.about',
    keywordsKeys: ['settings.tab.info.keywords', 'settings.tab.bugreports.keywords', 'settings.tab.licenses.keywords'],
    subs: []
  }
];

/** Der Hauptpunkt ohne Angabe (`/settings`). */
export const DEFAULT_AREA = 'konto';

/**
 * Alte Adressen → neue Stelle. Schlüssel ist der alte Wert von `tab`; die Bereiche vom 20.10.2026
 * (`geraete`, `lizenzen` …) und die Reiter bis zum 26.10.2026.
 */
export const LEGACY: Record<string, { tab: string; bereich?: string }> = {
  darstellung: { tab: 'konto', bereich: 'darstellung' },
  geraete: { tab: 'konto', bereich: 'darstellung' },
  gruppen: { tab: 'organisation', bereich: 'gruppen' },
  unternehmen: { tab: 'organisation', bereich: 'unternehmen' },
  zusatzfelder: { tab: 'anpassen', bereich: 'tabellen' },
  'eigene-tabellen': { tab: 'anpassen', bereich: 'tabellen' },
  begriffe: { tab: 'anpassen', bereich: 'begriffe' },
  schnittstellen: { tab: 'verbindungen', bereich: 'api' },
  apps: { tab: 'module' },
  info: { tab: 'ueber' },
  lizenzen: { tab: 'ueber' },
  fehlermeldungen: { tab: 'ueber' }
};

/** Andere Namen einer Unterseite - `bereich=export` ist die Sicherung. */
const SUB_ALIASES: Record<string, Record<string, string>> = {
  daten: { export: 'sicherung' },
  anpassen: { zusatzfelder: 'tabellen', 'eigene-tabellen': 'tabellen' },
  verbindungen: { mcp: 'api', schnittstellen: 'api' }
};

/** Was die Seite über das Konto weiss: Admin, und welche Unterseiten fehlen (`konto/passwort` …). */
export interface SettingsContext {
  staff: boolean;
  /** `<hauptpunkt>/<unterseite>`, die hier nicht gelten - kein Passwort bei Anmeldung über OIDC u. a. */
  hidden?: readonly string[];
}

export function visibleAreas(ctx: SettingsContext): SettingsArea[] {
  return SETTINGS_AREAS.filter((area) => !area.staffOnly || ctx.staff)
    .map((area) => ({ ...area, subs: visibleSubs(area, ctx) }))
    .filter((area) => area.subs.length > 0 || SETTINGS_AREAS.find((a) => a.id === area.id)!.subs.length === 0);
}

function visibleSubs(area: SettingsArea, ctx: SettingsContext): SettingsSub[] {
  return area.subs.filter((sub) => (!sub.staffOnly || ctx.staff) && !ctx.hidden?.includes(`${area.id}/${sub.id}`));
}

/** Die Adresse eines Hauptpunkts oder einer Unterseite, mit weiteren Angaben (`tabelle`). */
export function settingsHref(tab: string, bereich?: string | null, extra?: Record<string, string>): string {
  const params = new URLSearchParams({ tab });
  if (bereich) params.set('bereich', bereich);
  for (const [key, value] of Object.entries(extra ?? {})) if (value) params.set(key, value);
  return `/settings?${params.toString()}`;
}

export interface SettingsLocation {
  area: SettingsArea;
  /** `null`: die Übersicht des Hauptpunkts (oder ein Hauptpunkt ohne Unterseiten). */
  sub: SettingsSub | null;
  /** Hat der Hauptpunkt nur eine Unterseite, steht sie gleich da - ohne Übersicht davor. */
  single: boolean;
  /** Die richtige Adresse, wenn die gelesene alt war (zum Ersetzen im Verlauf); sonst `null`. */
  redirect: string | null;
}

/**
 * Wo eine Adresse hinführt. Alte und unbekannte Namen landen an der neuen Stelle bzw. beim
 * Hauptpunkt; Admin-Seiten für andere bei „Mein Konto“.
 */
export function resolveSettings(params: Pick<URLSearchParams, 'get' | 'forEach'>, ctx: SettingsContext): SettingsLocation {
  const areas = visibleAreas(ctx);
  const rawTab = params.get('tab');
  const rawSub = params.get('bereich');
  let tab = rawTab ?? DEFAULT_AREA;
  let bereich = rawSub;
  const legacy = rawTab ? LEGACY[rawTab] : undefined;
  if (legacy) {
    tab = legacy.tab;
    bereich = legacy.bereich ?? null;
  }
  let area = areas.find((entry) => entry.id === tab);
  if (!area) {
    area = areas.find((entry) => entry.id === DEFAULT_AREA)!;
    bereich = null;
  }
  if (bereich) bereich = SUB_ALIASES[area.id]?.[bereich] ?? bereich;
  const single = area.subs.length === 1;
  let sub = area.subs.find((entry) => entry.id === bereich) ?? null;
  if (single) sub = area.subs[0];

  // Neu geschrieben wird nur, was alt oder falsch war - eine gültige Adresse bleibt, wie sie ist.
  const wantedSub = single ? null : (sub?.id ?? null);
  const subOk = (rawSub ?? null) === wantedSub || (single && rawSub === sub?.id);
  const stale = rawTab !== null && (rawTab !== area.id || !subOk);
  let redirect: string | null = null;
  if (stale) {
    const extra: Record<string, string> = {};
    params.forEach((value, key) => {
      if (key !== 'tab' && key !== 'bereich') extra[key] = value;
    });
    redirect = settingsHref(area.id, wantedSub, extra);
  }
  return { area, sub, single, redirect };
}

export interface SettingsHit {
  area: SettingsArea;
  sub: SettingsSub | null;
  href: string;
}

const words = (keys: readonly Key[] | undefined) =>
  (keys ?? []).map((key) => `${settingsDe[key]} ${settingsEn[key]}`).join(' ');

/**
 * Die Suche über beide Ebenen: Namen und Suchwörter, in beiden Sprachen - wer „backup“ tippt,
 * findet auch auf Deutsch die Sicherung. Ein Treffer führt direkt auf die Unterseite.
 */
export function searchSettings(query: string, ctx: SettingsContext): SettingsHit[] {
  const needle = query.trim().toLowerCase();
  if (!needle) return [];
  const hits: SettingsHit[] = [];
  for (const area of visibleAreas(ctx)) {
    const areaText = `${settingsDe[area.labelKey]} ${settingsEn[area.labelKey]}`;
    if (area.subs.length === 0) {
      if (`${areaText} ${words(area.keywordsKeys)}`.toLowerCase().includes(needle)) {
        hits.push({ area, sub: null, href: settingsHref(area.id) });
      }
      continue;
    }
    // Passt der Name des Hauptpunkts, gehört er selbst in die Treffer; die Unterseiten nur mit eigenem Treffer.
    if (area.subs.length > 1 && areaText.toLowerCase().includes(needle)) {
      hits.push({ area, sub: null, href: settingsHref(area.id) });
    }
    for (const sub of area.subs) {
      const text = `${settingsDe[sub.labelKey]} ${settingsEn[sub.labelKey]} ${words(sub.keywordsKeys)}`;
      if (text.toLowerCase().includes(needle)) {
        hits.push({ area, sub, href: area.subs.length === 1 ? settingsHref(area.id) : settingsHref(area.id, sub.id) });
      }
    }
  }
  return hits;
}
