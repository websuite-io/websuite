import { loadSettings, saveSettings } from '#core/api/account.ts';
import { loadInfo } from '#core/api/info.ts';
import { latestChanges, pendingChanges, type Changes, type PendingChange } from './whatsNew';

/**
 * Das Fenster „Was ist neu“: einmal je Konto nach einem Update (`checkWhatsNew`, aus der
 * Shell), jederzeit über Einstellungen → Über (`showLatest`). Gesehen wird je Teil die
 * laufende Version gemerkt - in den Einstellungen des Kontos, unter `core`. Wer es nicht nach
 * jedem Update sehen will, schaltet es ab (`whats_new_off`, Knopf „Nicht mehr anzeigen“ oder
 * Einstellungen → Mein Konto → Darstellung); die Versionen werden dann still als gesehen gemerkt.
 */
export const whatsNew = $state({
  open: false,
  /** Von selbst nach einem Update geöffnet (nicht über „Was ist neu“). */
  auto: false,
  entries: [] as PendingChange[],
  /** Teil -> Name, wie die Info ihn nennt („CRM“, „Skript üben“). */
  labels: {} as Record<string, string>
});

let running: Record<string, string> = {};

async function loadChanges(): Promise<Changes> {
  try {
    const response = await fetch('/docs/neu.json', { credentials: 'same-origin' });
    return response.ok ? ((await response.json()) as Changes) : {};
  } catch {
    return {};
  }
}

async function context() {
  const [info, changes, settings] = await Promise.all([loadInfo(), loadChanges(), loadSettings()]);
  running = { core: info.core.version, ...Object.fromEntries(info.modules.map((m) => [m.name, m.version])) };
  whatsNew.labels = { core: 'Core', ...Object.fromEntries(info.modules.map((m) => [m.name, m.label])) };
  const coreValues = ((settings as { modules?: Record<string, Record<string, unknown>> } | null)?.modules?.core ?? {}) as Record<string, unknown>;
  const seen = (coreValues.seen_versions ?? null) as Record<string, string> | null;
  return { changes, seen, coreValues };
}

/** Nach dem Anmelden: Neues seit dem letzten Mal? Beim allerersten Mal nur merken. */
export async function checkWhatsNew(): Promise<void> {
  try {
    const { changes, seen, coreValues } = await context();
    if (!seen || coreValues.whats_new_off === true) {
      if (seen && Object.entries(running).every(([part, version]) => seen[part] === version)) return;
      await saveSettings({ modules: { core: { ...coreValues, seen_versions: { ...(seen ?? {}), ...running } } } });
      return;
    }
    const entries = pendingChanges(changes, running, seen);
    if (entries.length) {
      whatsNew.entries = entries;
      whatsNew.auto = true;
      whatsNew.open = true;
    } else if (Object.entries(running).some(([part, version]) => seen[part] !== version)) {
      // Ein Update ohne Neuerungen in der Doku: still als gesehen merken.
      await saveSettings({ modules: { core: { ...coreValues, seen_versions: { ...seen, ...running } } } });
    }
  } catch {
    /* Ohne Info oder Doku eben kein Fenster. */
  }
}

/** Einstellungen → Über: das Neueste je Teil, auch wenn es schon gesehen ist. */
export async function showLatest(): Promise<void> {
  const { changes } = await context();
  whatsNew.entries = latestChanges(changes, running);
  whatsNew.auto = false;
  whatsNew.open = true;
}

/** „Gesehen“: die laufenden Versionen merken. */
export async function markSeen(): Promise<void> {
  whatsNew.open = false;
  try {
    const settings = (await loadSettings()) as { modules?: Record<string, Record<string, unknown>> } | null;
    const coreValues = settings?.modules?.core ?? {};
    const seen = (coreValues.seen_versions ?? {}) as Record<string, string>;
    await saveSettings({ modules: { core: { ...coreValues, seen_versions: { ...seen, ...running } } } });
  } catch {
    /* Dann kommt es beim nächsten Mal wieder - kein Schaden. */
  }
}

async function coreSettings(): Promise<Record<string, unknown>> {
  const settings = (await loadSettings()) as { modules?: Record<string, Record<string, unknown>> } | null;
  return settings?.modules?.core ?? {};
}

/** Kommt das Fenster nach einem Update von selbst? (Voreinstellung: ja) */
export async function whatsNewEnabled(): Promise<boolean> {
  return (await coreSettings()).whats_new_off !== true;
}

/** Ein- oder ausschalten; beim Ausschalten zählt das gerade Laufende als gesehen. */
export async function setWhatsNewEnabled(enabled: boolean): Promise<void> {
  const coreValues = await coreSettings();
  const seen = (coreValues.seen_versions ?? {}) as Record<string, string>;
  await saveSettings({
    modules: { core: { ...coreValues, whats_new_off: !enabled, seen_versions: enabled ? seen : { ...seen, ...running } } }
  });
}
