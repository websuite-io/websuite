import {
  activeExtension,
  activeModule,
  applyLook,
  collectContributions,
  collectListFields,
  collectSideGroups,
  helpPageFor,
  isPublicPath,
  isApp,
  portalAccount,
  previewHome,
  portalHome,
  sortModules,
  withModule,
  type ModuleEntry,
  type ContributionLoader,
  type ListField,
  type SlotLoader,
  type SlotName
} from './registry';
import type { SideGroup } from './sideList';
import { addMessages, addOverrides, t } from '#core/i18n/i18n.svelte.ts';
import { collectWidgetMoves, collectWidgets, type RegisteredWidget, type WidgetMove } from './widgets';
import { collectBlocks, type RegisteredBlock } from '../editor/blocks.ts';
import { collectSetupSteps, type RegisteredSetupStep } from './setupSteps';
import { collectOnboardingSteps, type RegisteredOnboardingStep } from './onboarding';
import { collectWindows, type RegisteredWindow } from './windows';
import { collectStoreSources, type RegisteredStoreSource } from './store';

/**
 * Die Liste der angemeldeten Module - und sonst nichts.
 *
 * Alles Rechenbare steht in `registry.ts` und ist dort geprüft. Hier liegt nur
 * das `$state`-Feld, weil ein Modul mit Runes unter `environment: 'node'` nicht
 * übersetzt wird und damit alles, was hier stünde, ungeprüft wäre.
 *
 * Die Reihenfolge wird beim Lesen hergestellt, nicht beim Schreiben: so bleibt
 * `register()` eine Zeile, und wer die Liste liest, bekommt sie nie in der
 * Reihenfolge des Zufalls, in der die Module sich gemeldet haben.
 */

