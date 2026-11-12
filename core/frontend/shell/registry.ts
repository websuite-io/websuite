import type { Component } from 'svelte';
import type { SideGroup } from './sideList';
import type { ModuleSettingsContribution } from '#core/platform/moduleSettings.ts';
import type { WidgetDefinition, WidgetMove } from './widgets';
import type { BlockDefinition } from '../editor/blocks.ts';
import type { WindowDefinition } from './windows';
import type { StoreSource } from './store';
import type { Locale, Messages } from '#core/i18n/translate.ts';
import type { SetupStepDefinition } from './setupSteps';
import type { OnboardingStepDefinition } from './onboarding';

/**
 * Welche Module es gibt und wo sie in der Navigation stehen.
 *
 * Das Gegenstück zu `core/backend/registry/`, mit demselben Namen und
 * derselben Haltung: die Plattform kennt ihre Module nicht, die Module melden
 * sich bei ihr. Vorher war die Navigation literales Markup - drei `goto()` im
 * Avatar-Menü, zwei davon fachlich.
 *
 * Hier steht nur das Rechenbare: die Form eines Eintrags, die Prüfung auf
 * Doppelnamen, die Reihenfolge, die Übersetzung des Manifests. Das Halten der
 * Liste steht in `registry.svelte.ts`. Dieselbe Teilung wie bei
 * `platform/settingsDraft.ts` gegen `platform/settingsDraft.svelte.ts` - und aus
 * demselben handfesten Grund: ein `$state`-Modul lässt sich unter
 * `environment: 'node'` nicht übersetzen, also wäre alles, was dort steht,
 * ungeprüft.
 */

/**
 * Die Symbolnamen, die ein Modul wählen darf.
 *
 * **Namen, keine Komponenten.** Ein Plugin liefert `manifest.json` und kann
 * darin keine Svelte-Komponente mitschicken; die Seitenleiste braucht das
 * Symbol ausserdem, *bevor* das Bündel geladen ist - der Eintrag kommt aus dem
 * Manifest, das Bündel erst beim Öffnen. Also ein String, den der Core auflöst.
 *
 * Die Namen sind die von Lucide, weil `lucide-svelte` ohnehin im Core liegt und
 * Plugin-Autoren diese Namen schon kennen. Die Liste ist bewusst eine Auswahl
 * und keine Öffnung auf alle 1.500: was hier nicht steht, erzeugt kein CSS und
 * keinen Import, und die Liste ist der veröffentlichte Teil des Vertrags.
 *
 * `ICONS` in `icons.ts` ist als `Record<IconName, …>` getippt - wer hier etwas
 * hinzufügt, bekommt von `npm run check` gesagt, dass dort die Zuordnung fehlt.
 */
export const ICON_NAMES = [
  'Banknote',
  'BookOpen',
  'Box',
  'Briefcase',
  'Building2',
  'Calendar',
  'ChartColumn',
  'Clock',
  'Cloud',
  'Database',
  'File',
  'FileText',
  'Folder',
  'Globe',
  'Heading1',
  'Heading2',
  'Heading3',
  'Headphones',
  'Image',
  'Inbox',
  'Info',
  'Kanban',
  'KeyRound',
  'Link',
  'List',
  'ListChecks',
  'ListOrdered',
  'Mail',
  'MessageSquare',
  'Mic',
  'Minus',
  'MousePointerClick',
  'Package',
  'Palette',
  'Phone',
  'Puzzle',
  'Quote',
  'Receipt',
  'Server',
  'Settings',
  'Sparkles',
  'Star',
  'Tag',
  'Ticket',
  'Timer',
  'Type',
  'Users',
  'Video',
  'Volume2',
  'Workflow',
  'Wrench'
] as const;

export type IconName = (typeof ICON_NAMES)[number];

/** Was ein unbekannter Name wird. Neutral mit Absicht: es soll nichts behaupten. */
export const FALLBACK_ICON: IconName = 'Box';

export function isIconName(value: unknown): value is IconName {
  return typeof value === 'string' && (ICON_NAMES as readonly string[]).includes(value);
}

