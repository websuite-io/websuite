import type { IconName } from './registry';

/**
 * Store-Quellen - der Vertrag zwischen dem Store und denen, die etwas zum
 * Installieren anbieten.
 *
 * Wie Widgets und Fenster meldet ein Modul Quellen an (`storeSources` in
 * `register()`). Der Store zeigt alle Einträge aller eingeschalteten Quellen
 * in einem Katalog und ruft ihre Aktionen auf - ohne das Modul zu kennen. So
 * erscheinen die Apps von Libre Workspace nur, wenn das Modul libreworkspace
 * an ist: ist es aus, gibt es seine Quelle nicht.
 *
 * Hier steht nur der Vertrag und das Rechenbare (geprüft in `store.test.ts`).
 */

/** Was ein Eintrag ist - bestimmt Rubrik, Farbe und Abzeichen im Store. */
export type StoreKind = 'module' | 'extension' | 'server-app';

/**
 * `label`/`plural` sind die deutschen Texte; `labelKey`/`pluralKey` die
 * Schlüssel für `t()` (`i18n/messages/modules.ts`). Diese Datei bleibt ohne
 * `t()`, damit sie ohne Svelte rechenbar bleibt (`store.test.ts`) - übersetzt
 * wird beim Zeichnen: `t(STORE_KINDS[kind].labelKey)`.
 */
export const STORE_KINDS: Record<StoreKind, { label: string; plural: string; labelKey: string; pluralKey: string }> = {
  module: { label: 'Modul', plural: 'Module', labelKey: 'modules.kind.module', pluralKey: 'modules.kind.module.plural' },
  extension: {
    label: 'Erweiterung',
    plural: 'Erweiterungen',
    labelKey: 'modules.kind.extension',
    pluralKey: 'modules.kind.extension.plural'
  },
  'server-app': {
    label: 'Server-App',
    plural: 'Server-Apps',
    labelKey: 'modules.kind.serverApp',
    pluralKey: 'modules.kind.serverApp.plural'
  }
};

/**
 * - `available`: lässt sich holen
 * - `installed`: ist da, in der neuesten Fassung
 * - `update`: ist da, eine neuere Fassung gibt es
 * - `busy`: es läuft gerade etwas damit (Installation, Aufgabe)
 * - `blocked`: geht hier nicht - `blocker` sagt, warum
 */
export type StoreState = 'available' | 'installed' | 'update' | 'busy' | 'blocked';

export interface StoreItem {
  /** Eindeutig in der Quelle - `crm`, `dashboard.zitat`, `nextcloud`. */
  key: string;
  kind: StoreKind;
  label: string;
  /** Ein Satz für die Karte. */
  summary: string;
  description?: string;
  /** Ein Symbol aus `ICON_NAMES` - oder `iconUrl` für ein Bild (Server-Apps). */
  icon?: IconName;
  iconUrl?: string;
  category?: string;
  author?: string;
  homepage?: string;
  screenshots?: string[];
  /** Die Fassung, die man bekäme. */
  version?: string;
  /** `beta` oder `alpha`, solange diese Fassung nicht abgeschlossen ist (`stage` in `module.json`). */
  stage?: 'release' | 'beta' | 'alpha';
  /** Getestet mit Core (`tested_core`) - und ob dieser Server einen neueren hat. */
  testedCore?: string;
  untested?: boolean;
  /** Der Kanal, aus dem Versionen kommen, und ob er vom Server abweicht. */
  channel?: 'alpha' | 'business' | 'community';
  ownChannel?: boolean;
  /** Die Fassung, die da ist - oder `null`. */
  installedVersion?: string | null;
  state: StoreState;
  /** Auf die Bühne. */
  featured?: boolean;
  /** Was es braucht oder kostet: „braucht CRM“, „0,5 GB RAM“. */
  requirements?: string[];
  /** Die Rechte aus dem Manifest (`db`, `network` …). */
  permissions?: string[];
  /** Warum es hier nicht geht - bei `state: 'blocked'`. */
  blocker?: string;
  /** Was neu ist in `version` - freier Text aus dem Katalog. */
  changes?: string;
  /** Was neu ist in `version` - die Zeilen „Neu in dieser Version“ aus der Roadmap des Moduls. */
  news?: { kind: 'new' | 'changed' | 'fixed' | 'security'; text: string }[];
  /** Zu welchem Modul eine Erweiterung gehört. */
  extends?: string;
  /**
   * Die Erweiterungen, die ein Modul mitbringt (Namen). Einzeln stehen sie nicht im Store -
   * geschaltet werden sie in den Einstellungen des Moduls.
   */
  extensions?: string[];
  /** `false`: gehört fest zum Produkt (etwa der Desktop) - kein „Entfernen“. */
  removable?: boolean;
  /**
   * Liefert das Produkt selbst aus (Core 1.3.9, ein Repository): kommt mit dessen Update, wird nicht
   * geladen - der Store schaltet es nur ein und aus.
   */
  bundled?: boolean;
  /** Ein- oder ausgeschaltet, wenn installiert. */
  enabled?: boolean | null;
  /** Woher es kommt - für alles, was nicht zum Produkt gehört („Community“). */
  origin?: StoreOrigin;
}

