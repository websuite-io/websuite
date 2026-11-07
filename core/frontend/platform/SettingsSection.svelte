<script lang="ts">
  import type { Snippet } from 'svelte';
  import { Badge } from '#core/design/ui/badge/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import { Info, RotateCcw } from '@lucide/svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';

  /**
   * Ein Abschnitt der Einstellungsseite: Überschrift, Erklärung, Inhalt - und,
   * wenn etwas offen ist, die Marke „geändert" samt Knopf dagegen.
   *
   * Der Speichern-Knopf oben sagt nicht, *was* er schreiben wird. Diese Marke
   * sagt es, und der Knopf daneben nimmt es zurück.
   *
   * Ersetzt die sechs handgeschriebenen Abschnittsköpfe in `DesignSettings` und
   * die `rounded-lg border bg-card p-5`-Kästen der alten Seite - sechs Stellen,
   * die dasselbe meinten und sich langsam auseinanderentwickelt hatten.
   *
   * Der Inhalt steht in einem Kasten (`bg-card`, Rahmen) - so heben sich die
   * Abschnitte vom Hintergrund ab, und Trennlinien zwischen ihnen braucht es
   * nicht. Bringt der Inhalt selbst eine umrahmte Liste mit, `card={false}`.
   *
   * Die Beschreibung steht nicht als Absatz da, sondern erscheint erst beim
   * Überfahren (oder Fokus) der Überschrift; das ⓘ zeigt, dass es eine gibt.
   * Die Seiten sollen sich ohne Lesen bedienen lassen.
   */
  interface Props {
    title: string;
    description?: string;
    /** Zeigt den Verwerfen-Knopf und die Marke „geändert". */
    dirty?: boolean;
    ondiscard?: () => void;
    /** Inhalt im Kasten (Vorgabe); `false`, wenn er selbst umrahmt ist. */
    card?: boolean;
    children: Snippet;
  }

  let { title, description, dirty = false, ondiscard, card = true, children }: Props = $props();
</script>

<!-- Überschrift dicht am Kasten (8 px), damit beide sichtbar zusammengehören; zwischen den
     Abschnitten bleibt der grosse Abstand der Seite (`space-y-8`). -->
<section class="space-y-2">
  <div class="flex flex-wrap items-start justify-between gap-2">
    <h2 class="text-lg font-semibold tracking-tight">
      {#if description}
        <Hint text={description} delay={150} side="top">
          <span class="group/titel inline-flex cursor-help items-center gap-1.5">
            {title}
            <Info size={15} class="text-muted-foreground/60 transition-colors group-hover/titel:text-foreground" />
          </span>
        </Hint>
      {:else}
        {title}
      {/if}
    </h2>
    {#if dirty}
      <div class="flex items-center gap-2">
        <Badge variant="secondary">{t('settings.section.changed')}</Badge>
        <Button size="sm" variant="ghost" onclick={ondiscard}>
          <RotateCcw size={15} class="mr-1.5" />{t('settings.section.discard')}
        </Button>
      </div>
    {/if}
  </div>
  {#if card}
    <div class="space-y-4 rounded-lg border bg-card p-4 sm:p-5">
      {@render children()}
    </div>
  {:else}
    {@render children()}
  {/if}
</section>
