<script lang="ts">
  import { confirmDialog } from '#core/shell/confirmDialog.svelte.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';

  /**
   * Der Dialog, der `window.confirm` ersetzt. Einmal im Wurzel-Layout
   * gemountet, gefüttert aus `confirmDialog`.
   *
   * Es ist ein natives `<dialog>` mit `showModal()`, kein nachgebautes
   * Overlay. Das bringt die Fokusfalle, Escape, die Fokus-Rückgabe an den
   * auslösenden Knopf und einen `inert` gestellten Hintergrund mit - und es
   * liegt im Top Layer, also über der klebenden Navigationsleiste, ohne dass
   * irgendwo eine z-index-Zahl geraten werden müsste.
   */

  let dialog = $state<HTMLDialogElement | null>(null);
  /** Was am `<body>` stand, bevor das Scrollen gesperrt wurde. */
  let scrollLock = { overflow: '', paddingRight: '' };

  let request = $derived(confirmDialog.request);

  // Nur das Öffnen läuft über den Effekt. Geschlossen wird immer über
  // `answer()`, damit „Versprechen auflösen" und „Dialog zu" in einer festen
  // Reihenfolge stehen.
  $effect(() => {
    const element = dialog;
    if (!element || !request || element.open) return;

    // Die Bildlaufleiste verschwindet mit dem Sperren; ihre Breite wird als
    // Innenabstand nachgereicht, sonst ruckt die Seite beim Öffnen zur Seite.
    const gutter = window.innerWidth - document.documentElement.clientWidth;
    scrollLock = {
      overflow: document.body.style.overflow,
      paddingRight: document.body.style.paddingRight
    };
    document.body.style.overflow = 'hidden';
    if (gutter > 0) document.body.style.paddingRight = `${gutter}px`;

    element.showModal();

    // `showModal()` nimmt den ersten fokussierbaren Knopf - das wäre der
    // bestätigende. Bei einer Frage, die Daten kostet, gehört der Fokus auf
    // den Abbruch.
    if (request.destructive) {
      element.querySelector<HTMLButtonElement>('[data-confirm-cancel]')?.focus();
    }
  });

  function answer(confirmed: boolean) {
    // Erst auflösen, dann schließen: die Fortsetzung des `await` ist damit ein
    // Microtask im selben Klick und behält die Nutzergeste, an der in der
    // Sprechübung der Kamerazugriff hängt.
    request?.settle(confirmed);
    dialog?.close();
  }

  function handleCancel(event: Event) {
    // Escape. Der Standardweg würde schließen, ohne zu antworten - dann hinge
    // das Versprechen für immer und der Aufrufer käme nie weiter.
    event.preventDefault();
    answer(false);
  }

  function restoreScroll() {
    document.body.style.overflow = scrollLock.overflow;
    document.body.style.paddingRight = scrollLock.paddingRight;
  }
</script>

<!--
  Absichtlich kein Klick auf den Schleier: bei einer Entscheidung ist
  Klick-ins-Leere die falsche Geste - man verwirft sie versehentlich. Escape
  und „Abbrechen" sind die zwei Auswege, und damit braucht diese Datei keine
  einzige a11y-Ausnahme.
-->
<dialog
  bind:this={dialog}
  aria-labelledby="confirm-dialog-title"
  aria-describedby="confirm-dialog-description"
  oncancel={handleCancel}
  onclose={restoreScroll}
  class="m-auto w-[calc(100%-2rem)] max-w-sm rounded-lg border bg-card p-6 text-card-foreground shadow-lg"
>
  {#if request}
    <h2 id="confirm-dialog-title" class="text-lg font-semibold leading-none tracking-tight">
      {request.title}
    </h2>
    <p id="confirm-dialog-description" class="mt-2 text-sm text-muted-foreground">
      {request.description}
    </p>
    <div class="mt-6 flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
      <Button variant="outline" data-confirm-cancel onclick={() => answer(false)}>
        {request.cancelLabel ?? t('common.cancel')}
      </Button>
      <Button
        variant={request.destructive ? 'destructive' : 'default'}
        onclick={() => answer(true)}
      >
        {request.confirmLabel}
      </Button>
    </div>
  {/if}
</dialog>

<style>
  /*
   * Nur ein Einblenden, kein Ausblenden. Das Versprechen muss im Klick
   * aufgelöst werden; eine Abgangsanimation würde die Nutzergeste für die
   * Kamera zerreißen - siehe `answer()`.
   */
  dialog[open] {
    animation: panel-in 120ms ease-out;
  }

  dialog[open]::backdrop {
    animation: backdrop-in 120ms ease-out;
  }

  @keyframes panel-in {
    from {
      opacity: 0;
      transform: translateY(4px) scale(0.98);
    }
  }

  @keyframes backdrop-in {
    from {
      opacity: 0;
    }
  }

  @media (prefers-reduced-motion: reduce) {
    dialog[open],
    dialog[open]::backdrop {
      animation: none;
    }
  }
</style>