/** Die Herkunft eines Eintrags: eine Quelle (Katalog, Git), hochgeladen, vom Betreiber. */
export interface StoreOrigin {
  kind: 'builtin' | 'catalog' | 'git' | 'upload' | 'env' | 'unknown';
  /** Kennung der Quelle, wo es eine gibt. */
  source?: string;
  label?: string;
  url?: string;
}

/**
 * Was nach einer Aktion geschieht:
 *
 * - `restart`: ein Auftrag des Installers - der Store verfolgt ihn (`jobId`),
 *   die App startet am Ende neu
 * - `task`: eine Aufgabe auf dem Server - sie läuft weiter, ohne Neustart
 * - `done`: erledigt
 */
export interface StoreActionResult {
  follow: 'restart' | 'task' | 'done';
  message: string;
  jobId?: string;
  taskId?: string | null;
}

export interface StoreSource {
  /** Weltweit eindeutig, mit dem Modul vorn: `store.modulstack`, `libreworkspace.apps`. */
  id: string;
  label: string;
  /** Welche Arten sie liefert - für die Rubriken. */
  kinds: StoreKind[];
  load: () => Promise<StoreItem[]>;
  install: (item: StoreItem, options?: { force?: boolean }) => Promise<StoreActionResult>;
  update?: (item: StoreItem) => Promise<StoreActionResult>;
  uninstall?: (item: StoreItem) => Promise<StoreActionResult>;
  /** Öffnen, was installiert ist - eine App, ein Fenster. */
  open?: (item: StoreItem) => void;
  /**
   * Wie weit eine Aufgabe ist (`follow: 'task'`) - der Store fragt alle paar
   * Sekunden und zeigt Stufe, aktuellen Schritt und Protokoll.
   */
  watch?: (taskId: string) => Promise<StoreTaskState>;
  /** Die laufende Aufgabe zu einem Eintrag (`state: 'busy'`), etwa nach dem Neuladen. */
  taskFor?: (item: StoreItem) => Promise<string | null>;
  /**
   * Eine eigene Oberfläche statt `install`/`uninstall` - etwa das App-Fenster
   * mit Rückfrage und Fortschritt, wie die Quelle es auch anderswo zeigt. Der
   * Store verfolgt danach über `taskFor`, was dort gestartet wird.
   */
  present?: (item: StoreItem, action: 'install' | 'uninstall') => void;
  /** Ein Hinweis für den Kopf des Stores, etwa „Aufgaben werden nicht ausgeführt“. */
  notice?: () => Promise<string | null>;
}

/** Der Stand einer Installation auf dem Server, so wie der Store ihn zeigt. */
export interface StoreTaskState {
  status: 'queued' | 'running' | 'done' | 'failed';
  /** Was gerade passiert - etwa die letzte Zeile des Protokolls. */
  step?: string;
  log?: string;
  /** Wartet ungewöhnlich lange - der Server führt wohl gerade keine Aufgaben aus. */
  stalled?: boolean;
}