/**
 * Den Namen aus dem Manifest annehmen - oder ersetzen.
 *
 * Absichtlich weich, im Unterschied zu `id` und `version`, die
 * `core/backend/installer/manifest.py` hart abweist. Ein Symbol ist Schmuck: ein falscher Name
 * darf ein Plugin nicht an der Installation hindern, sonst scheitert jemand an
 * einem Tippfehler in einer Dekoration. Ein neutrales Kästchen sagt genug.
 *
 * Dass die Liste hier und nicht im Backend steht, hat denselben Grund: nur das
 * Frontend weiss, welche Symbole es überhaupt zeichnen kann.
 */
export function iconName(value: unknown): IconName {
  return isIconName(value) ? value : FALLBACK_ICON;
}

/** Ein Untereintrag - eine Seite innerhalb eines Moduls. */
export interface ModuleChild {
  /** Darf ein Schlüssel sein (`crm.nav.leads`) - gezeigt wird er mit `t()`. */
  label: string;
  href: string;
}

export interface ModuleEntry {
  /** Die Kennung aus dem Manifest - zugleich Django-App-Label und URL-Teil. */
  id: string;
  label: string;
  /**
   * Ein Satz für die Modulübersicht. Leer ist erlaubt - dann steht dort nur der Name.
   * Darf ein Schlüssel sein (`crm.description`) - gezeigt wird er mit `t()`.
   */
  description?: string;
  icon: IconName;
  /** Ein eigenes Logo (Einstellungen → Module und Apps) - geht vor `icon`. Setzt nur `applyLook`. */
  image?: string;
  /**
   * Wohin der Eintrag führt.
   *
   * Jedes Modul steht unter seinem eigenen Namen (`/scripts`, `/crm`) - auch
   * ein installiertes, denn seit Core 1.0 wird es mit dem Core zusammen gebaut
   * und bringt seine Routen in `modules/<name>/routes/` mit. `/m/<id>` bleibt
   * dem Laden zur Laufzeit vorbehalten (`fromManifest` unten), das 1.0 bewusst
   * nicht baut.
   */
  href: string;
  /** Kleiner steht weiter oben. Gleichstand entscheidet die Reihenfolge der Anmeldung. */
  order: number;
  /** Untereinträge, unter dem Modul sichtbar, sobald es aktiv ist. */
  children?: ModuleChild[];
  /**
   * Eingebaut oder zur Laufzeit geladen.
   *
   * Nur für die Oberfläche („dieses Modul lässt sich deinstallieren"), nicht
   * für die Navigation: dort sehen beide gleich aus, und genau das ist der Sinn
   * des `href`-Feldes.
   */
  builtin?: boolean;
  /**
   * Ein eigener Reiter auf der Einstellungsseite - Felder, Abschnitte und die
   * Komponente, die sie zeichnet. Die Seite kennt die Felder nicht; sie rechnet
   * mit dieser Beschreibung.
   */
  settings?: ModuleSettingsContribution;
  /**
   * Wie die Tabellen dieses Moduls in der Sicherung heissen - `script_sections`
   * wird „Abschnitte". Ohne Eintrag steht der Tabellenname da. Die Werte
   * dürfen Schlüssel sein (`crm.backup.leads`) - gezeigt werden sie mit `t()`.
   */
  backupLabels?: Record<string, string>;
  /**
   * `app` (Vorgabe) erscheint im App-Menü und auf der Übersicht; `system` ist
   * ein Teil der Hülle - etwa das Dashboard - und erscheint dort nicht. Ein
   * System-Modul braucht kein `href`; es zeigt sich über `slots`. `portal` sind Seiten
   * für Portal-Konten (Kunden, Core 1.3): nicht im App-Menü, und ein Portal-Konto sieht
   * nur sie - die Hülle leitet es nach `href`.
   */
  kind?: 'app' | 'system' | 'portal';
  /**
   * Teile der Hülle, die dieses Modul stellt. Ist ein Steckplatz frei, zeichnet
   * der Core einen schlichten Ersatz.
   */
  slots?: Partial<Record<SlotName, SlotLoader>>;
  /**
   * Beiträge zu Seiten **anderer** Module, unter einem Namen, den jenes Modul anbietet
   * (`crm.organization`: unten auf der Seite einer Organisation). Der Core vermittelt -
   * das anbietende Modul kennt die beitragenden nicht, und umgekehrt importiert keins das
   * andere. Die Komponente bekommt die Props, die die Seite an dieser Stelle hergibt.
   */
  contributions?: Record<string, ContributionLoader>;
  /**
   * Spalten und Filter für Listen **anderer** Module, unter dem Namen, den jene Liste anbietet
   * (`crm.leads`: die Lead-Liste). Wie `contributions`, nur als Beschreibung statt Komponente -
   * die Liste zeigt den Wert als Spalte und filtert am Server danach.
   */
  listFields?: Record<string, ListField[]>;
  /** Widgets, die ein Dashboard zeigen kann - siehe `widgets.ts`. */
  widgets?: WidgetDefinition[];
  /** Widgets dieses Moduls, die es nicht mehr gibt, und wohin sie gezogen sind - siehe `widgets.ts`. */
  widgetMoves?: WidgetMove[];
  /** Blöcke für den Blockeditor (`learn.quiz`) - siehe `core/frontend/editor/blocks.ts`. */
  blocks?: BlockDefinition[];
  /** Fensterarten, die ein Desktop zeichnen kann - siehe `windows.ts`. */
  windows?: WindowDefinition[];
  /**
   * Eine Erweiterung nennt hier ihr Modul (`dashboard` für `dashboard.zitat`).
   * Sie meldet sich mit `kind: 'system'` an, erscheint also nicht im App-Menü,
   * und gilt nur, solange der Server sie und ihr Modul als eingeschaltet meldet.
   */
  extends?: string;
  /**
   * Die Einstellungsseite des Moduls (`/crm/einstellungen`). Dort zeigt es seine Erweiterungen
   * mit Schalter (`ModuleExtensions.svelte`); Einstellungen → Module verweist dann nur hierher.
   * Ohne Seite schaltet man die Erweiterungen unter Einstellungen → Module.
   */
  settingsHref?: string;
  /**
   * Adressen, die einer Erweiterung gehören (`/crm/nocodb`) - ihre Seiten liegen in
   * `extensions/<name>/routes/` und erscheinen unter dem Modul. Ist sie aus, zeigt die Hülle dort
   * den Hinweis statt der Seite (`activeExtension`). Ein Teil `*` steht für einen beliebigen
   * Abschnitt der Adresse (etwa die Kennung eines Skripts vor `/video`), wie bei `help`.
   */
  pages?: string[];
  /**
   * Nur `kind: 'portal'`: die Kontoseite des Portals - der oberste Eintrag im Menü oben rechts führt
   * dorthin (für das Team: Einstellungen → Konto).
   */
  accountHref?: string;
  /**
   * Gruppen für die Seitenleiste eines anderen Moduls, je Modul eine Funktion (`{ crm: () => [...] }`) -
   * etwa die gespiegelten NocoDB-Tabellen im CRM. Eine Funktion, damit sie reaktiv sein kann; das
   * Layout des Moduls holt sie mit `modules.sideGroups('crm')`. Nur solange der Eintrag an ist.
   */
  sideGroups?: Record<string, () => SideGroup[]>;
  /** Was dieses Modul im Store anbietet - siehe `store.ts`. */
  storeSources?: StoreSource[];
  /**
   * Diese App installiert andere (der Store). Der App-Umschalter zeigt sie als
   * „+“ am Ende statt zwischen den Apps - wie „App Store“ in Nextcloud.
   */
  appStore?: boolean;
  /**
   * Diese App zeigt die Doku (das Modul „Doku“) und öffnet eine Seite mit `?seite=<pfad>` - „Mehr“
   * unter „Neu in …“ führt dorthin. Ohne eine solche App gibt es den Link nicht; der Core nennt
   * kein Modul beim Namen.
   */
  docsViewer?: boolean;
  /**
   * Hilfe-Verweis je Modul (Core 1.3.8): Adresse der App -> Seite der Nutzer-Hilfe in der Doku
   * (`module/skript/hilfe/`, mit `#anker`). Schlüssel sind Pfade; ein Stern steht für einen
   * Abschnitt des Pfads (etwa die Kennung eines Skripts). Es gilt der längste passende Pfad. Das „?“ in der Kopfzeile öffnet die
   * Seite in der App, die die Doku zeigt (`docsViewer`).
   */
  help?: Record<string, string>;
  /**
   * Seiten, die ohne Anmeldung gehen - etwa die Einrichtung, solange der Server
   * unkonfiguriert ist. Ganze Adressen unter dem eigenen `href`
   * (`/libreworkspace/einrichtung`); darunter liegende Seiten gehören dazu. Die
   * Seite ruft dann kein `requireUser()`, und ihre Endpunkte meldet das Modul im
   * Backend mit `register_router(..., public=True)` an - gesperrt wird dort,
   * nicht hier.
   */
  public?: string[];
  /**
   * Die Texte des Moduls je Sprache, für `t()` - Schlüssel nur unter der
   * eigenen Kennung (`crm.leads.title`). Deutsch ist die Vorgabe; fehlt ein
   * englischer Text, steht der deutsche da. Siehe `docs/frontend/sprachen.md`.
   */
  messages?: Partial<Record<Locale, Messages>>;
  /**
   * Texte ersetzen, auch die des Core - nur eine Erweiterung des Produkts
   * (`products/<produkt>/extensions/<name>/`, Kennung `<produkt>.<name>`): „Mit Libre Workspace
   * anmelden“ statt des allgemeinen Textes. Der Schlüssel muss es geben. Siehe
   * `docs/roadmap/v1-3-2/core-und-websuite.md`, Stufe 2.
   */
  overrides?: Partial<Record<Locale, Messages>>;
  /** Schritte in der Einrichtung (`/einrichtung`) - siehe `setupSteps.ts`. */
  setupSteps?: SetupStepDefinition[];
  /** Die ersten Schritte im Onboarding (Core 1.3.8) - siehe `onboarding.ts`. */
  onboarding?: OnboardingStepDefinition[];
}