function createRegistry() {
  let entries = $state<ModuleEntry[]>([]);

  /**
   * Ob die eingebauten Module schon angemeldet sind.
   *
   * Der Riegel liegt **hier** und nicht in `src/modules.ts`, weil er die Lebensdauer
   * der Liste teilen muss, die er schützt. Lag er dort, kostete ihn jede heisse
   * Ersetzung: Vite tauscht `src/modules.ts` aus - der Riegel steht wieder auf
   * `false` -, lässt `registry.svelte.ts` aber im Modul-Cache des Browsers, weil
   * es nur nach oben zu den Importeuren entwertet. Die Liste hielt `scripts`
   * also noch, der Riegel wusste es nicht mehr, und der zweite Anlauf starb an
   * `ModuleRegistryError` auf leerem Schirm - ein Fehler über einen Zustand, den
   * niemand herbeigeführt hat.
   *
   * Frische Registry, frischer Riegel. Zwischengespeicherte Registry, gesetzter
   * Riegel. Damit kann die Frage „schon angemeldet?" nicht mehr anders ausgehen
   * als die Liste selbst.
   */
  let builtinsAngemeldet = $state(false);
  /** Das laufende Produkt - nur seine Erweiterungen dürfen Texte ersetzen (`overrides`). */
  let produkt = '';

  /**
   * Welche Module der Server als installiert **und** eingeschaltet meldet
   * (`/api/modules`). `null`, solange er nicht geantwortet hat - dann gilt,
   * was angemeldet ist.
   *
   * Angemeldet wird beim Start alles, was im Bündel liegt; ausgeblendet wird
   * hier. So braucht Ein- und Ausschalten keinen Neubau.
   */
  let verfuegbar = $state<Set<string> | null>(null);
  /** Eingeschaltet, aber nicht für die Gruppen dieses Kontos freigegeben. */
  let gesperrt = $state<Set<string>>(new Set());

  /** Eigene Namen und Symbole (Einstellungen → Module und Apps, `/api/looks`). */
  let looks = $state<Record<string, { label?: string; icon?: string; image?: string }>>({});

  /**
   * Der Name in der Sprache, die gilt: `label` darf ein Schlüssel sein (`scripts.module.label`),
   * ein Name ohne Schlüssel bleibt, wie er ist. Eigene Namen aus `/api/looks` gehen danach vor.
   */
  function named(entry: ModuleEntry): ModuleEntry {
    const label = t(entry.label);
    return label === entry.label ? entry : { ...entry, label };
  }

  function sichtbar(entry: ModuleEntry): boolean {
    return verfuegbar === null || verfuegbar.has(entry.id);
  }

  return {
    /** Die eingeschalteten **Apps**, in der Reihenfolge der Leiste - ohne System-Module. */
    get all(): ModuleEntry[] {
      return sortModules(entries.filter((e) => sichtbar(e) && isApp(e))).map((e) => applyLook(named(e), looks[e.id]));
    },

    /** Wie `all`, aber mit den mitgelieferten Namen und Symbolen - für Einstellungen → Module und Apps. */
    get plain(): ModuleEntry[] {
      return sortModules(entries.filter((e) => sichtbar(e) && isApp(e))).map(named);
    },

    /** Die Widgets aller eingeschalteten Module, Apps wie System-Module. */
    get widgets(): RegisteredWidget[] {
      return collectWidgets(sortModules(entries.filter(sichtbar)));
    },

    /** Die Blöcke des Blockeditors: die des Core und die der eingeschalteten Module. */
    get blocks(): RegisteredBlock[] {
      return collectBlocks(sortModules(entries.filter(sichtbar)));
    },

    /** Die Umzüge alter Widgets der eingeschalteten Module. */
    get widgetMoves(): WidgetMove[] {
      return collectWidgetMoves(sortModules(entries.filter(sichtbar)));
    },

    /** Die Schritte der eingeschalteten Module für die Einrichtung. */
    get setupSteps(): RegisteredSetupStep[] {
      return collectSetupSteps(sortModules(entries.filter(sichtbar)));
    },

    /** Die Schritte des Onboardings aller eingeschalteten Module und Erweiterungen. */
    get onboardingSteps(): RegisteredOnboardingStep[] {
      return collectOnboardingSteps(sortModules(entries.filter(sichtbar)));
    },

    /** Die Store-Quellen aller eingeschalteten Module und Erweiterungen. */
    get storeSources(): RegisteredStoreSource[] {
      return collectStoreSources(sortModules(entries.filter(sichtbar)));
    },

    /** Die Fensterarten aller eingeschalteten Module. */
    get windows(): RegisteredWindow[] {
      return collectWindows(sortModules(entries.filter(sichtbar)));
    },

    /** Wer diesen Steckplatz belegt - das erste eingeschaltete Modul, das ihn stellt. */
    slot(name: SlotName): SlotLoader | null {
      return sortModules(entries.filter(sichtbar)).find((e) => e.slots?.[name])?.slots?.[name] ?? null;
    },

    /**
     * Alle, die diesen Steckplatz belegen, nach `order` - für die Kopfzeile,
     * in der mehrere Module etwas nebeneinander zeigen (Taskleiste und Support
     * vom Desktop, die Aufgaben vom Server) und unten rechts (`floating`). `home` und `overlay`
     * bleiben einem.
     */
    slots(name: SlotName): { id: string; load: SlotLoader }[] {
      return sortModules(entries.filter(sichtbar)).flatMap((e) =>
        e.slots?.[name] ? [{ id: e.id, load: e.slots[name] as SlotLoader }] : []
      );
    },

    /**
     * Alle eingeschalteten Beiträge zu einem Platz auf der Seite eines Moduls
     * (`contributions` im Eintrag) - etwa die Tickets einer Organisation im CRM.
     */
    contributions(name: string): { id: string; load: ContributionLoader }[] {
      return collectContributions(sortModules(entries.filter(sichtbar)), name);
    },

    /** Spalten und Filter anderer Module für eine Liste (`listFields` im Eintrag), etwa `crm.leads`. */
    listFields(name: string): (ListField & { module: string })[] {
      return collectListFields(sortModules(entries.filter(sichtbar)), name);
    },

    /** Gruppen anderer Einträge für die Seitenleiste dieses Moduls (`sideGroups` im Eintrag). */
    sideGroups(module: string): SideGroup[] {
      return collectSideGroups(sortModules(entries.filter(sichtbar)), module);
    },

    /** Was der Server meldet - siehe `verfuegbar`. */
    setAvailable(ids: Iterable<string> | null): void {
      verfuegbar = ids === null ? null : new Set(ids);
    },

    /** Was der Server als nicht freigegeben meldet (`allowed: false`). */
    setForbidden(ids: Iterable<string>): void {
      gesperrt = new Set(ids);
    },

    /** Nicht abgeschaltet, sondern für dieses Konto nicht freigegeben? */
    isForbidden(id: string): boolean {
      return gesperrt.has(id);
    },

    /** Wohin ein Portal-Konto gehört - `null` für das Team (Core 1.3). */
    portalHome(user: { portal?: { module: string } | null } | null): string | null {
      return portalHome(entries, user);
    },

    /** Die Seite des Portals, das ein Team-Konto gerade in der Kundenansicht sieht - sonst `null`. */
    previewHome(user: { portal?: { module: string } | null; preview?: string[] | null } | null, pathname: string): string | null {
      return previewHome(entries, user, pathname);
    },

    /** Die Startseiten aller Portale - eine Seite darunter schickt ohne Anmeldung in die des Portals. */
    portalPaths(): string[] {
      return entries.filter((e) => e.kind === 'portal' && e.href).map((e) => e.href);
    },

    /** Die Kontoseite des Portals (`accountHref`) - `null` für das Team. */
    portalAccount(user: { portal?: { module: string } | null } | null): string | null {
      return portalAccount(entries, user);
    },

    /** Ein angemeldetes Modul, auch wenn es abgeschaltet ist - für Symbol und Namen. */
    find(id: string): ModuleEntry | undefined {
      const entry = entries.find((e) => e.id === id);
      return entry && applyLook(named(entry), looks[id]);
    },

    /** Eigener Name und eigenes Symbol einer Kennung - auch für die Apps des Systems. */
    lookOf(id: string): { label?: string; icon?: string; image?: string } | undefined {
      return looks[id];
    },

    /** Was der Server unter `/api/looks` meldet. */
    setLooks(map: Record<string, { label?: string; icon?: string; image?: string }>): void {
      looks = map;
    },

    /** Ist dieses Modul eingeschaltet (oder weiss es noch niemand)? */
    isAvailable(id: string): boolean {
      return verfuegbar === null || verfuegbar.has(id);
    },

    /**
     * Ein Modul anmelden.
     *
     * Wirft bei doppelter Kennung - siehe `withModule`. Dass die Zuweisung erst
     * nach der Prüfung passiert, ist der Grund für die Trennung: schlägt die
     * Prüfung fehl, hat sich die Liste nicht verändert.
     */
    register(entry: ModuleEntry): void {
      entries = withModule(entries, entry, produkt);
      if (entry.messages) addMessages(entry.id, entry.messages);
      if (entry.overrides) addOverrides(entry.id, entry.overrides);
    },

    /**
     * Welches Modul diese Adresse bedient, oder keines - auch ein
     * abgeschaltetes: die Shell zeigt dann einen Hinweis statt der Seite.
     */
    active(pathname: string): ModuleEntry | null {
      const entry = activeModule(entries, pathname);
      // Übersetzt wie `all` - sonst trüge der App-Knopf den Schlüssel (`Apps - scripts.module.label`).
      return entry && applyLook(named(entry), looks[entry.id]);
    },

    /** Die Erweiterung, der diese Adresse gehört (`pages`) - für die Sperre in der Hülle. */
    activeExtension(pathname: string): ModuleEntry | null {
      return activeExtension(entries, pathname);
    },

    /** Die Seite der Nutzer-Hilfe zu dieser Adresse (`help` der eingeschalteten Einträge) - Core 1.3.8. */
    helpFor(pathname: string): string | null {
      return helpPageFor(entries.filter(sichtbar), pathname);
    },

    /** Geht diese Seite ohne Anmeldung (und ohne Freigabe für die Gruppe)? */
    isPublic(pathname: string): boolean {
      return isPublicPath(entries, pathname);
    },

    /** Siehe `builtinsAngemeldet` oben - der Riegel für `registerModules()` in `src/modules.ts`. */
    get builtinsRegistered(): boolean {
      return builtinsAngemeldet;
    },

    markBuiltinsRegistered(): void {
      builtinsAngemeldet = true;
    },

    /** Welches Produkt läuft - gesetzt von `src/modules.ts`, bevor sich etwas anmeldet. */
    setProduct(name: string): void {
      produkt = name;
    }
  };
}

export const modules = createRegistry();
