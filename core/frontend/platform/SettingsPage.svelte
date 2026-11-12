<script lang="ts">
  import { BRAND } from '#core/design/brand/brand.ts';
  import SelectionPill from '#design/SelectionPill.svelte';
  import { toast } from 'svelte-sonner';
  import { onDestroy, onMount } from 'svelte';
  import { beforeNavigate, goto } from '$app/navigation';
  import { page } from '$app/state';
  import { canExport, currentUser, requireUser, signOut } from '#core/auth/auth.ts';
  import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
  import { loadSettings, saveSettings } from '#core/api/account.ts';

  import { Alert, AlertDescription } from '#design/ui/alert/index.ts';
  import { Badge } from '#design/ui/badge/index.ts';
  import { Button } from '#design/ui/button/index.ts';
  import { Skeleton } from '#design/ui/skeleton/index.ts';
  import { Input } from '#design/ui/input/index.ts';
  import SideList from '#core/shell/SideList.svelte';
  import SidebarToggle from '#core/shell/SidebarToggle.svelte';
  import { sidebar } from '#core/shell/sidebarState.svelte.ts';
  import { MediaQuery } from 'svelte/reactivity';
  import type { SideItem } from '#core/shell/sideList.ts';
  import { modules } from '#core/shell/registry.svelte.ts';
  import EdgeSidebar from '#core/shell/EdgeSidebar.svelte';
  import SettingsSection from '#core/platform/SettingsSection.svelte';
  import Contributions from '#core/shell/Contributions.svelte';
  import BackupSettings from '#core/platform/BackupSettings.svelte';
  import TrashSettings from '#core/platform/TrashSettings.svelte';
  import RetentionSettings from '#core/platform/RetentionSettings.svelte';
  import ApiSettings from '#core/platform/ApiSettings.svelte';
  import GroupsSettings from '#core/platform/GroupsSettings.svelte';
  import FieldsAndTablesSettings from '#core/platform/custom-tables/FieldsAndTablesSettings.svelte';
  import TermsSettings from '#core/platform/terms/TermsSettings.svelte';
  import CompaniesSettings from '#core/platform/companies/CompaniesSettings.svelte';
  import BrandSettings from '#core/platform/BrandSettings.svelte';
  import ConnectionsSettings from '#core/platform/connections/ConnectionsSettings.svelte';
  import McpConnectionsSettings from '#core/platform/connections/McpConnectionsSettings.svelte';
  import AppLooksSettings from '#core/platform/looks/AppLooksSettings.svelte';
  import LinksSettings from './looks/LinksSettings.svelte';
  import ModuleExtensions from './ModuleExtensions.svelte';
  import BugReportsSettings from '#core/platform/bugreport/BugReportsSettings.svelte';
  import ModuleManager from '#core/platform/ModuleManager.svelte';
  import InfoSettings from '#core/platform/InfoSettings.svelte';
  import WhatsNewSettings from '#core/platform/WhatsNewSettings.svelte';
  import LicenseSettings from '#core/platform/license/LicenseSettings.svelte';
  import PasswordSettings from '#core/auth/PasswordSettings.svelte';
  import AvatarSettings from '#core/auth/AvatarSettings.svelte';
  import TwoFactorSettings from '#core/auth/TwoFactorSettings.svelte';
  import DesignSettings from '#core/design/DesignSettings.svelte';
  import DeviceSelect from '#core/platform/DeviceSelect.svelte';

  import {
    Blocks, Bot, Building2, Cable, Check, ChevronLeft, ChevronRight, CircleUserRound, Code, Download, HardDrive, Image as ImageIcon, Info, KeyRound, Languages,
    Hourglass, ListChecks, LoaderCircle, Monitor, Moon, Palette, Plug, RotateCcw, Search, SlidersHorizontal, Sun, TableProperties, Trash2, Type, Upload, UserCog,
    UserRound, UsersRound, Webhook
  } from '@lucide/svelte';
  import type { Snippet } from 'svelte';
  import type { LucideIcon } from '@lucide/svelte';
  import InfoHint from '#design/InfoHint.svelte';

  import { accent, ACCENTS, type Accent } from '#core/design/accent.ts';
  import { brightness, theme as viewMode } from '#core/design/theme.ts';
  import { LOCALES, language, t, type LanguagePreference } from '#core/i18n/i18n.svelte.ts';
  import { settingsDraft as draft } from '#core/platform/settingsDraft.svelte.ts';
  import type { Brightness } from '#core/platform/types.ts';
  import type { SectionId } from '#core/platform/settingsDraft.ts';
  import {
    resolveSettings,
    searchSettings,
    settingsHref,
    visibleAreas,
    type SettingsArea,
    type SettingsContext,
    type SettingsSub
  } from '#core/platform/settingsNav.ts';
  import { settingsDetail } from '#core/platform/settingsDetail.svelte.ts';
  import {
    applyTheme,
    clearThemeDraft,
    commitTheme,
    readThemeDraft,
    setTheme,
    type DesignTheme
  } from '#core/design/designTheme.svelte.ts';
  import { mediaDevices } from '#core/platform/mediaDevices.svelte.ts';

  /**
   * Die Einstellungen: ein Entwurf, ein Speichern-Knopf, wenige Hauptpunkte mit einer zweiten
   * Ebene (`settingsNav.ts`). Ein Hauptpunkt zeigt Kacheln, eine Kachel öffnet die Unterseite.
   *
   * Vorher lagen hier **drei** Speicher-Muster gleichzeitig - Helligkeit und
   * Akzentfarbe sofort in den localStorage, das Design sofort lokal und erst auf
   * Knopfdruck an den Server, die Punktabzüge nur auf Knopfdruck. Wer die Seite
   * benutzte, konnte nicht wissen, was schon gilt.
   *
   * Jetzt gilt eine Regel, und sie steht auch in der Oberfläche:
   *
   * > Darstellung wirkt sofort auf dem Schirm, wird aber erst beim Speichern
   * > festgeschrieben.
   *
   * Dem Speichern-Knopf gehören Darstellung und die Reiter der Module - alles
   * in *einem* Aufruf an `/api/settings`, der Plattform- und Modulzeilen in einer
   * Transaktion schreibt: keine Teilerfolge, keine Reihenfolge. Die anderen drei
   * haben Gründe, nicht mitzumachen: Geräte wirkt sofort und gilt nur hier, Daten
   * sind Handlungen, und ein Passwortwechsel darf nicht in einem Sammelspeichern
   * untergehen.
   *
   * **Die Seite kennt kein Modul.** Bis zum Umbau nach dem White Paper stand hier
   * der Reiter „Üben" von „Skript üben" mit seinen Feldern. Jetzt bringt jedes
   * Modul seinen Reiter an seinem Registry-Eintrag mit (`settings`), und die Seite
   * zeichnet ihn, ohne zu wissen, was darin steht.
   */

  type Phase = 'idle' | 'saving' | 'saved' | 'error';
  type Status = 'clean' | 'dirty' | 'saving' | 'saved' | 'error';


  // Vor dem Laden: der Entwurf muss wissen, wessen Werte er hält.
  // Die Einstellungen der Module stehen in den Modulen selbst (`ModuleSettingsPage`).
  draft.configure([]);

  /*
   * Wenige Hauptpunkte, darunter eine zweite Ebene (26.10.2026, Core 1.3.4 „Einstellungen
   * übersichtlich“) - Aufbau, alte Adressen und Suche in `settingsNav.ts`. Hier nur die Symbole.
   */
  const ICONS: Record<string, LucideIcon> = {
    konto: UserRound,
    'konto/profil': CircleUserRound,
    'konto/passwort': KeyRound,
    'konto/sprache': Languages,
    'konto/darstellung': Palette,
    'konto/onboarding': ListChecks,
    organisation: Building2,
    'organisation/unternehmen': Building2,
    'organisation/gruppen': UsersRound,
    'organisation/konten': UserCog,
    anpassen: SlidersHorizontal,
    'anpassen/tabellen': TableProperties,
    'anpassen/begriffe': Type,
    'anpassen/marke': ImageIcon,
    daten: HardDrive,
    'daten/sicherung': Download,
    'daten/import': Upload,
    'daten/papierkorb': Trash2,
    'daten/aufbewahrung': Hourglass,
    verbindungen: Cable,
    'verbindungen/dienste': Plug,
    'verbindungen/mcp-server': Bot,
    'verbindungen/webhooks': Webhook,
    'verbindungen/api': Code,
    module: Blocks,
    ueber: Info
  };
  const iconOf = (area: SettingsArea, sub?: SettingsSub | null) => ICONS[sub ? `${area.id}/${sub.id}` : area.id] ?? Info;

  /** Wer hier ist - Admin, und was für dieses Konto fehlt. */
  let ctx = $derived<SettingsContext>({
    staff: Boolean($currentUser?.is_staff),
    hidden: [
      ...($currentUser?.reauth === 'oidc' ? ['konto/passwort'] : []),
      ...($canExport ? [] : ['daten/sicherung']),
      ...(modules.contributions('core.settings.webhooks').length ? [] : ['verbindungen/webhooks']),
      ...(modules.contributions('core.settings.onboarding').length ? [] : ['konto/onboarding'])
    ]
  });
  let areas = $derived(visibleAreas(ctx));

  /**
   * Die Stelle steht in der Adresse (`?tab=anpassen&bereich=tabellen`): teilbar, Zurück und
   * Vorwärts des Browsers gehen Ebene für Ebene, und ein Neuladen bleibt, wo es war.
   *
   * Abgeleitet und nicht gebunden, damit es genau eine Richtung gibt: Adresse → Zustand.
   */
  let location = $derived(resolveSettings(page.url.searchParams, ctx));
  let area = $derived(location.area);
  let sub = $derived(location.sub);
  /** Die Abschnitte des Entwurfs in einem Hauptpunkt - für den Punkt „geändert“. */
  const areaSections = (entry: SettingsArea) => entry.subs.flatMap((s) => s.sections ?? []);

  // Alte und falsche Adressen ersetzen - erst, wenn das Konto bekannt ist (sonst sähe ein Admin
  // kurz wie jeder andere aus und landete bei „Mein Konto“).
  $effect(() => {
    const target = location.redirect;
    if (target && $currentUser) void goto(target, { replaceState: true });
  });

  let query = $state('');
  /** Die Reihe der Hauptpunkte am Handy - der gewählte soll zu sehen sein, nicht halb am Rand. */
  let pills = $state<HTMLElement | null>(null);
  $effect(() => {
    void area.id;
    pills?.querySelector('[aria-current="page"]')?.scrollIntoView({ block: 'nearest', inline: 'nearest' });
  });
  /** Eingeklappt gibt es nur am Schreibtisch; am Handy bleibt die Suche bedienbar. */
  const desktop = new MediaQuery('min-width: 768px');

  /** Die Hauptpunkte in der Leiste, mit dem Punkt „geändert“. */
  let sideItems = $derived<SideItem[]>(
    areas.map((entry) => ({
      id: entry.id,
      label: t(entry.labelKey),
      href: settingsHref(entry.id),
      icon: iconOf(entry),
      dot: draft.anyDirty(areaSections(entry))
    }))
  );

  /** Mit Suche: die Treffer über beide Ebenen - ein Klick führt direkt hinein. */
  let hits = $derived<SideItem[]>(
    searchSettings(query, ctx).map((hit) => ({
      id: hit.sub ? `${hit.area.id}/${hit.sub.id}` : hit.area.id,
      label: t((hit.sub ?? hit.area).labelKey),
      href: hit.href,
      icon: iconOf(hit.area, hit.sub),
      dot: draft.anyDirty(hit.sub ? (hit.sub.sections ?? []) : areaSections(hit.area))
    }))
  );
  let searching = $derived(query.trim().length > 0);
  let currentId = $derived(sub && !location.single ? `${area.id}/${sub.id}` : area.id);

  /** Eine Seite unter der Unterseite (die Felder einer Tabelle): zurück zur Unterseite. */
  let detail = $derived(Boolean(sub && (settingsDetail.title || page.url.searchParams.has('tabelle'))));
  let back = $derived.by(() => {
    if (!sub || location.single) return null;
    if (detail) return { href: settingsHref(area.id, sub.id), label: t(sub.labelKey) };
    return { href: settingsHref(area.id), label: t(area.labelKey) };
  });
  let heading = $derived(detail && settingsDetail.title ? settingsDetail.title : t((sub ?? area).labelKey));
  /** Der Speichern-Knopf steht nur, wo es etwas zu speichern gibt - und überall, solange etwas offen ist. */
  let showSave = $derived(Boolean(sub?.sections?.length) || draft.isDirty());

  const BRIGHTNESS_OPTIONS = [
    { id: 'system', labelKey: 'settings.brightness.system', icon: Monitor, hint: '' },
    { id: 'light', labelKey: 'settings.brightness.light', icon: Sun, hint: '' },
    { id: 'dark', labelKey: 'settings.brightness.dark', icon: Moon, hint: '' }
  ] as const;

  let loading = $state(true);
  /** Ein Fehler beim Laden - der Text dazu entsteht erst beim Zeichnen. */
  let loadError = $state(false);
  let phase = $state<Phase>('idle');
  let restoredDraft = $state(false);
  let savedTimer: ReturnType<typeof setTimeout> | null = null;

  /**
   * Ein abgeleiteter Zustand, kein Flickwerk aus `saving`/`saved`/`message`.
   *
   * Die Reihenfolge der Zweige ist die Aussage: eine laufende Anfrage schlägt
   * alles, und eine neue Änderung schlägt das „Gespeichert" von vorhin. Vorher
   * blieb ein `saved = true` stehen, bis die Komponente neu gebaut wurde.
   */
  let status = $derived<Status>(
    phase === 'saving'
      ? 'saving'
      : draft.isDirty()
        ? phase === 'error'
          ? 'error'
          : 'dirty'
        : phase === 'saved'
          ? 'saved'
          : 'clean'
  );

  let dirtyCount = $derived(draft.dirtySections().length);

  /** Bearbeitet wird immer die Helligkeit, die gerade zu sehen ist. */
  let editedMode = $derived($viewMode);

  onMount(async () => {
    if (!(await requireUser())) return;

    /*
     * Was der Store von aussen setzt, muss auch zu sehen sein.
     *
     * Beim Laden, beim Verwerfen und beim Wiederherstellen. „Änderungen
     * verwerfen" schnappt damit sichtbar zurück - und genau das ist die richtige
     * Rückmeldung: man sieht, was man wegwirft.
     */
    draft.onApply((settings) => {
      brightness.set(settings.platform.brightness);
      accent.set(settings.platform.accent as Accent);
      language.set(settings.platform.language);
      applyTheme(settings.platform.theme);
    });

    /*
     * Die Geräteüberwachung lief bisher nur in der Sprechübung. Der Reiter
     * Geräte braucht sie auch, sonst bleibt die Liste stehen, wenn man ein
     * Mikrofon ein- oder aussteckt, während man hier ist.
     */
    mediaDevices.startWatching();
    void mediaDevices.refresh();

    await load();
  });

  onDestroy(() => {
    mediaDevices.stopWatching();
    if (savedTimer) clearTimeout(savedTimer);
  });

  async function load() {
    if (!$currentUser) return;

    try {
      // Beide Hälften auf einmal - der Endpunkt liefert `{platform, modules}`,
      // damit die Seite nicht zweimal fragen muss.
      const payload = await loadSettings();
      if (!payload) throw new Error(t('settings.notReceived'));
      draft.load(payload);

      /*
       * Ein liegengelassener Design-Entwurf.
       *
       * `app.html` liest ihn nie, es blitzt also nichts auf - aber hier, wo er
       * hingehört, wird er wiederhergestellt. „Tab zugemacht mitten im
       * Bearbeiten" ist damit wiederholbar statt still verloren.
       */
      const pending = readThemeDraft();
      if (pending) {
        draft.restore({ theme: pending });
        restoredDraft = draft.isDirty('design');
        // Ein Entwurf, der inzwischen dem gesicherten Stand entspricht, ist
        // keiner mehr.
        if (!restoredDraft) clearThemeDraft();
      }
    } catch (error) {
      console.error('[settings] Laden fehlgeschlagen:', error);
      loadError = true;
    } finally {
      loading = false;
    }
  }

  async function save() {
    if (!$currentUser) return;

    if (savedTimer) clearTimeout(savedTimer);
    phase = 'saving';

    // Den Stand festhalten, *bevor* gewartet wird: währenddessen kann weiter
    // getippt werden, und festgeschrieben wird das, was abgeschickt wurde.
    const sent = draft.draft;
    const payload = draft.toApi();
    (payload.platform as Record<string, unknown>).theme_saved_at = new Date().toISOString();

    const result = await saveSettings(payload);

    if (!result.ok) {
      // Die echte Meldung, nicht „Es ist ein Fehler aufgetreten". Vorher stand
      // bei einem Netzwerkausfall „Gesichert" auf dem Knopf.
      phase = 'error';
      // Unten rechts, wie jede Meldung zu einer Aktion (Designrichtlinie).
      toast.error(t('settings.save.failed'), { description: result.message });
      return;
    }

    draft.markSaved();

    // Erst jetzt die Vorab-Kopien im Browser: sie sollen den Server spiegeln,
    // nicht den Entwurf. Nach einem Fehlschlag bleibt dort der alte Stand.
    brightness.persist(sent.platform.brightness);
    accent.persist(sent.platform.accent as Accent);
    language.persist(sent.platform.language);
    commitTheme(sent.platform.theme);
    restoredDraft = false;

    phase = 'saved';
    savedTimer = setTimeout(() => {
      if (phase === 'saved') phase = 'idle';
    }, 2500);
  }

  function discardAll() {
    draft.discard();
    clearThemeDraft();
    restoredDraft = false;
    phase = 'idle';
  }

  function discardSection(section: SectionId) {
    draft.discard(section);
    if (section === 'design' && !draft.isDirty('design')) {
      clearThemeDraft();
      restoredDraft = false;
    }
    phase = 'idle';
  }

  /*
   * Drei Änderungen, eine Regel: in den Entwurf **und** auf den Schirm.
   *
   * Der Store allein macht die Vorschau nicht - `set()` schreibt nur den
   * Entwurf. Ohne das Anwenden hier wäre „wirkt sofort auf dem Schirm" eine
   * Behauptung, und die Helligkeitsauswahl zeigte einen Punkt, der nichts tut.
   */
  /**
   * Der Name einer Akzentfarbe in der Sprache, die gilt. `labelKey` steht in
   * `design/accent.ts`; ohne ihn bleibt der deutsche Name.
   */
  function accentLabel(option: { label: string; labelKey?: string }): string {
    return option.labelKey ? t(option.labelKey) : option.label;
  }

  function changeBrightness(next: Brightness) {
    draft.set('brightness', next);
    brightness.set(next);
  }

  function changeAccent(next: Accent) {
    draft.set('accent', next);
    accent.set(next);
  }

  function changeLanguage(next: LanguagePreference) {
    draft.set('language', next);
    language.set(next);
  }

  function changeTheme(next: DesignTheme) {
    draft.set('theme', next);
    setTheme(next);
  }

  /*
   * Der Kopfzeilen-Umschalter schreibt die Helligkeit sofort ans Konto - auch
   * während diese Seite offen ist. Dann ist der neue Wert gesichert, nicht ein
   * Entwurf, und beide Hälften müssen ihn bekommen.
   *
   * Dass die Seite ihre eigenen Änderungen hier nicht nochmal aufsammelt, ergibt
   * sich: `changeBrightness` setzt Entwurf und Store auf denselben Wert, die
   * Bedingung ist dann falsch.
   */
  $effect(() => {
    const fromStore = $brightness;
    if (!draft.loaded) return;
    if (fromStore !== draft.draft.platform.brightness) draft.adopt({ brightness: fromStore });
  });

  /**
   * Beim Verlassen fragen - aber `cancel()` muss **synchron** laufen.
   *
   * Der Bestätigungsdialog ist ein Versprechen, also wird erst abgebrochen und
   * danach selbst weitergefahren.
   */
  let leaving = false;

  beforeNavigate((nav) => {
    // Innerhalb der Einstellungen bleibt der Entwurf stehen - gefragt wird erst beim Verlassen.
    if (leaving || !draft.isDirty() || nav.type === 'leave' || nav.to?.url.pathname === '/settings') return;
    nav.cancel();
    void (async () => {
      const go = await confirmAction({
        title: t('settings.leave.title'),
        description: t('settings.leave.description'),
        confirmLabel: t('settings.leave.confirm'),
        destructive: true
      });
      if (!go || !nav.to) return;
      leaving = true;
      await goto(nav.to.url);
    })();
  });

  async function handleSignOut() {
    // Abmelden ist auch ein Verlassen, aber `beforeNavigate` reicht dafür nicht:
    // die Sitzung wäre schon weg, bevor die Frage beantwortet ist.
    if (draft.isDirty()) {
      const go = await confirmAction({
        title: t('settings.account.signOut'),
        description: t('settings.leave.description'),
        confirmLabel: t('settings.account.signOut'),
        destructive: true
      });
      if (!go) return;
      leaving = true;
    }
    await signOut();
    await goto('/login');
  }