/**
 * Die Steckplätze der Hülle.
 *
 * - `home`: die Startseite unter `/dashboard`
 * - `header-start`: in der Kopfzeile gleich rechts vom App-Knopf
 * - `header-end`: in der Kopfzeile vor Helligkeit und Konto
 * - `overlay`: über dem Seiteninhalt, unter der Kopfzeile - die Fensterebene
 * - `floating`: unten rechts über allem, auch über den Fenstern - etwa ein runder Knopf, der ein
 *   Popover öffnet (der Chat der KI). Nur für das Team, nicht im Portal und nicht in einem Fenster.
 *   Mehrere Module stehen übereinander, nach `order`.
 * - `login`: auf der Anmeldeseite unter der Karte, vor der Anmeldung - ein Modul zeigt dort einen
 *   Hinweis (die Zugänge einer Demo). Mehrere stehen übereinander. Die Komponente darf nur
 *   öffentliche Endpunkte rufen.
 */
export type SlotName = 'home' | 'header-start' | 'header-end' | 'overlay' | 'floating' | 'login';

/** Eine Komponente für einen Steckplatz - erst geladen, wenn sie gebraucht wird. */
export type SlotLoader = () => Promise<{ default: Component }>;
/** Ein Beitrag bekommt die Props, die die Seite an ihrem Platz durchreicht (`Contributions.svelte`). */
// eslint-disable-next-line @typescript-eslint/no-explicit-any
export type ContributionLoader = () => Promise<{ default: Component<any> }>;

