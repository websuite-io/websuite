import {
  clone,
  defaultSettings,
  dirtyFields,
  dirtySections,
  fromApi,
  isDirty,
  toApi,
  withDiscarded,
  type FieldId,
  type ModuleSettingsSpec,
  type PlatformField,
  type PlatformSettings,
  type SectionId,
  type Settings,
  type SettingsPayload
} from '#core/platform/settingsDraft.ts';

/**
 * Der Entwurf der Einstellungsseite: zwei Kopien und ein Vergleich.
 *
 * `saved` ist, was am Konto steht. `draft` ist, was auf dem Schirm steht. Der
 * Unterschied ist die Antwort auf „hat sich was geändert" - und niemand muss
 * ein Flag pflegen.
 *
 * Das Rechnen steckt in `platform/settingsDraft.ts` und ist dort geprüft;
 * hier steht nur das Halten und das Anwenden. Was „anwenden" heisst, weiss die
 * Seite besser als dieser Store, deshalb hängt es als Rückruf dran: der Store
 * ruft es, wenn er den Entwurf von aussen verändert - beim Verwerfen und beim
 * Laden -, damit die Seite sichtbar zurückschnappt. Genau das ist die richtige
 * Rückmeldung: man sieht, was man wegwirft.
 *
 * Welche Module mitmachen, sagt `configure()` - die Seite reicht die
 * Beschreibungen aus der Registry herein, bevor sie lädt.
 */

export * from '#core/platform/settingsDraft.ts';

function createDraft() {
  let specs: readonly ModuleSettingsSpec[] = [];
  let saved = $state<Settings>(defaultSettings());
  let draft = $state<Settings>(defaultSettings());
  let loaded = $state(false);

  /** Wird gerufen, wenn der Store den Entwurf von aussen gesetzt hat. */
  let onapply: ((settings: Settings) => void) | null = null;

  return {
    get saved() {
      return saved;
    },
    get draft() {
      return draft;
    },
    get loaded() {
      return loaded;
    },

    /** Die Module, deren Einstellungen auf der Seite stehen. Vor `load()`. */
    configure(next: readonly ModuleSettingsSpec[]) {
      specs = next;
    },

    /** Was nach einem Verwerfen oder Laden wieder auf den Schirm soll. */
    onApply(handler: (settings: Settings) => void) {
      onapply = handler;
    },

    /**
     * Den gesicherten Stand übernehmen - beides, denn gerade sind sie gleich.
     *
     * `clone` auf beiden Seiten, damit die Hälften kein Objekt teilen: täten
     * sie es, wäre jede Änderung am Entwurf sofort auch im gesicherten Stand
     * und der Vergleich immer wahr.
     */
    load(payload: SettingsPayload | null | undefined) {
      const next = fromApi(payload, specs);
      saved = clone(next);
      draft = clone(next);
      loaded = true;
      onapply?.(draft);
    },

    /**
     * Einen Entwurf übernehmen, der neben dem gesicherten Stand lag.
     *
     * Für den liegengelassenen Design-Entwurf: der gesicherte Stand kommt vom
     * Server, der Entwurf aus dem Browser - und die Seite startet damit als
     * „geändert", statt die Arbeit still zu verlieren.
     */
    restore(partial: Partial<PlatformSettings>) {
      const next = clone(draft);
      next.platform = { ...next.platform, ...clone(partial) };
      draft = next;
      onapply?.(draft);
    },

    set<F extends PlatformField>(field: F, value: PlatformSettings[F]) {
      draft.platform[field] = value;
    },

    /** Ein Feld eines Moduls in den Entwurf - die Plattform kennt den Schlüssel nicht. */
    setModule(module: string, key: string, value: unknown) {
      draft.modules[module] = { ...(draft.modules[module] ?? {}), [key]: value };
    },

    /**
     * Einen Wert übernehmen, der **ausserhalb** dieser Seite gesichert wurde.
     *
     * Der Fall ist der Kopfzeilen-Umschalter: er schreibt die Helligkeit sofort
     * ans Konto, auch wenn die Einstellungsseite offen ist. Danach ist der neue
     * Wert *gesichert*, nicht ein Entwurf - also müssen beide Hälften ihn
     * bekommen. Nur den Entwurf zu setzen hiesse „geändert" für etwas, das längst
     * steht; keinen von beiden zu setzen hiesse, dass „Speichern" den Umschalter
     * zurückdreht.
     *
     * Kein `onApply`: auf dem Schirm steht es schon, sonst käme es nicht hier an.
     */
    adopt(partial: Partial<PlatformSettings>) {
      for (const [field, value] of Object.entries(partial) as [
        PlatformField,
        PlatformSettings[PlatformField]
      ][]) {
        saved.platform[field] = clone(value) as never;
        draft.platform[field] = clone(value) as never;
      }
    },

    dirtyFields(): Set<FieldId> {
      return dirtyFields(saved, draft, specs);
    },

    isDirty(section?: SectionId): boolean {
      return isDirty(saved, draft, specs, section);
    },

    /** Trägt einer dieser Abschnitte etwas Offenes? Für den Punkt an der Lasche. */
    anyDirty(sections: readonly SectionId[]): boolean {
      return sections.some((section) => isDirty(saved, draft, specs, section));
    },

    dirtySections(): SectionId[] {
      return dirtySections(saved, draft, specs);
    },

    /** Zurücknehmen und sichtbar machen. Ohne Abschnitt: alles. */
    discard(section?: SectionId) {
      draft = withDiscarded(saved, draft, specs, section);
      onapply?.(draft);
    },

    /** Nach einem erfolgreichen Sichern: der Entwurf *ist* jetzt der Stand. */
    markSaved() {
      saved = clone(draft);
    },

    /**
     * Der Rumpf für den einen Schreibvorgang.
     *
     * Plattform und Module getrennt, aber in *einem* Aufruf - `/api/settings`
     * schreibt alles in einer Transaktion. Mehrere Anfragen hätten das
     * Versprechen „keine Teilerfolge" gebrochen, sobald eine scheitert.
     */
    toApi(): SettingsPayload {
      return toApi(draft, specs);
    }
  };
}

export const settingsDraft = createDraft();