</script>

<svelte:head>
  <title>{t('settings.title')} - {BRAND.name}</title>
</svelte:head>

<!--
  Für Neuladen und Tab-Schliessen bleibt nur der Browserdialog - und der wird
  **nur bewaffnet, wenn wirklich etwas offen ist**. Unbedingt gesetzt kostet er
  den Back-Forward-Cache und fragt bei jedem Neuladen.
-->
<svelte:window
  onbeforeunload={(event) => {
    if (!draft.isDirty()) return;
    // Beides: `preventDefault` ist der Standard, `returnValue` brauchen ältere
    // Chrome-Fassungen. Den Rückgabewert eines Svelte-Handlers wertet niemand
    // aus, der Weg über das Ereignis ist also der einzige, der wirkt.
    event.preventDefault();
    event.returnValue = '';
  }}
/>

<!--
  Links die Hauptpunkte (wie `AppSidebarLayout`), rechts ihre Übersicht mit Kacheln oder eine
  Unterseite mit „‹ <Hauptpunkt>“. Am Handy stehen die Hauptpunkte als Reihe zum Wischen über
  dem Inhalt. Ohne `?tab=` gilt „Mein Konto“.

  Die Leiste steht am Rand des Bildschirms (`EdgeSidebar`), daneben der Inhalt in der einen
  Inhaltsbreite aller Seiten (`page-shell`).