/**
 * Ein Feld, das ein Modul einer Liste beisteuert. Der Wert steht in der Zeile unter `column`
 * - meist in einer JSON-Spalte der Liste (`attributes.kampagnen.utm_campaign`), die ihr Modul
 * dafür freigibt (`json_filter`) und die das beitragende Modul über `public/` füllt.
 */
export interface ListField {
  /** Spalten-Id und Schlüssel des Filters in der Adresse - eindeutig in der Liste. */
  key: string;
  /** Schlüssel für `t()`. */
  label: string;
  /** Wo der Wert steht: `spalte` oder `json-spalte.schlüssel`. */
  column: string;
  /** `text` (Vorgabe): Filter „enthält“; `none`: nur Spalte. */
  filter?: 'text' | 'none';
  /**
   * Feste Werte mit Namen (Schlüssel für `t()`) - die Spalte zeigt den Namen statt des Werts, der
   * Filter ist eine Auswahl statt „enthält“. Etwa der Stand im Kunden-Portal (`registered`, `invited`).
   */
  options?: { value: string; label: string }[];
}

/** Die Felder für eine Liste, in der Reihenfolge der Einträge - mit dem Modul, das sie stellt. */
export function collectListFields(entries: ModuleEntry[], name: string): (ListField & { module: string })[] {
  return entries.flatMap((e) => (e.listFields?.[name] ?? []).map((field) => ({ ...field, module: e.id })));
}

