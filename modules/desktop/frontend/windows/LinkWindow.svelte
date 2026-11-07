<script lang="ts">
  import { onMount } from 'svelte';
  import { ExternalLink } from '@lucide/svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Progress } from '#core/design/ui/progress/index.ts';
  import { safeWebUrl } from '#core/design/safeHref.ts';
  import { linkSandbox } from '../lib/sandbox';
  import { frameCheck } from '../lib/frameCheck';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import type { WindowProps } from '#core/shell/windows.ts';

  /**
   * Eine fremde Seite im Fenster - übernommen aus `IframeApp.svelte` im
   * WebSuite-Frontend. Ohne eigenen Rahmen: die Titelleiste trägt Adresse und
   * Ausweg. Viele Dienste verbieten das Einrahmen (X-Frame-Options,
   * frame-ancestors) und bleiben dann leer - erkennen lässt sich das aus einem
   * Skript nicht, deshalb öffnet ein Klick auf den Titel immer einen Tab.
   *
   * `jump`: die Adresse ist eine bestimmte Stelle der App (etwa ihre API-Schlüssel). Die Adresse
   * einer fremden Seite im Rahmen kann die App nicht lesen - nur, *dass* sie neu geladen hat.
   * Darum steht „Zu … springen“ immer neben dem Titel und wird hervorgehoben, sobald die Seite
   * gewechselt hat (etwa nach der Anmeldung auf der Startseite gelandet).
   *
   * **Ladeanzeige** (Desktop 0.4): ein Balken, bis der Rahmen `load` meldet. Kommt nach
   * {@link SLOW_MS} nichts, steht da, dass sich die Seite vielleicht nicht einbetten lässt, mit
   * „Im Tab öffnen“. Ob ein Dienst das Einrahmen verbietet, verrät der Browser keinem Skript - auch
   * ein verbotener Rahmen meldet `load`.
   *
   * **Einbetten verboten** (Desktop 1.0): zugleich fragt das Fenster den Server
   * (`lib/frameCheck.ts`), der die Kopfzeilen der Seite liest. Verbietet sie den Rahmen, zeigt es
   * gleich „Im Tab öffnen“ statt leer zu bleiben; „Trotzdem laden“ lädt den Rahmen doch. Weiß der
   * Server es nicht, bleibt es beim Warten.
   *
   * **`sandbox`** (`lib/sandbox.ts`): Skripte, Formulare, eigene Kekse (Anmeldung) und neue Tabs darf
   * die Seite; die App selbst wegnavigieren (`allow-top-navigation`) nicht. Die eigene Herkunft nie mit
   * `allow-same-origin` - `openLink` gibt sie ohnehin ans Fenster für Seiten.
   */
  const SLOW_MS = 8000;
  let { params, setAction }: WindowProps<{ url?: string; jump?: string }> = $props();

  let src = $derived(safeWebUrl(params.url));
  /** Zeigt die Adresse auf die App selbst (etwa aus gespeicherten Fenstern), ohne `allow-same-origin`. */
  let sandbox = $derived(linkSandbox(src, window.location.origin));
  /** Neu laden an der Startadresse: dieselbe `src` lädt nicht neu, ein neuer Rahmen schon. */
  let round = $state(0);
  let loads = 0;

  /** Der Rahmen hat noch nicht geladen. */
  let loading = $state(true);
  /** So weit steht der Balken - er nähert sich 90 %, bis `load` kommt. */
  let progress = $state(10);
  let slow = $state(false);
  /** Die Seite verbietet das Einbetten (Urteil des Servers) - dann kein Rahmen, sondern der Ausweg. */
  let blocked = $state(false);
  let ticker: ReturnType<typeof setInterval> | undefined;
  let slowTimer: ReturnType<typeof setTimeout> | undefined;

  function startLoading() {
    loading = true;
    slow = false;
    progress = 10;
    clearInterval(ticker);
    clearTimeout(slowTimer);
    ticker = setInterval(() => (progress += (90 - progress) * 0.12), 250);
    slowTimer = setTimeout(() => (slow = true), SLOW_MS);
  }

  function stopLoading() {
    clearInterval(ticker);
    clearTimeout(slowTimer);
    loading = false;
    slow = false;
  }

  function openTab() {
    if (src) window.open(src, '_blank', 'noopener,noreferrer');
  }

  function show(highlight: boolean) {
    if (!params.jump) return;
    setAction({ label: t('desktop.window.jumpTo', { label: params.jump }), highlight, run: jump });
  }

  function jump() {
    loads = 0;
    round += 1;
    show(false);
    startLoading();
  }

  function loaded() {
    stopLoading();
    loads += 1;
    // Das erste Laden ist die Stelle selbst; jedes weitere ein Wechsel woandershin.
    if (loads > 1) show(true);
  }

  function loadAnyway() {
    loads = 0;
    blocked = false;
    startLoading();
  }

  onMount(() => {
    show(false);
    startLoading();
    const asked = src;
    void frameCheck(asked).then((verdict) => {
      // Auch nach `load`: ein verbotener Rahmen meldet es ebenso, meist schneller als der Server.
      if (verdict === false && asked === src) {
        stopLoading();
        blocked = true;
      }
    });
    return () => {
      stopLoading();
      setAction(null);
    };
  });
</script>

<div class="relative h-full w-full">
  {#if loading}
    <Progress value={progress} class="absolute inset-x-0 top-0 z-10 h-0.5 rounded-none" aria-label={t('desktop.window.loading')} />
  {/if}
  {#if blocked}
    <div class="bg-background flex h-full items-center justify-center p-4">
      <div role="status" class="bg-card max-w-sm space-y-4 rounded-lg border border-dashed p-4 sm:p-5">
        <p class="text-sm">{t('desktop.window.blocked')}</p>
        <div class="flex flex-wrap justify-end gap-2">
          <Button variant="ghost" onclick={loadAnyway}>{t('desktop.window.loadAnyway')}</Button>
          <Button onclick={openTab}><ExternalLink />{t('desktop.window.openTab')}</Button>
        </div>
      </div>
    </div>
  {:else}
    {#key round}
      <iframe
        {src}
        title={t('desktop.window.website')}
        class="block h-full w-full border-0"
        referrerpolicy="no-referrer"
        {sandbox}
        onload={loaded}
      ></iframe>
    {/key}
  {/if}
  {#if slow && !blocked}
    <div class="absolute inset-0 flex items-center justify-center p-4">
      <div role="status" class="bg-card max-w-sm space-y-4 rounded-lg border p-4 shadow-md sm:p-5">
        <p class="text-sm">{t('desktop.window.slow')}</p>
        <div class="flex flex-wrap justify-end gap-2">
          <Button variant="ghost" onclick={() => (slow = false)}>{t('desktop.window.keepWaiting')}</Button>
          <Button onclick={openTab}><ExternalLink />{t('desktop.window.openTab')}</Button>
        </div>
      </div>
    </div>
  {/if}
</div>