/** Die letzte aussagekräftige Zeile eines Protokolls - als „was gerade passiert“. */
export function lastStep(log: string | undefined | null): string {
  const lines = (log ?? '')
    .split('\n')
    .map((l) => l.replace(/\x1b\[[0-9;]*m/g, '').trim())
    .filter((l) => l && !/^[-=*#_.\s]+$/.test(l));
  const last = lines.at(-1) ?? '';
  return last.length > 140 ? `${last.slice(0, 137)}…` : last;
}

/** Eine Quelle mit dem Modul, das sie angemeldet hat. */
export interface RegisteredStoreSource extends StoreSource {
  module: string;
}

export class StoreSourceError extends Error {}

/**
 * Eine Aktion braucht eine Rückfrage - etwa „zu wenig Arbeitsspeicher,
 * trotzdem installieren?“. Der Store fragt und ruft `install` noch einmal mit
 * `{ force: true }` auf.
 */
export class StoreConfirmError extends Error {
  constructor(
    message: string,
    readonly confirmLabel: string,
    readonly details: string[] = []
  ) {
    super(message);
    this.name = 'StoreConfirmError';
  }
}

/** Die Quellen aller Module zu einer Liste - laut bei Doppelten und ohne Modulnamen vorn. */
export function collectStoreSources(
  entries: { id: string; storeSources?: StoreSource[] }[]
): RegisteredStoreSource[] {
  const seen = new Map<string, string>();
  const out: RegisteredStoreSource[] = [];
  for (const entry of entries) {
    for (const source of entry.storeSources ?? []) {
      const other = seen.get(source.id);
      if (other) throw new StoreSourceError(`Die Store-Quelle "${source.id}" ist schon von "${other}" angemeldet.`);
      if (!source.id.startsWith(`${entry.id}.`)) {
        throw new StoreSourceError(`Die Store-Quelle "${source.id}" muss mit dem Modulnamen beginnen: "${entry.id}.…".`);
      }
      seen.set(source.id, entry.id);
      out.push({ ...source, module: entry.id });
    }
  }
  return out;
}

/** Ein Eintrag mit seiner Quelle - so rechnet der Store. */
export interface SourcedItem extends StoreItem {
  source: string;
}

/** Wonach der Store filtert. */
export interface StoreFilter {
  kind: StoreKind | 'all';
  query: string;
  category: string | null;
  view: 'discover' | 'installed' | 'updates';
}

const STATE_ORDER: Record<StoreState, number> = { update: 0, busy: 1, available: 2, installed: 3, blocked: 4 };

/** Filtern und ordnen: Updates zuerst, dann was man holen kann, dann Installiertes. */
export function filterItems(items: SourcedItem[], filter: StoreFilter): SourcedItem[] {
  const q = filter.query.trim().toLowerCase();
  return items
    .filter((i) => filter.kind === 'all' || i.kind === filter.kind)
    .filter((i) => !filter.category || i.category === filter.category)
    .filter((i) =>
      filter.view === 'installed'
        ? i.installedVersion != null || i.state === 'installed' || i.state === 'update'
        : filter.view === 'updates'
          ? i.state === 'update'
          : true
    )
    .filter(
      (i) =>
        !q ||
        [i.label, i.summary, i.description, i.category, i.author, i.key]
          .filter(Boolean)
          .some((t) => String(t).toLowerCase().includes(q))
    )
    .sort((a, b) => STATE_ORDER[a.state] - STATE_ORDER[b.state] || a.label.localeCompare(b.label, 'de'));
}

/** Die Kategorien, die vorkommen - für die Chips. */
export function categoriesOf(items: StoreItem[]): string[] {
  return [...new Set(items.map((i) => i.category).filter((c): c is string => Boolean(c)))].sort((a, b) =>
    a.localeCompare(b, 'de')
  );
}

/** `1.2.10` > `1.2.9` - die Versionen im Katalog sind `X.Y.Z`. */
export function compareVersions(a: string, b: string): number {
  const pa = a.split('.').map(Number);
  const pb = b.split('.').map(Number);
  for (let i = 0; i < 3; i++) {
    const d = (pa[i] ?? 0) - (pb[i] ?? 0);
    if (d) return d;
  }
  return 0;
}