/** Der Wert eines Felds in einer Zeile: `attributes.kampagnen.utm_campaign` greift in die JSON-Spalte. */
export function listFieldValue(row: Record<string, unknown>, column: string): string {
  const [head, ...rest] = column.split('.');
  const value = rest.length ? (row[head] as Record<string, unknown> | null | undefined)?.[rest.join('.')] : row[head];
  return value == null ? '' : String(value);
}

/** Die Gruppen anderer Einträge für die Seitenleiste eines Moduls, in der Reihenfolge der Einträge. */
export function collectSideGroups(entries: ModuleEntry[], module: string): SideGroup[] {
  return entries.flatMap((e) => e.sideGroups?.[module]?.() ?? []).filter((g) => g.items.length > 0);
}

/** Die Beiträge zu einem Platz auf einer Modulseite, in der Reihenfolge der Einträge. */
export function collectContributions(entries: ModuleEntry[], name: string): { id: string; load: ContributionLoader }[] {
  return entries.flatMap((e) => (e.contributions?.[name] ? [{ id: e.id, load: e.contributions[name] }] : []));
}

export function isApp(entry: Pick<ModuleEntry, 'kind'>): boolean {
  return (entry.kind ?? 'app') === 'app';
}

/** Ein Portal-Konto (`portal` in `/api/auth/me`) gehört auf die Seite seines Moduls. */
export function portalHome(entries: ModuleEntry[], user: { portal?: { module: string } | null } | null): string | null {
  const module = user?.portal?.module;
  if (!module) return null;
  return entries.find((e) => e.id === module && e.kind === 'portal')?.href ?? '/login';
}

/** Die Kontoseite des Portals eines Kontos - `null` für das Team oder ein Portal ohne eigene. */
export function portalAccount(entries: ModuleEntry[], user: { portal?: { module: string } | null } | null): string | null {
  const module = user?.portal?.module;
  if (!module) return null;
  return entries.find((e) => e.id === module && e.kind === 'portal')?.accountHref ?? null;
}

/**
 * Die Kundenansicht eines Team-Kontos (`preview` in `/api/auth/me`, `platform/portal.py`): die Seite
 * des Portals, wenn die Adresse darin liegt und für dieses Portal gerade eine Vorschau läuft - sonst
 * `null`. Nur dort zeigt die Hülle den Rahmen des Portals; jede andere Seite bleibt die des Teams.
 */
export function previewHome(
  entries: ModuleEntry[],
  user: { portal?: { module: string } | null; preview?: string[] | null } | null,
  pathname: string
): string | null {
  if (!user || user.portal || !Array.isArray(user.preview)) return null;
  for (const module of user.preview) {
    const href = entries.find((e) => e.id === module && e.kind === 'portal')?.href;
    if (href && (pathname === href || pathname.startsWith(href + '/'))) return href;
  }
  return null;
}

/** Darf ein Portal-Konto diese Adresse sehen? Nur die Seiten seines Portals, Anmeldung und Passwort. */
export function portalAllows(home: string, pathname: string): boolean {
  return (
    pathname === home ||
    pathname.startsWith(home + '/') ||
    pathname === '/login' ||
    pathname === '/login/link' ||
    pathname === '/passwort'
  );
}

export class ModuleRegistryError extends Error {}

/** Die Vorgabe, wenn das Manifest keine Reihenfolge nennt: hinter allem Benannten. */
export const DEFAULT_ORDER = 100;