-->
<!-- Eine Zeile im Abschnitt „Ansicht“: Name mit Tooltip, daneben die Wahl. -->
{#snippet row(label: string, hint: string, control: Snippet)}
  <div class="space-y-1.5 sm:flex sm:items-center sm:gap-4 sm:space-y-0">
    <p class="flex items-center gap-1 text-sm font-medium sm:w-36 sm:shrink-0">{label}<InfoHint text={hint} /></p>
    {@render control()}
  </div>
{/snippet}

{#snippet languageChoice()}
  <div class="relative flex flex-wrap gap-2" role="radiogroup" aria-label={t('language.title')}>
    <SelectionPill />
    {#each [{ id: '', label: t('language.browser') }, ...LOCALES] as option (option.id)}
      {@const chosen = draft.draft.platform.language === option.id}
      <button
        type="button"
        role="radio"
        aria-checked={chosen}
        class="relative flex items-center gap-2 rounded-full px-3 py-1.5 text-sm transition-colors {chosen
          ? 'font-medium text-foreground'
          : 'text-muted-foreground hover:text-foreground'}"
        onclick={() => changeLanguage(option.id as LanguagePreference)}
      >
        {option.label}
      </button>
    {/each}
  </div>
{/snippet}

{#snippet brightnessChoice()}
  <div class="relative flex flex-wrap gap-2" role="radiogroup" aria-label={t('settings.brightness.title')}>
    <SelectionPill />
    {#each BRIGHTNESS_OPTIONS as option (option.id)}
      {@const chosen = draft.draft.platform.brightness === option.id}
      <button
        type="button"
        role="radio"
        aria-checked={chosen}
        class="relative flex items-center gap-2 rounded-full px-3 py-1.5 text-sm transition-colors {chosen
          ? 'font-medium text-foreground'
          : 'text-muted-foreground hover:text-foreground'}"
        onclick={() => changeBrightness(option.id as Brightness)}
      >
        <option.icon size={15} />{t(option.labelKey)}
      </button>
    {/each}
  </div>
{/snippet}

<!-- Die Farbe steckt in einer Variablen, nicht in den Seiten: hier wird nur ein Attribut gesetzt. -->
{#snippet accentChoice()}
  <div class="relative flex flex-wrap gap-2">
    <SelectionPill />
    {#each ACCENTS as option (option.id)}
      <button
        type="button"
        data-accent={option.id}
        class="relative flex items-center gap-2 rounded-full px-3 py-1.5 text-sm transition-colors {draft.draft.platform
          .accent === option.id
          ? 'font-medium text-foreground'
          : 'text-muted-foreground hover:text-foreground'}"
        aria-pressed={draft.draft.platform.accent === option.id}
        onclick={() => changeAccent(option.id)}
      >
        <span class="size-3.5 rounded-full bg-primary"></span>
        {accentLabel(option)}
      </button>
    {/each}
  </div>
{/snippet}

<!-- Die Suche - in der Leiste und am Handy über der Reihe. -->
{#snippet search()}
  <div class="relative">
    <Search size={15} class="pointer-events-none absolute top-1/2 left-2.5 -translate-y-1/2 text-muted-foreground" />
    <Input bind:value={query} placeholder={t('settings.search.placeholder')} aria-label={t('settings.search.label')} class="h-8 pl-8" />
  </div>
{/snippet}

<!-- Titel, Suche und die Hauptpunkte (mit Suche: die Treffer) - am Schreibtisch in der Leiste. -->
{#snippet nav()}
  <div class="space-y-4">
    <div class="flex items-center gap-1">
      <SidebarToggle />
      <h1 class="text-2xl font-bold tracking-tight whitespace-nowrap transition-opacity duration-200 motion-reduce:transition-none {sidebar.collapsed ? 'opacity-0' : ''}">{t('settings.title')}</h1>
    </div>
    <div class="transition-opacity duration-200 motion-reduce:transition-none {sidebar.collapsed ? 'pointer-events-none opacity-0' : ''}" inert={sidebar.collapsed && desktop.current}>
      {@render search()}
    </div>
    {#if searching && hits.length === 0}
      <p class="px-2 text-sm text-muted-foreground">{t('settings.search.empty')}</p>
    {/if}
    <SideList items={searching ? hits : sideItems} activeId={searching ? currentId : area.id} label={t('settings.title')} collapsed={sidebar.collapsed} />
  </div>
{/snippet}

<!-- Die Übersicht eines Hauptpunkts: je Unterseite eine Kachel. -->
{#snippet tiles()}
  <ul class="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
    {#each area.subs as entry (entry.id)}
      {@const Icon = iconOf(area, entry)}
      <li>
        <a
          href={settingsHref(area.id, entry.id)}
          class="flex h-full items-start gap-3 rounded-lg border bg-card p-4 transition-colors hover:bg-accent/60 sm:p-5"
        >
          <span class="flex size-9 shrink-0 items-center justify-center rounded-md border bg-muted/40 text-muted-foreground">
            <Icon size={18} />
          </span>
          <span class="min-w-0 flex-1 space-y-0.5">
            <span class="flex items-center gap-2 text-sm font-medium">
              {t(entry.labelKey)}
              {#if draft.anyDirty(entry.sections ?? [])}
                <span class="size-1.5 rounded-full bg-primary" title={t('settings.section.changed')}></span>
              {/if}
            </span>
            <span class="block text-sm text-muted-foreground">{t(entry.lineKey)}</span>
          </span>
          <ChevronRight size={16} class="mt-0.5 shrink-0 text-muted-foreground" aria-hidden="true" />
        </a>
      </li>
    {/each}
  </ul>
{/snippet}

<EdgeSidebar>
  {#snippet aside()}{@render nav()}{/snippet}

  <!-- Am Handy: Titel, Suche und die Hauptpunkte als Reihe zum Wischen (wie `AppSidebarLayout`). -->
  {#snippet mobile()}
    <div class="space-y-3 pt-4">
      <h1 class="text-2xl font-bold tracking-tight">{t('settings.title')}</h1>
      {@render search()}
      {#if searching}
        {#if hits.length === 0}
          <p class="text-sm text-muted-foreground">{t('settings.search.empty')}</p>
        {:else}
          <SideList items={hits} variant="list" label={t('settings.title')} />
        {/if}
      {:else}
        <nav bind:this={pills} aria-label={t('settings.title')} class="relative -mx-8 overflow-x-auto px-8 [scrollbar-width:none]">
          <SelectionPill />
          <ul class="flex w-max gap-1.5">
            {#each sideItems as item (item.id)}
              {@const selected = item.id === area.id}
              <li>
                <a
                  href={item.href}
                  aria-current={selected ? 'page' : undefined}
                  class="relative flex items-center gap-1.5 rounded-full px-3 py-1.5 text-sm whitespace-nowrap transition-colors
                    {selected ? 'font-medium text-foreground' : 'text-muted-foreground hover:text-foreground'}"
                >
                  <item.icon size={14} />{item.label}
                  {#if item.dot}<span class="size-1.5 rounded-full bg-primary"></span>{/if}
                </a>
              </li>
            {/each}
          </ul>
        </nav>
      {/if}
    </div>
  {/snippet}

  <section class="animate-page-in min-w-0 pb-8 md:pt-4">
    <!-- Der Kopf steht oben auf der Seite, ohne eigene Fläche - wie die Überschrift jeder Seite. -->
    <div class="space-y-1 pt-4">
      {#if back}
        <a href={back.href} class="-ml-1 inline-flex items-center gap-0.5 text-sm text-muted-foreground hover:text-foreground">
          <ChevronLeft size={16} />{back.label}
        </a>
      {/if}
      <div class="flex flex-wrap items-start justify-between gap-4">
        <h2 class="text-2xl font-bold tracking-tight">{heading}</h2>

        {#if showSave}
          <div class="flex flex-wrap items-center gap-2">
            {#if status === 'dirty' || status === 'error'}
              <Button size="sm" variant="ghost" onclick={discardAll}>
                <RotateCcw size={16} class="mr-1.5" />{t('settings.discardAll')}
              </Button>
            {/if}

            <Button
              size="sm"
              disabled={status === 'clean' || status === 'saving' || status === 'saved'}
              onclick={save}
            >
              {#if status === 'saving'}
                <LoaderCircle size={16} class="mr-1.5 animate-spin" />{t('settings.save.saving')}
              {:else if status === 'saved'}
                <Check size={16} class="mr-1.5" />{t('settings.save.saved')}
              {:else if status === 'error'}
                {t('settings.save.retry')}
              {:else}
                {t('common.save')}
                {#if dirtyCount > 0}
                  <Badge variant="secondary" class="ml-2">{dirtyCount}</Badge>
                {/if}
              {/if}
            </Button>
          </div>
        {/if}
      </div>
    </div>

    <!-- Ein Abstand unter dem Kopf für alle Bereiche, Abschnitte mit `space-y-8`. -->
    <div class="space-y-8 pt-6">

    {#if loadError}
      <Alert variant="destructive">
        {#snippet children()}
          <AlertDescription>{t('settings.loadError')}</AlertDescription>
        {/snippet}
      </Alert>
    {/if}

    {#if loading}
      <!-- Platzhalter in Formular-Form statt eines kreisenden Rings: so
           springt die Seite nicht, wenn der Inhalt eintrifft. -->
      <div class="space-y-6">
        <Skeleton class="h-6 w-40" />
        <Skeleton class="h-10 w-full" />
        <Skeleton class="h-6 w-32" />
        <Skeleton class="h-10 w-full" />
        <Skeleton class="h-24 w-full" />
      </div>
    {:else if !sub && area.subs.length}
      {@render tiles()}
    {:else}
      {@const at = sub ? `${area.id}/${sub.id}` : area.id}
      <!-- ------------------------------------------------- Mein Konto --- -->
      {#if at === 'konto/profil'}
        <!-- Name und Abmelden in einer Karte - zwei Karten für je eine Zeile waren fast nur Rahmen. -->
        <SettingsSection
          title={t('settings.account.title')}
          description={t('settings.account.description')}
        >
          <div class="flex flex-wrap items-center justify-between gap-3">
            <div class="space-y-0.5">
              <p class="text-xs text-muted-foreground">{t('settings.account.signedInAs')}</p>
              <p class="font-medium">{$currentUser?.username ?? '—'}</p>
            </div>
            <Button variant="outline" onclick={handleSignOut}>{t('settings.account.signOut')}</Button>
          </div>
        </SettingsSection>

        <AvatarSettings />
      {/if}

      <!-- Konten aus Libre Workspace haben hier kein Passwort - es wird dort geändert (`hidden`). -->
      {#if at === 'konto/passwort'}<PasswordSettings /><TwoFactorSettings />{/if}

      {#if at === 'konto/sprache'}
        <SettingsSection
          title={t('language.title')}
          description={t('language.description')}
          dirty={draft.isDirty('language')}
          ondiscard={() => discardSection('language')}
        >
          {@render languageChoice()}
        </SettingsSection>
      {/if}

      {#if at === 'konto/darstellung'}
        <!-- Helligkeit und Akzentfarbe in einem Abschnitt; was sie erklären, steht im Tooltip. -->
        <SettingsSection
          title={t('settings.view.title')}
          description={t('settings.view.description')}
          dirty={draft.isDirty('brightness') || draft.isDirty('accent')}
          ondiscard={() => {
            discardSection('brightness');
            discardSection('accent');
          }}
        >
          {@render row(t('settings.brightness.title'), t('settings.brightness.description'), brightnessChoice)}
          {@render row(t('settings.accent.title'), t('settings.accent.description'), accentChoice)}
        </SettingsSection>

        <SettingsSection title={t('devices.title')} description={t('devices.description')}>
          <div class="grid gap-4 sm:grid-cols-2">
            <DeviceSelect kind="audioinput" label={t('devices.microphone')} fallbackName={t('devices.microphone')} />
            <DeviceSelect kind="videoinput" label={t('devices.camera')} fallbackName={t('devices.camera')} />
          </div>
        </SettingsSection>

        {#if restoredDraft}
          <Alert>
            {#snippet children()}
              <AlertDescription>
                {t('settings.restoredDraft')}
              </AlertDescription>
            {/snippet}
          </Alert>
        {/if}

        <DesignSettings
          theme={draft.draft.platform.theme}
          mode={editedMode}
          dirty={draft.isDirty('design')}
          onchange={changeTheme}
          ondiscard={() => discardSection('design')}
        />

        <WhatsNewSettings />
      {/if}

      <!-- -------------------------------------- Organisation (Admins) --- -->
      {#if at === 'organisation/unternehmen'}<CompaniesSettings />{/if}
      {#if at === 'organisation/gruppen'}<GroupsSettings part="groups" />{/if}
      {#if at === 'organisation/konten'}<GroupsSettings part="accounts" />{/if}

      <!-- ------------------------------------------- Anpassen (Admins) --- -->
      {#if at === 'anpassen/tabellen'}<FieldsAndTablesSettings />{/if}
      {#if at === 'anpassen/begriffe'}<TermsSettings />{/if}
      {#if at === 'anpassen/marke'}<BrandSettings />{/if}

      <!-- ------------------------------------------------------ Daten --- -->
      {#if at === 'daten/sicherung'}<BackupSettings part="export" />{/if}
      {#if at === 'daten/import'}<BackupSettings part="import" />{/if}
      {#if at === 'daten/papierkorb'}<TrashSettings />{/if}
      {#if at === 'daten/aufbewahrung'}<RetentionSettings />{/if}

      <!-- ----------------------------------------------- Verbindungen --- -->
      <!-- Platz `core.settings.connections` - Freigaben der Module (Kalender, Deck); Webhooks haben ihren eigenen. -->
      {#if at === 'verbindungen/dienste'}<ConnectionsSettings /><Contributions name="core.settings.connections" />{/if}
      {#if at === 'verbindungen/mcp-server'}<McpConnectionsSettings />{/if}
      {#if at === 'verbindungen/webhooks'}<Contributions name="core.settings.webhooks" />{/if}
      {#if at === 'konto/onboarding'}<Contributions name="core.settings.onboarding" />{/if}
      {#if at === 'verbindungen/api'}<ApiSettings />{/if}

      <!-- -------------------------------------------- Module und Apps --- -->
      <!-- Kein Entwurf: Schalten wirkt sofort; Name und Symbol je App (Admins) ebenso. -->
      {#if at === 'module'}
        <ModuleManager />
        {#if $currentUser?.is_staff}<ModuleExtensions module="core" />{/if}
        <LinksSettings />
        {#if $currentUser?.is_staff}<AppLooksSettings />{/if}
      {/if}

      <!-- -------------------------------------------------------- Über --- -->
      <!-- Nur zum Lesen: Version, Updates und Module (InfoSettings), Fehlermeldungen (Admins), Lizenzen. -->
      {#if at === 'ueber'}
        <InfoSettings />
        {#if $currentUser?.is_staff}<BugReportsSettings />{/if}
        <LicenseSettings />
      {/if}
    {/if}
    </div>
  </section>
</EdgeSidebar>
