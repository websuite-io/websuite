<script lang="ts">
  import { brand, refreshBrand } from '#core/design/brand/brandState.svelte.ts';
  import WhatsNewDialog from '#core/platform/WhatsNewDialog.svelte';
  import ReauthHost from '#core/auth/ReauthHost.svelte';
  import BugReportDialog from '#core/platform/bugreport/BugReportDialog.svelte';
  import { openBugReport } from '#core/platform/bugreport/bugReport.svelte.ts';
  import { installErrorLog } from '#core/platform/bugreport/errorLog.ts';
  import BackgroundImage from '#core/design/brand/BackgroundImage.svelte';
  import { checkWhatsNew } from '#core/platform/whatsNewState.svelte.ts';
  import { refreshTerms } from '#core/i18n/terms.ts';
  // Logo und Zeichen: aus dem Produkt, oder was ein Admin hochgeladen hat.
  void refreshBrand();
  // Eigene Begriffe der Instanz (Einstellungen → Begriffe) - auch vor der Anmeldung.
  void refreshTerms();
  // Die letzten Fehler der Seite - für „Fehler melden“.
  installErrorLog();
  // Nach dem Anmelden einmal nachsehen, ob seit dem letzten Mal etwas neu ist (Core 1.3) - nicht in
  // einer Seite im Fenster des Desktops: dort stünde „Neu in …“ ein zweites Mal, im Fenster.
  let whatsNewChecked = false;
  $effect(() => {
    if ($currentUser && !$currentUser.portal && !whatsNewChecked && !isEmbedded()) {
      whatsNewChecked = true;
      void checkWhatsNew();
    }
  });
  import { SOURCE_URL } from '#core/platform/license/source.ts';
  import '#design/app.css';
  import { onMount, onDestroy } from 'svelte';
  import { authResolved, currentUser, signOut } from '#core/auth/auth.ts';
  import { brightness, nextBrightness, theme } from '#core/design/theme.ts';
  import { accent, isAccent } from '#core/design/accent.ts';
  import { isLanguagePreference, language, t } from '#core/i18n/i18n.svelte.ts';
  import { settingsDraft } from '#core/platform/settingsDraft.svelte.ts';
  import { initTheme } from '#core/design/designTheme.svelte.ts';
  import { db } from '#core/api/db.ts';
  import { afterNavigate, goto } from '$app/navigation';
  import * as DropdownMenu from '#design/ui/dropdown-menu/index.ts';
  import UserAvatar from '#core/auth/UserAvatar.svelte';
  import { page } from '$app/state';
  import ConfirmDialog from '#core/shell/ConfirmDialog.svelte';
  import AppLauncher from '#core/shell/AppLauncher.svelte';
  import CurrentAppTab from '#core/shell/CurrentAppTab.svelte';
  import FullscreenButton from '#core/shell/FullscreenButton.svelte';
  import NotificationBell from '#core/shell/NotificationBell.svelte';
  import HelpButton from '#core/shell/HelpButton.svelte';
  import SlotOutlet from '#core/shell/SlotOutlet.svelte';
  import Contributions from '#core/shell/Contributions.svelte';
  import { sidebar } from '#core/shell/sidebarState.svelte.ts';
  import { isEmbedded, windowManager } from '#core/shell/windowManager.svelte.ts';
  import { modules } from '#core/shell/registry.svelte.ts';
  import { portalAllows } from '#core/shell/registry.ts';
  import { Toaster } from '#core/design/sonner/index.ts';
  import ConnectionBanner from '#core/shell/ConnectionBanner.svelte';
  import CompanySwitcher from '#core/shell/CompanySwitcher.svelte';
  import { companies } from '#core/shell/companies.svelte.ts';
  import { companyColor } from '#core/api/companies.ts';
  import UpdateNotice from '#core/shell/UpdateNotice.svelte';
  import EditionNotice from '#core/shell/EditionNotice.svelte';
  import ErrorPanel from '#core/shell/ErrorPanel.svelte';
  import ModuleOffPanel from '#core/shell/ModuleOffPanel.svelte';
  import SetupPendingPanel from '#core/shell/SetupPendingPanel.svelte';
  import { licenseGate } from '#core/platform/license/licenseGate.svelte.ts';
  import { loadInfo } from '#core/api/info.ts';
  import { loadEdition } from '#core/api/edition.ts';
  import { safeWebUrl } from '#core/design/safeHref.ts';
  // Abzeichen der Edition: geschützt, kein Baustein aus `#design/…` (`platform/license/protected.ts`).
  import { badge } from '#core/platform/license/protected.ts';
  import { followModuleSignals, refreshAvailableModules, refreshPortalModules } from '#core/shell/moduleAvailability.ts';
  import { Bug, Sun, Moon, LogOut, Settings } from '@lucide/svelte';

  /**
   * `registerModules` kommt vom Produkt (`src/routes/+layout.svelte`), nicht aus
   * einem Import: die Hülle gehört dem Core, und der Core kennt kein Modul. Wer
   * welche Module anmeldet, entscheidet `products/<name>/product.json`.
   */
  let {
    children,
    registerModules
  }: { children?: import('svelte').Snippet; registerModules: () => void } = $props();
  let loading = $state(false);

  /** Den Horcher auf die Helligkeit des Betriebssystems wieder abmelden. */
  let stopWatchingBrightness: (() => void) | null = null;

  /**
   * Ein Portal-Konto (Kunde, Core 1.3) sieht nur die Seiten seines Portals - im eigenen,
   * schlichten Rahmen. Die Grenze zieht der Server (`portal_gate.py`); hier geht es nur
   * darum, dass ein Kunde nie eine Seite des Teams halb geladen vor sich hat.
   */
  const portalStart = $derived(modules.portalHome($currentUser));
  const portalAccountHref = $derived(modules.portalAccount($currentUser));
  /**
   * Ein Konto des Teams in der Kundenansicht (`preview` in `/api/auth/me`): auf den Seiten dieses
   * Portals derselbe Rahmen wie beim Kunden, überall sonst der des Teams. Nur lesen - das prüft der
   * Server (`platform/portal.py` `require_subject`).
   */
  const previewStart = $derived(modules.previewHome($currentUser, page.url.pathname));
  const portalFrame = $derived(portalStart ?? previewStart);

  $effect(() => {
    if (portalStart && !portalAllows(portalStart, page.url.pathname)) void goto(portalStart, { replace: true });
  });

  /** Das Modul, in dem man gerade ist - sein Name steht neben dem App-Knopf. */
  const aktiv = $derived(modules.active(page.url.pathname));
  /** Eine Seite, die einer Erweiterung gehört (`pages`) - aus, wenn sie aus ist. */
  const aktiveErweiterung = $derived(modules.activeExtension(page.url.pathname));

  /** Eine Seite ohne Anmeldung (`public` in `register()`), etwa die Einrichtung. */
  const oeffentlich = $derived(modules.isPublic(page.url.pathname));

  /**
   * Als Seite in einem Fenster (iframe derselben Herkunft): ohne Kopfzeile und
   * ohne Fensterebene - das Fenster hat seine eigene Titelleiste, und Fenster in
   * Fenstern gibt es nicht. Ändert sich zur Laufzeit nicht.
   */
  const eingebettet = isEmbedded();

  /*
   * Hier und nicht in `onMount`: die Kopfzeile wird mit dem ersten Zeichnen
   * gerendert, und eine Registry, die erst danach gefüllt wird, zeigte einen
   * Lidschlag lang keinen App-Namen. Der Rumpf des Instanz-Skripts läuft vor der
   * Vorlage - das ist die früheste Stelle, die es im Frontend gibt, und damit
   * das Gegenstück zu Djangos `ready()`.
   */
  // Genau einmal, mit dem Wert beim Start - ein späterer Wechsel der Eigenschaft
  // hätte nichts zu bedeuten, das Produkt ändert sich nicht zur Laufzeit.
  // svelte-ignore state_referenced_locally
  registerModules();

  /** Gesetzt, solange die Fehlergrenze eine Meldung zeigt. */
  let resetBoundary: (() => void) | null = null;

  function onPageError(error: unknown, reset: () => void) {
    console.error(error);
    resetBoundary = reset;
  }

  function resetPage() {
    const reset = resetBoundary;
    resetBoundary = null;
    reset?.();
  }

  afterNavigate(() => {
    if (resetBoundary) resetPage();
  });

  /*
   * Welche Module eingeschaltet sind, fragt die Shell beim Anmelden - davor gibt
   * der Server die Liste nicht heraus. Bis dahin gilt, was angemeldet ist. Ein Portal-Konto
   * bekommt nur, was für sein Portal an ist - samt dessen Erweiterungen.
   */
  $effect(() => {
    if ($currentUser) void (portalStart ? refreshPortalModules() : refreshAvailableModules());
  });

  /*
   * Die Darstellung vom Konto - bei jeder Anmeldung, nicht nur beim Laden:
   * wer sich anmeldet, soll gleich seine Sprache und Farben sehen, nicht erst
   * nach dem nächsten Neuladen.
   */
  $effect(() => {
    if ($currentUser && !portalStart) void syncAccount();
  });

  /*
   * Die Lizenz dieser Installation. Solange sie nicht bestätigt ist, gibt es
   * nur die Einrichtung: ein Administrator wird dorthin geleitet, alle anderen
   * sehen „wird noch eingerichtet". Siehe `core/backend/platform/license.py`.
   */
  $effect(() => {
    if ($currentUser && !portalStart) void licenseGate.refresh();
    else licenseGate.reset();
  });

  const einrichten = $derived(licenseGate.pending);

  /*
   * Welche Fassung läuft (`MODULSTACK_CHANNEL`): der Kanal der installierten Version,
   * leer in der Entwicklung. Steht als Abzeichen neben dem Logo,
   * damit man nie verwechselt, worin man gerade arbeitet.
   */
  let kanal = $state('');
  /** Die Edition (Community oder Business, `platform/edition.py`): das Abzeichen, wenn kein Kanal gesetzt ist. */
  let edition = $state<'community' | 'business' | 'test' | ''>('');
  /** Die Webseite des Produkts (`homepage` in product.json) - dorthin führt das Abzeichen „Community“. */
  let productSite = $state<string | undefined>(undefined);
  /** Ist das Produkt selbst noch Beta/Alpha (`stage` in product.json)? Dann sagt es das Abzeichen der Edition mit. */
  let productStage = $state<'beta' | 'alpha' | ''>('');
  /** Bekannte Kanäle übersetzt, andere so, wie sie gesetzt sind. */
  const kanalName = $derived.by(() => {
    const key = `shell.channel.${kanal}`;
    const name = t(key);
    return name === key ? kanal : name;
  });
  $effect(() => {
    if (!$currentUser || portalStart) return;
    loadInfo().then(
      (info) => {
        kanal = info.channel ?? '';
        productSite = safeWebUrl(info.product.homepage);
        productStage = info.product.stage === 'beta' || info.product.stage === 'alpha' ? info.product.stage : '';
      },
      () => {}
    );
    loadEdition().then(
      (e) => (edition = e.edition === 'business' && e.role === 'test' ? 'test' : e.edition),
      () => {}
    );
  });
  const aufEinrichtung = $derived(page.url.pathname === '/einrichtung');

  $effect(() => {
    if (einrichten && $currentUser?.is_staff && !aufEinrichtung) void goto('/einrichtung');
  });
  onMount(() => followModuleSignals());

  onMount(async () => {
    loading = true;

    try {
      // Das Inline-Skript in app.html hat Klasse und Attribut schon gesetzt;
      // dies bringt nur die Stores auf denselben Stand - und hängt den Horcher
      // auf „folge dem System" an, den es vorher nirgends gab.
      stopWatchingBrightness = brightness.initialize();
      accent.initialize();
      language.initialize();
      // Zuerst das, was im Browser liegt - das steht schon auf dem Schirm.
      initTheme();
      // `app.html` malt den Hintergrund fürs erste Zeichnen als feste Farbe an
      // `<html>`. Jetzt ist das CSS da, und `var(--background)` folgt der
      // Helligkeit - die feste Farbe täte es nicht: kam „dunkel“ erst vom Konto,
      // blieb unter kurzen Seiten ein heller Streifen stehen.
      document.documentElement.style.removeProperty('background-color');

      if ('serviceWorker' in navigator) {
        try {
          const registrations = await navigator.serviceWorker.getRegistrations();
          for (const registration of registrations) {
            await registration.unregister();
          }
        } catch (error) {
          console.warn('Failed to unregister service workers:', error);
        }
      }

      // No sign-in to wait for: the store already holds the local user.
    } catch (error) {
      console.error('Error in onMount:', error);
    } finally {
      loading = false;
    }
  });

  /**
   * Die am Konto gesicherte Darstellung nachladen.
   *
   * Der Browser hat seine Kopie bereits gezeichnet; das hier korrigiert sie,
   * falls auf einem anderen Gerät etwas geändert wurde. Bewusst ohne `await` im
   * Startpfad: es darf die App nicht aufhalten.
   *
   * Dass hier **alle** gelesen werden, ist nötig, seit Helligkeit, Akzentfarbe
   * und Sprache am Konto hängen. Nur das Design zu lesen hiesse: die
   * Akzentfarbe gilt auf einem zweiten Gerät erst, nachdem man dort einmal die
   * Einstellungen besucht hat.
   */
  async function syncAccount() {
    if (!$currentUser) return;
    const { data } = await db
      .from('user_settings')
      .select('theme,brightness,accent,language')
      .eq('user_id', $currentUser.id)
      .maybeSingle();
    if (!data) return;

    /*
     * Nicht anwenden, wenn die Einstellungsseite schon einen Entwurf hält.
     *
     * Beide lesen dieselbe Zeile, es geht also nicht um verschiedene Werte -
     * sondern um die Reihenfolge. Dieser Aufruf ist bewusst nicht awaited, kommt
     * also irgendwann an; wer in der Zwischenzeit eine Farbe geändert hat, sähe
     * sie sonst von einer Antwort überschrieben, die unterwegs war, bevor er
     * geklickt hat. Die Seite ist dann die spätere und genauere Quelle.
     */
    if (settingsDraft.loaded) return;

    initTheme(data.theme ?? null);

    // Anwenden *und* festschreiben: was vom Konto kommt, ist der gesicherte
    // Stand, kein Entwurf. Beim nächsten Laden soll es vor dem ersten Zeichnen
    // dastehen.
    if (data.brightness === 'system' || data.brightness === 'light' || data.brightness === 'dark') {
      brightness.set(data.brightness);
      brightness.persist(data.brightness);
    }
    if (isAccent(data.accent)) {
      accent.set(data.accent);
      accent.persist(data.accent);
    }
    if (isLanguagePreference(data.language)) {
      language.set(data.language);
      language.persist(data.language);
    }
  }

  /**
   * Der Umschalter in der Kopfzeile wirkt sofort und gilt sofort.
   *
   * Hier ist kein Speichern-Knopf in Sicht, also wäre ein Entwurf eine Lüge:
   * anwenden, festschreiben, ans Konto. Die Einstellungsseite macht es anders -
   * dort ruft sie nur `set()`, und das Festschreiben gehört dem Speichern-Knopf.
   * Ein Store, zwei Aufrufer, zwei Richtlinien.
   */
  async function toggleBrightness() {
    const next = nextBrightness();
    brightness.set(next);
    brightness.persist(next);

    // Ein Portal-Konto hat keine Einstellungen am Server - die Helligkeit bleibt im Browser.
    if (!$currentUser || portalStart) return;
    const { error } = await db
      .from('user_settings')
      .update({ brightness: next })
      .eq('user_id', $currentUser.id);
    // Nur melden, nicht zurückdrehen: auf dem Schirm stimmt es, und ein
    // Zurückspringen wäre verwirrender als eine Helligkeit, die dieses Gerät
    // noch nicht weitergegeben hat.
    if (error) console.error('[layout] Helligkeit sichern fehlgeschlagen:', error);
  }

  async function handleSignOut() {
    // Die Fenster gehören dem, der angemeldet war - der Nächste am selben Tab
    // soll sie nicht vorfinden.
    windowManager.closeAll();
    const portal = Boolean(portalStart);
    await signOut();
    goto(portal ? '/login?portal' : '/login');
  }

  onDestroy(() => stopWatchingBrightness?.());