/**
 * Einen Eintrag zur Liste hinzufügen - oder laut scheitern.
 *
 * Gibt eine **neue** Liste zurück, statt zu verändern: so bleibt die Funktion
 * prüfbar, und der Store entscheidet selbst, wann er zuweist.
 *
 * Laut statt leise, wie `RegistryError` im Backend: zwei Module mit derselben
 * Kennung wären zwei Module, die sich dieselben Tabellen und dieselbe URL
 * teilen. Das stillschweigend zu erlauben, hiesse, den Fehler auf den Tag zu
 * verschieben, an dem Daten fehlen.
 */
export function withModule(entries: ModuleEntry[], entry: ModuleEntry, product = ''): ModuleEntry[] {
  // Texte des Core ersetzen darf nur das Produkt - über seine Erweiterungen (`<produkt>.<name>`).
  if (entry.overrides && !(product && entry.id.startsWith(product + '.'))) {
    throw new ModuleRegistryError(
      `"${entry.id}" kann keine Texte ersetzen - das dürfen nur Erweiterungen des Produkts${product ? ` („${product}.…“)` : ''}.`
    );
  }
  if (entries.some((e) => e.id === entry.id)) {
    throw new ModuleRegistryError(`Das Modul "${entry.id}" ist schon angemeldet.`);
  }
  // Nur die eigenen Seiten - sonst gäbe ein Modul `/settings` frei.
  for (const pfad of entry.public ?? []) {
    if (!entry.href || !(pfad === entry.href || pfad.startsWith(entry.href + '/'))) {
      throw new ModuleRegistryError(
        `Das Modul "${entry.id}" kann "${pfad}" nicht freigeben - nur Seiten unter "${entry.href}".`
      );
    }
  }
  // Texte nur unter der eigenen Kennung - sonst überschriebe ein Modul die des Core.
  for (const texts of Object.values(entry.messages ?? {})) {
    const fremd = Object.keys(texts ?? {}).find((key) => !key.startsWith(entry.id + '.'));
    if (fremd) {
      throw new ModuleRegistryError(
        `Das Modul "${entry.id}" kann den Text "${fremd}" nicht anmelden - nur "${entry.id}.…".`
      );
    }
  }
  return [...entries, entry];
}

/** Geht diese Adresse ohne Anmeldung? Siehe `ModuleEntry.public`. */
export function isPublicPath(entries: ModuleEntry[], pathname: string): boolean {
  return entries.some((entry) =>
    (entry.public ?? []).some((pfad) => pathname === pfad || pathname.startsWith(pfad + '/'))
  );
}

/**
 * Die Reihenfolge der Leiste.
 *
 * Nach `order`, bei Gleichstand nach der Reihenfolge der Anmeldung - `sort` ist
 * in modernem JavaScript stabil, also bleibt das ohne Zutun erhalten.
 */
/**
 * Eigener Name und eigenes Symbol aus Einstellungen → Module und Apps über den Eintrag legen.
 * Leeres bleibt beim Mitgelieferten; ein unbekannter Symbolname auch.
 */
export function applyLook(
  entry: ModuleEntry,
  look: { label?: string; icon?: string; image?: string } | undefined
): ModuleEntry {
  if (!look) return entry;
  return {
    ...entry,
    label: look.label?.trim() || entry.label,
    icon: isIconName(look.icon) ? look.icon : entry.icon,
    image: look.image || undefined
  };
}

export function sortModules(entries: ModuleEntry[]): ModuleEntry[] {
  return [...entries].sort((a, b) => a.order - b.order);
}

/**
 * Welcher Eintrag zu dieser Adresse gehört.
 *
 * Der längste passende Präfix gewinnt. Ohne das würde `/scripts` auch für
 * `/scripts-archiv` greifen - deshalb der Vergleich gegen `href + '/'` und
 * nicht gegen `href` allein -, und ein Modul unter `/m` würde jedes Modul
 * markieren, dessen Pfad darunter beginnt.
 */
