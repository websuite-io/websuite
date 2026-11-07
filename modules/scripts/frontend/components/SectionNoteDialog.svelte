<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Textarea } from '#core/design/ui/textarea/index.ts';

  /**
   * Die eine Notiz zu einem Abschnitt, in einem Fenster über der Übung.
   *
   * Ein natives `<dialog>` mit `showModal()`, kein nachgebautes Overlay -
   * dieselbe Entscheidung wie beim Bestätigungsdialog und aus denselben
   * Gründen: Fokusfalle, Escape, Fokus zurück an den auslösenden Knopf und
   * ein `inert` gestellter Hintergrund kommen mit, und es liegt im Top Layer,
   * also über der klebenden Navigationsleiste, ohne geratene z-index-Zahl.
   *
   * Trotzdem nicht `ConfirmDialog` erweitert: der beantwortet eine Frage mit
   * ja oder nein, hängt an einem Store und ist einmal im Wurzel-Layout
   * gemountet. Hier wird Text bearbeitet, und zwar an genau einer Stelle.
   */
  interface Props {
    open: boolean;
    /** Die gespeicherte Notiz. Leer heißt: es gibt noch keine. */
    text: string;
    onsave: (text: string) => void;
    onclose: () => void;
  }

  let { open, text, onsave, onclose }: Props = $props();

  let dialog = $state<HTMLDialogElement | null>(null);
  /** Was am `<body>` stand, bevor das Scrollen gesperrt wurde. */
  let scrollLock = { overflow: '', paddingRight: '' };
  /**
   * Bearbeitet wird eine Kopie. Abbrechen soll das Geschriebene verwerfen,
   * und die Zeile in der Datenbank wird erst beim Speichern angefasst.
   */
  let draft = $state('');

  $effect(() => {
    const element = dialog;
    if (!element) return;

    if (open && !element.open) {
      draft = text;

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
    } else if (!open && element.open) {
      element.close();
    }
  });

  function handleCancel(event: Event) {
    // Escape. Der Standardweg würde schließen, ohne dass die Seite es
    // mitbekommt - dann stünde `open` weiter auf true und der Knopf wäre tot.
    event.preventDefault();
    onclose();
  }

  function restoreScroll() {
    document.body.style.overflow = scrollLock.overflow;
    document.body.style.paddingRight = scrollLock.paddingRight;
  }
</script>

<dialog
  bind:this={dialog}
  aria-labelledby="section-note-title"
  oncancel={handleCancel}
  onclose={restoreScroll}
  class="m-auto w-[calc(100%-2rem)] max-w-md rounded-lg border bg-card p-6 text-card-foreground shadow-lg"
>
  <h2 id="section-note-title" class="text-lg font-semibold leading-none tracking-tight">
    {t('scripts.ui.notizZuDiesemAbschnitt')}
  </h2>
  <p class="mt-2 text-sm text-muted-foreground">
    {t('scripts.ui.nurFuerDichWirdNie')}
  </p>

  <!-- svelte-ignore a11y_autofocus -->
  <Textarea
    bind:value={draft}
    rows={5}
    spellcheck="true"
    autofocus
    placeholder={t('scripts.ui.zBEinstiegIstZu')}
    class="mt-4"
  />

  <div class="mt-6 flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
    <Button variant="outline" onclick={onclose}>{t('common.cancel')}</Button>
    <Button onclick={() => onsave(draft)}>{t('common.save')}</Button>
  </div>
</dialog>

<style>
  /* Nur ein Einblenden, kein Ausblenden: eine Abgangsanimation würde das
     Schließen gegen das `close()` aus dem Effekt laufen lassen. */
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
