<script lang="ts" module>
  /** Gesetzt von `AppSidebarLayout`: Rand und Breite kommen schon von dort. */
  export const IN_APP_LAYOUT = Symbol('in-app-layout');
</script>

<script lang="ts">
  import { getContext, type Snippet } from 'svelte';

  /**
   * Der Rahmen jeder Seite.
   *
   * Die Inhaltsbreite ist eine Prop, keine Klasse.
   *
   * Als Klasse sass sie auf demselben Element wie die 1400er Deckelung und
   * verlor still gegen sie: die Deckelung stand in `app.css` ausserhalb jedes
   * `@layer` und schlug damit jedes `max-w-*` auf demselben Element - egal wie
   * spezifisch und egal in welcher Reihenfolge. Drei Seiten waren ab 1536 px
   * unbemerkt 1400 px breit. Hier sitzt die Deckelung aussen (`page-shell`)
   * und die Inhaltsbreite auf einem Kind - die Falle ist nicht mehr
   * erreichbar.
   *
   * Die Namen sind nach Breite geordnet, damit `lg` nie schmaler ist als `md`.
   *
   * In der App gilt `full` - die eine Inhaltsbreite aus `page-shell`, auf jeder Seite gleich.
   * Schmaler nur Seiten ausserhalb der App: Anmeldung (`sm`), Einrichtung (`md`).
   */
  const WIDTHS = {
    sm: 'mx-auto w-full max-w-sm',
    md: 'mx-auto w-full max-w-3xl',
    lg: 'mx-auto w-full max-w-4xl',
    xl: 'mx-auto w-full max-w-5xl',
    full: 'w-full'
  } as const;

  type PageWidth = keyof typeof WIDTHS;

  interface Props {
    width?: PageWidth;
    /** Kommt auf das innere Element, also dorthin, wo der Inhalt steht. */
    class?: string;
    /**
     * Abstand oben und unten (`pt-6 md:pt-8 pb-8`) - die Seiten setzen keinen
     * eigenen (Designrichtlinie). Aus für Seiten mit eigenem Aufbau
     * (Anmeldung, Einstellungen, eine App im ganzen Fenster).
     */
    padded?: boolean;
    children: Snippet;
  }

  let { width = 'full', class: klass = '', padded = true, children }: Props = $props();

  const inLayout = getContext<boolean>(IN_APP_LAYOUT) ?? false;
</script>

<!-- `animate-page-in`: jede Seite blendet beim Öffnen kurz ein (app.css, „Bewegung“). -->
{#if inLayout}
  <div class="animate-page-in {WIDTHS[width]} {klass}">
    {@render children()}
  </div>
{:else}
  <div class="page-shell {padded ? 'pt-6 pb-8 md:pt-8' : ''}">
    <div class="animate-page-in {WIDTHS[width]} {klass}">
      {@render children()}
    </div>
  </div>
{/if}