export function activeModule(entries: ModuleEntry[], pathname: string): ModuleEntry | null {
  let treffer: ModuleEntry | null = null;
  for (const entry of entries) {
    // Ein System-Modul hat keine eigene Adresse - sein leeres `href` passte sonst überall.
    if (entry.kind === 'system' || !entry.href) continue;
    if (pathname === entry.href || pathname.startsWith(entry.href + '/')) {
      if (!treffer || entry.href.length > treffer.href.length) treffer = entry;
    }
  }
  return treffer;
}

/** Die Erweiterung, der diese Adresse gehört (`pages`, längster Präfix) - oder `null`. */
export function activeExtension(entries: ModuleEntry[], pathname: string): ModuleEntry | null {
  let treffer: { entry: ModuleEntry; length: number } | null = null;
  for (const entry of entries) {
    if (!entry.extends) continue;
    for (const page of entry.pages ?? []) {
      // `*` steht für einen Abschnitt (Core 1.3.8, `scripts.video` unter `/scripts/<id>/video`).
      const passt = page.includes('*')
        ? helpPathMatches(page, pathname)
        : pathname === page || pathname.startsWith(page + '/');
      if (passt && (!treffer || page.length > treffer.length)) {
        treffer = { entry, length: page.length };
      }
    }
  }
  return treffer?.entry ?? null;
}

/**
 * Welcher Untereintrag eines Moduls zu dieser Adresse gehört - für die Reiter
 * in der Kopfzeile.
 *
 * Wie bei `activeModule` gewinnt der längste passende Präfix: `/crm/lead/7`
 * gehört zu „Leads" (`/crm`), `/crm/organisationen` zu „Organisationen". Eine
 * Adresse, die zu keinem passt - `/scripts/abc` -, markiert keinen.
 */
export function activeChild(entry: ModuleEntry, pathname: string): ModuleChild | null {
  let treffer: ModuleChild | null = null;
  for (const kind of entry.children ?? []) {
    if (pathname === kind.href || pathname.startsWith(kind.href + '/')) {
      if (!treffer || kind.href.length > treffer.href.length) treffer = kind;
    }
  }
  return treffer;
}

/** Ein `nav`-Eintrag, wie er im Manifest steht - ungeprüft, so wie er ankommt. */
export interface ManifestNavEntry {
  label?: unknown;
  icon?: unknown;
  path?: unknown;
  order?: unknown;
}

/**
 * Ein Manifest, so wie es ankommt.
 *
 * Jedes Feld `unknown`, weil jedes Feld aus fremdem JSON stammt. Die
 * tragenden Teile - `id`, `version`, `apiVersion`, `svelte` - hat
 * `core/backend/installer/manifest.py` längst geprüft und ein Paket sonst gar nicht installiert;
 * was hier ankommt, ist der Rest, und der betrifft nur die Darstellung.
 */
export interface Manifest {
  name?: unknown;
  description?: unknown;
  nav?: unknown;
}

/** Führende und folgende Schrägstriche weg - `""`, `"/"` und `"lead/"` sind dasselbe gemeint. */
function trimPath(value: unknown): string {
  return typeof value === 'string' ? value.replace(/^\/+|\/+$/g, '') : '';
}

function trimLabel(value: unknown): string {
  return typeof value === 'string' ? value.trim() : '';
}

function toOrder(value: unknown): number {
  return typeof value === 'number' && Number.isFinite(value) ? value : DEFAULT_ORDER;
}