</script>

<!--
  Teile der Kopfzeile und der Fuss, einmal beschrieben und zweimal gebraucht: in
  der Anwendung und auf öffentlichen Seiten. Ohne die Snippets stünde dasselbe
  Markup zweimal da - und beim nächsten Knopf wäre eine der beiden Stellen vergessen.
-->
{#snippet helligkeit()}
  <button
    onclick={toggleBrightness}
    class="hover:bg-accent rounded-md p-2 transition-colors pointer-coarse:p-2.5"
    aria-label={$theme === 'light' ? t('shell.theme.dark') : t('shell.theme.light')}
  >
    {#if $theme === 'light'}
      <Moon class="h-5 w-5" />
    {:else}
      <Sun class="h-5 w-5" />
    {/if}
  </button>
{/snippet}

<!-- Der Lizenzhinweis - in der Anwendung und auf öffentlichen Seiten. -->
{#snippet lizenz()}
  <!-- Steht links eine Leiste am Rand (`EdgeSidebar`), rückt der Hinweis neben sie. -->
  <footer
    class="safe-area-x px-4 py-4 text-center text-xs text-muted-foreground transition-[padding] duration-200 motion-reduce:transition-none
      {sidebar.edge === 'md' ? (sidebar.collapsed ? 'md:pl-20' : 'md:pl-68') : ''}
      {sidebar.edge === 'lg' ? (sidebar.collapsed ? 'lg:pl-20' : 'lg:pl-68') : ''}"
  >
    <!-- Die Einstellungen erreicht ein Portal-Konto nicht; die Lizenz steht dann beim Quellcode. -->
    <a href={portalStart ? SOURCE_URL : '/settings?tab=ueber'} class="hover:text-foreground hover:underline">{t('license.footer')}</a>
    {#if edition}
      · <span>{t(edition === 'community' ? 'edition.footer.community' : 'edition.footer.business')}</span>
    {/if}
    ·
    <a href={SOURCE_URL} target="_blank" rel="noopener noreferrer" class="hover:text-foreground hover:underline">{t('license.source.footer')}</a>
  </footer>
{/snippet}

{#snippet kopfzeile()}
  <div class="flex items-center gap-2">
    <!-- Meldungen (Core 1.3.8) - nicht für Portal-Konten: ihr Portal hat keine. -->
    {#if !portalStart}<NotificationBell />{/if}
    <DropdownMenu.Root>
      {#snippet children()}
        <DropdownMenu.Trigger>
          {#snippet child({ props })}
            <button
              {...props}
              class="relative flex items-center justify-center transition-opacity hover:opacity-80 focus:outline-hidden"
              aria-label={companies.several && companies.current
                ? t('companies.avatarHint', { name: companies.current.name })
                : undefined}
            >
              <UserAvatar user={$currentUser} />
              {#if !portalStart && companies.several && companies.current}
                <!-- Welches Unternehmen gilt (Core 1.3.5) - nur ein Punkt; gewechselt wird im Menü. -->
                <span
                  class="absolute -right-0.5 -bottom-0.5 size-3 rounded-full ring-2 ring-background"
                  style:background-color={companyColor(companies.current.color)}
                  aria-hidden="true"
                ></span>
              {/if}
            </button>
          {/snippet}
        </DropdownMenu.Trigger>
        <DropdownMenu.Content class="w-60" align="end">
          {#snippet children()}
            <!-- Oben das Konto - ein Klick führt in die Profileinstellungen, im Portal auf dessen
                 Kontoseite (`accountHref`). -->
            {#if portalStart && !portalAccountHref}
              <DropdownMenu.Label>
                {#snippet children()}
                  {$currentUser?.username ?? t('shell.account.title')}
                {/snippet}
              </DropdownMenu.Label>
            {:else}
              <DropdownMenu.Item onclick={() => goto(portalAccountHref ?? '/settings?tab=konto&bereich=profil')} class="flex-col items-start gap-0">
                {#snippet children()}
                  <span class="font-medium">{$currentUser?.username ?? t('shell.account.title')}</span>
                  <span class="text-xs text-muted-foreground">{t('shell.account.profile')}</span>
                {/snippet}
              </DropdownMenu.Item>
            {/if}
            <DropdownMenu.Separator />
            <!-- Unternehmen (Core 1.3.5): nur bei Konten, die zu mehreren gehören. -->
            {#if !portalStart}<CompanySwitcher />{/if}
            {#if !portalStart}
              <!-- Die Einstellungen der Plattform - früher unten im App-Menü (22.10.2026). -->
              <DropdownMenu.Item onclick={() => goto('/settings')}>
                {#snippet children()}
                  <Settings class="mr-2 h-4 w-4" />
                  {t('shell.settings')}
                {/snippet}
              </DropdownMenu.Item>
            {/if}
            <DropdownMenu.Item onclick={toggleBrightness} closeOnSelect={false}>
              {#snippet children()}
                {#if $theme === 'light'}<Moon class="mr-2 h-4 w-4" />{:else}<Sun class="mr-2 h-4 w-4" />{/if}
                {$theme === 'light' ? t('shell.theme.dark') : t('shell.theme.light')}
              {/snippet}
            </DropdownMenu.Item>
            <!-- Was früher als Symbole in der Kopfzeile stand: Vollbild, und die Hilfe zur Seite
                 (auch im Portal, Kunden-Portal 0.6, wenn das Modul eine Seite dafür hat). -->
            <FullscreenButton />
            <HelpButton />
            <DropdownMenu.Separator />
            <!-- Navigation steht hier nicht: die Apps kommen aus dem App-Knopf
                 oben links, und der liest die Registry. Übrig bleibt, was
                 wirklich zum Konto gehört. -->
            {#if !portalStart}
              <DropdownMenu.Item onclick={openBugReport}>
                {#snippet children()}
                  <Bug class="mr-2 h-4 w-4" />
                  {t('bugreport.menu')}
                {/snippet}
              </DropdownMenu.Item>
              <DropdownMenu.Separator />
            {/if}
            <DropdownMenu.Item onclick={handleSignOut}>
              {#snippet children()}
                <LogOut class="mr-2 h-4 w-4" />
                {t('shell.account.signOut')}
              {/snippet}
            </DropdownMenu.Item>
          {/snippet}
        </DropdownMenu.Content>
      {/snippet}
    </DropdownMenu.Root>
  </div>
{/snippet}

<!--
  Warten, bis die Frage „wer ist angemeldet" beantwortet ist.

  Ohne das zeichnete die Anwendung erst den abgemeldeten Zustand und wechselte
  dann zur Kopfzeile mit App-Knopf. `authResolved` wird in jedem Fall wahr, auch wenn das
  Backend nicht antwortet - `request()` fängt alles und meldet „abgemeldet" -,
  also kann dieser Zweig nicht hängen bleiben.
-->
{#if loading || !$authResolved}
  <div class="bg-background flex min-h-screen items-center justify-center">
    <div class="border-muted border-t-primary h-12 w-12 animate-spin rounded-full border-4"></div>
  </div>
{:else if $currentUser && portalFrame}
  <!-- Ein Portal-Konto (oder das Team in der Kundenansicht): Logo, Helligkeit, Konto - kein App-Knopf,
       keine Steckplätze, keine Fenster. -->
  <header
    class="bar-surface safe-area-x sticky top-0 z-50 flex h-12 shrink-0 items-center gap-1 border-b [--safe-min:0.75rem] sm:[--safe-min:1rem]"
  >
    <a href={portalFrame} class="hover:bg-accent flex shrink-0 items-center rounded-md p-1 transition-colors" aria-label={t('shell.home')}>
      <!-- Im Portal eines Unternehmens (Stufe 4) sein Logo - ohne eigenes sein Name. -->
      {#if brand.portal && !brand.portal.logo}
        <span class="px-1 text-sm font-semibold tracking-tight">{brand.name}</span>
      {:else}
        <img src={brand.logoLight} alt={brand.name} class="h-6 w-auto dark:hidden" />
        <img src={brand.logoDark} alt={brand.name} class="hidden h-6 w-auto dark:block" />
      {/if}
    </a>
    <div class="flex-1"></div>
    {@render kopfzeile()}
  </header>
  <div class="relative z-10 flex min-h-[calc(100dvh-3rem)] flex-col">
    <!-- `main`: Bildschirmleser springen zum Inhalt (axe: landmark-one-main, region). -->
    <main class="flex-1">
      <svelte:boundary onerror={onPageError}>
        {#if !portalStart || portalAllows(portalStart, page.url.pathname)}{@render children?.()}{/if}
        {#snippet failed(error)}
          <ErrorPanel message={(error as Error)?.message ?? String(error)} retry={resetPage} />
        {/snippet}
      </svelte:boundary>
    </main>
    {@render lizenz()}
  </div>
{:else if $currentUser}
  <!--
    `z-50`, nicht `z-10`: Kopfzeile und Seiteninhalt liegen im selben
    Stapelkontext, und bei gleichem `z-index` gewönne der später stehende Inhalt.
    Mit `z-10` schoben sich die Tag-Knöpfe der Skriptliste (`relative z-10`)
    beim Scrollen über die Kopfzeile.

    `core/frontend/platform/SettingsPage.svelte` rechnet ausdrücklich mit `h-12` und `z-50` und
    legt seine Speicherleiste auf `sticky top-12 z-40` darunter.
  -->
  {#if !eingebettet}
    <header
      class="bar-surface safe-area-x sticky top-0 z-50 flex h-12 shrink-0 items-center gap-1 border-b [--safe-min:0.75rem] sm:[--safe-min:1rem]"
    >
      <!-- Wie in Nextcloud: links das Logo, daneben der App-Umschalter mit der
           App, in der man ist. -->
      <a
        href="/dashboard"
        class="hover:bg-accent flex shrink-0 items-center rounded-md p-1 transition-colors"
        aria-label={t('shell.home')}
        title={t('shell.home')}
      >
        <!-- Ab sm das Bild-Text-Logo, am Handy nur das Zeichen - die Kopfzeile ist dort knapp. -->
        <img src={brand.icon} alt="" class="size-7 sm:hidden dark:hidden" />
        <img src={brand.iconDark} alt="" class="hidden size-7 max-sm:dark:block" />
        <img src={brand.logoLight} alt="" class="hidden h-6 w-auto sm:block dark:sm:hidden" />
        <img src={brand.logoDark} alt="" class="hidden h-6 w-auto dark:sm:block" />
      </a>
      {#if !kanal && edition}
        <!-- Die Edition statt des Kanals: Business in der Akzentfarbe, Community ruhig mit Rand. Am Handy nur der
             Anfangsbuchstabe - die Kopfzeile ist dort knapp. -->
        <svelte:element
          this={edition === 'community' && productSite ? 'a' : 'span'}
          data-slot="edition-badge"
          href={edition === 'community' ? productSite : undefined}
          target={edition === 'community' && productSite ? '_blank' : undefined}
          rel={edition === 'community' && productSite ? 'noopener noreferrer' : undefined}
          class={badge(`shrink-0 px-1.5 sm:px-2 ${edition === 'community' ? 'text-muted-foreground hover:text-foreground' : 'border-primary/50 text-primary'}`)}
          title={productStage ? `${t(`edition.hint.${edition}`)} – ${t(`edition.stage.hint.${productStage}`)}` : t(`edition.hint.${edition}`)}
          aria-label={productStage ? `${t(`edition.${edition}`)} ${t(`edition.stage.${productStage}`)}` : t(`edition.${edition}`)}
        >
          <span class="sm:hidden">{t(`edition.${edition}`).slice(0, 1)}{productStage === 'beta' ? ' β' : productStage === 'alpha' ? ' α' : ''}</span>
          <span class="hidden sm:inline">{t(`edition.${edition}`)}{productStage ? ` · ${t(`edition.stage.${productStage}`)}` : ''}</span>
        </svelte:element>
      {:else if kanal}
        <!-- Am Handy nur der Anfangsbuchstabe - die Kopfzeile ist dort knapp. -->
        <span
          class={badge('shrink-0 border-primary/50 px-1.5 text-primary sm:px-2')}
          title={`${kanalName} – ${t('shell.channel.hint')}`}
          aria-label={kanalName}
        >
          <span class="sm:hidden">{kanal === 'beta' ? 'β' : kanalName.slice(0, 1)}</span>
          <span class="hidden sm:inline">{kanalName}</span>
        </span>
      {/if}
      <!-- Während der Einrichtung keine Apps: es gibt nur die Einrichtung. -->
      {#if !einrichten}
        <AppLauncher />
        <!-- Was offen ist: der Reiter der App, dahinter die Fenster (Steckplatz, etwa der Desktop). -->
        <!-- Ohne Hinterlegung: vorn ist, was hell geschrieben steht; der Rest ist grau. -->
        <div class="relative flex min-w-0 items-center gap-0.5">
          <CurrentAppTab />
          <SlotOutlet name="header-start" />
        </div>
      {/if}
      <!-- Reiter gibt es hier nicht mehr: jede App ordnet ihre Seiten in ihrer
           eigenen Seitenleiste (`AppSidebarLayout`). -->
      <div class="flex-1"></div>
      {#if !einrichten}
        <!-- Steckplatz für ein System-Modul, etwa die Taskleiste des Desktops. -->
        <SlotOutlet name="header-end" />
      {/if}
      {@render kopfzeile()}
    </header>
  {/if}

  <!--
    Die Fehlergrenze: wirft eine Seite beim Zeichnen, steht hier die Meldung
    statt eines weissen Schirms - Kopfzeile und App-Menü bleiben, man kommt in
    jede andere App. Nach einem Seitenwechsel setzt `afterNavigate` sie zurück,
    ein Fehler bleibt also nicht an der nächsten Seite hängen.
  -->
  {#if brand.overrides.options.background_everywhere}
    <!-- Das Hintergrundbild hinter jeder App (Einstellungen → Darstellung), hell und dunkel.
         Ein leichter Schleier hält Überschriften lesbar, die direkt darauf stehen. -->
    <BackgroundImage light={brand.dashboardBackground} dark={brand.dashboardBackgroundDark} veil />
  {/if}
  <!-- Inhalt oben, der Lizenzhinweis immer am unteren Rand. -->
  <div class="relative z-10 flex min-h-[calc(100dvh-3rem)] flex-col">
    <!-- Streifen über dem Inhalt, etwa „Übungsmodus – nichts wird gespeichert“ (`core.onboarding`). -->
    <Contributions name="core.shell.banner" />
    <!-- `main`: Bildschirmleser springen zum Inhalt (axe: landmark-one-main, region). -->
    <main class="flex-1">
      <svelte:boundary onerror={onPageError}>
        <!-- Eine öffentliche Seite gilt auch für den, dessen Gruppe die App nicht hat. -->
        {#if einrichten && !aufEinrichtung}
          <!-- Ein Administrator ist schon unterwegs zur Einrichtung. -->
          {#if !$currentUser?.is_staff}<SetupPendingPanel />{/if}
        {:else if aktiv && !modules.isAvailable(aktiv.id) && !(oeffentlich && modules.isForbidden(aktiv.id))}
          <ModuleOffPanel label={aktiv.label} forbidden={modules.isForbidden(aktiv.id)} />
        {:else if aktiveErweiterung && !modules.isAvailable(aktiveErweiterung.id)}
          <ModuleOffPanel label={aktiveErweiterung.label} />
        {:else}
          {@render children?.()}
        {/if}
        {#snippet failed(error)}
          <ErrorPanel message={(error as Error)?.message ?? String(error)} retry={resetPage} />
        {/snippet}
      </svelte:boundary>
    </main>

    {#if !eingebettet}
      <!--
        Der Lizenzhinweis, den licenses/ADDITIONAL-TERMS.md (AGPL Abschnitt 7(b)) schützt - er
        bleibt auch in veränderten Fassungen stehen, auf jeder Seite. Unauffällig: nur
        der Text. Der Link zum Quellcode (AGPL Abschnitt 13) kommt dazu, sobald das
        Repository öffentlich ist. In einem Fenster (eingebettet) steht er nicht noch einmal.
      -->
      {@render lizenz()}
    {/if}
  </div>

  <!--
    Die Fensterebene - nach dem Inhalt und ausserhalb der Fehlergrenze: wirft
    eine Seite, bleiben die Fenster offen. Sie bleibt auch beim Seitenwechsel,
    weil die Hülle bleibt.
  -->
  {#if !eingebettet && !einrichten}
    <SlotOutlet name="overlay" />
    <!--
      Unten rechts, über den Fenstern (`z-[45]`) und unter Kopfzeile und Dialogen: was ein Modul dort
      zeigt (`floating`), etwa der Knopf des Chats. Die Ebene fängt keine Klicks, nur ihre Teile.
    -->
    {#if modules.slots('floating').length || modules.contributions('core.shell.floating').length}
      <div
        class="pointer-events-none fixed right-4 bottom-4 z-[46] flex flex-col items-end gap-2 pb-[env(safe-area-inset-bottom)] *:pointer-events-auto sm:right-6 sm:bottom-6"
      >
        <!-- Neben dem Steckplatz (ein Modul) die Beiträge mehrerer, etwa „Erste Schritte“ (`core.onboarding`). -->
        <Contributions name="core.shell.floating" />
        <SlotOutlet name="floating" />
      </div>
    {/if}
  {/if}
{:else if oeffentlich}
  <!-- Eine öffentliche Seite ohne Anmeldung: Logo, Helligkeit und Lizenzhinweis,
       aber kein App-Knopf, keine Steckplätze, kein Konto. -->
  <header
    class="bar-surface safe-area-x sticky top-0 z-50 flex h-12 shrink-0 items-center gap-1 border-b [--safe-min:0.75rem] sm:[--safe-min:1rem]"
  >
    {#if brand.portal && !brand.portal.logo}
      <span class="m-1 px-1 text-sm font-semibold tracking-tight">{brand.name}</span>
    {:else}
      <img src={brand.logoLight} alt={brand.name} class="m-1 h-6 w-auto dark:hidden" />
      <img src={brand.logoDark} alt={brand.name} class="m-1 hidden h-6 w-auto dark:block" />
    {/if}
    <div class="flex-1"></div>
    {@render helligkeit()}
  </header>
  <div class="flex min-h-[calc(100dvh-3rem)] flex-col">
    <main class="flex-1">
      <svelte:boundary onerror={onPageError}>
        {@render children?.()}
        {#snippet failed(error)}
          <ErrorPanel message={(error as Error)?.message ?? String(error)} retry={resetPage} />
        {/snippet}
      </svelte:boundary>
    </main>
    {@render lizenz()}
  </div>
{:else}
  <!-- Angemeldet ist man hier nicht: kein App-Knopf, keine Module, kein Konto.
       Die Anmeldeseite bringt ihren eigenen Rahmen mit und füllt die Höhe; der
       Lizenzhinweis steht ganz unten. -->
  <div class="flex min-h-dvh flex-col">
    <main class="grid flex-1">
      {@render children?.()}
    </main>
    <div class="relative z-10">{@render lizenz()}</div>
  </div>
{/if}

<!-- Einmal für die ganze App, und außerhalb des Ladezweigs: die Frage
     „wirklich?" kann aus jeder Seite und aus jeder Komponente darin kommen. -->
<ConfirmDialog />
{#if $currentUser}<ReauthHost />{/if}
<WhatsNewDialog />
{#if $currentUser && !portalStart}<BugReportDialog />{/if}

<!-- Toast für das, was außer Sicht fertig wird - Export, Import, Passwortwechsel.
     Was dort fertig wird, wo man geklickt hat, meldet sich weiter an der Stelle
     selbst; ein Toast für einen Knopf, den man gerade ansieht, ist doppelt. -->
<!-- Alle Meldungen unten rechts: Toasts, Verbindung, neue Fassung. -->
<Toaster position="bottom-right" />

<!-- Ob der Server da ist, und ob eine neue Fassung bereitsteht - beides gilt
     auch auf der Anmeldeseite. -->
<ConnectionBanner />
<UpdateNotice />
<EditionNotice />