/**
 * Aus dem Manifest eines geladenen Plugins einen Eintrag machen.
 *
 * Die Regel, in einem Satz: **der `nav`-Eintrag mit leerem `path` ist das Modul
 * selbst, alle anderen sind seine Untereinträge.** Nennt das Manifest keinen
 * leeren Pfad, steht der `name` des Plugins oben und die Liste hängt vollständig
 * darunter - so bleibt `/m/<id>` immer erreichbar, auch wenn das Manifest es
 * nicht aufführt. Der Lader bedient diesen Pfad ohnehin.
 *
 * `order` ist das Kleinste, was im `nav` steht: ein Modul steht so weit oben wie
 * sein vorderster Eintrag.
 *
 * **Bei gleichem Pfad gewinnt der vordere Eintrag.** `trimPath` macht `"lead"`
 * und `"/lead/"` zum selben Pfad, und zwei Einträge mit demselben Pfad hätten
 * dieselbe Adresse. In `{#each … (kind.href)}` ist diese Adresse der Schlüssel;
 * zwei gleiche Schlüssel sind im Entwicklungsbau ein harter Fehler
 * (`each_key_duplicate`) und im Produktionsbau eine falsche Zuordnung. Ein
 * Manifest soll das nicht schreiben, aber es darf daran nicht die Oberfläche
 * zerlegen - also wird entdoppelt, nach `order` und bei Gleichstand nach der
 * Reihenfolge im Manifest. Ein **zweiter** Eintrag mit leerem Pfad fällt
 * demselben Grundsatz zum Opfer: er zeigte auf das Modul selbst.
 *
 * **Noch ohne Aufrufer.** Gedacht für das Laden zur Laufzeit (`/m/<id>`), das
 * Core 1.0 zugunsten des gemeinsamen Bauens zurückgestellt hat - siehe
 * `docs/roadmap/v1-0/plugins.md`. Die Funktion bleibt, weil sie geprüft ist und
 * der Weg offen bleiben soll.
 *
 * **Die Kennung ist ein eigener Parameter und kommt nicht aus dem Manifest.**
 * Sie ist der Ordnername, unter dem das Modul installiert ist - und damit
 * dasselbe wie das Django-App-Label und der Tabellenpräfix. Geprüft wird sie an
 * der Türschwelle (`core/backend/installer/manifest.py`), und der Installer
 * legt den Ordner unter genau diesem Wert an. Hier noch einmal dem JSON zu
 * glauben hiesse, eine zweite Wahrheit zuzulassen - und zwar die ungeprüfte.
 *
 * Diese Funktion ist der Grund, warum `icon` ein String ist und nicht eine
 * Komponente, und warum `href` absolut ist und nicht relativ - hier, und nur
 * hier, wird aus Kennung und `path` eine Adresse.
 */
export function fromManifest(id: string, manifest: Manifest | null | undefined): ModuleEntry {
  const nav = Array.isArray(manifest?.nav) ? (manifest.nav as ManifestNavEntry[]) : [];
  const wurzel = nav.find((e) => trimPath(e.path) === '');

  const nachPfad = new Map<string, ModuleChild>();
  for (const e of [...nav].sort((a, b) => toOrder(a.order) - toOrder(b.order))) {
    const pfad = trimPath(e.path);
    if (pfad === '' || nachPfad.has(pfad)) continue;
    nachPfad.set(pfad, {
      label: trimLabel(e.label) || pfad,
      href: `/m/${id}/${pfad}`
    });
  }
  const children = [...nachPfad.values()];

  const description = trimLabel(manifest?.description);

  return {
    id,
    label: trimLabel(wurzel?.label) || trimLabel(manifest?.name) || id,
    ...(description ? { description } : {}),
    icon: iconName(wurzel?.icon ?? nav[0]?.icon),
    href: `/m/${id}`,
    order: nav.length ? Math.min(...nav.map((e) => toOrder(e.order))) : DEFAULT_ORDER,
    ...(children.length ? { children } : {})
  };
}


/** Passt `pathname` zu einem Hilfe-Pfad (ein Stern für einen Abschnitt)? - als Vorsilbe, Abschnitt für Abschnitt. */
export function helpPathMatches(pattern: string, pathname: string): boolean {
  const want = pattern.split('/').filter(Boolean);
  const have = pathname.split('/').filter(Boolean);
  if (want.length > have.length) return false;
  return want.every((part, i) => part === '*' || part === have[i]);
}

/** Die Seite der Nutzer-Hilfe für eine Adresse - aus den `help`-Einträgen, der längste Pfad gewinnt. */
export function helpPageFor(entries: readonly ModuleEntry[], pathname: string): string | null {
  let best: { length: number; page: string } | null = null;
  for (const entry of entries) {
    for (const [pattern, page] of Object.entries(entry.help ?? {})) {
      if (!helpPathMatches(pattern, pathname)) continue;
      const length = pattern.split('/').filter(Boolean).length;
      if (!best || length > best.length) best = { length, page };
    }
  }
  return best?.page ?? null;
}
