<script lang="ts">
  import { imageIsDark } from './imageBrightness';

  /**
   * Ein Hintergrundbild aus den Einstellungen (Darstellung) - fest hinter allem, je eins
   * für hell und dunkel; welches gilt, entscheidet dieselbe Klasse `dark` wie überall.
   * `veil` legt einen Schleier in der Hintergrundfarbe darüber, damit Text darauf lesbar bleibt.
   *
   * Im hellen Modus richtet sich der Schleier nach dem Bild: Ein dunkles Foto (oft dasselbe wie
   * im dunklen Modus) bekommt mehr davon, ein helles weniger. Weichgezeichnet wird nicht - das Bild
   * bleibt in beiden Modi scharf (gewünscht am 20.10.2026).
   */
  let { light, dark, veil = false }: { light: string | null; dark: string | null; veil?: boolean } = $props();

  let lightIsDark = $state(false);

  $effect(() => {
    const url = light;
    lightIsDark = false;
    if (!url || !veil) return;
    let current = true;
    void imageIsDark(url).then((isDark) => {
      if (current) lightIsDark = isDark;
    });
    return () => {
      current = false;
    };
  });
</script>

{#if light || dark}
  <div class="pointer-events-none fixed inset-0 z-0" aria-hidden="true">
    {#if light}<div class="absolute inset-0 bg-cover bg-center dark:hidden" style="background-image: url('{light}')"></div>{/if}
    {#if dark}<div class="absolute inset-0 hidden bg-cover bg-center dark:block" style="background-image: url('{dark}')"></div>{/if}
    {#if veil}
      <!-- Hell: ein dunkles Foto unter mehr Schleier, ein helles unter weniger - scharf, ohne Weichzeichnung. -->
      <div class="absolute inset-0 dark:hidden {lightIsDark ? 'bg-background/62' : 'bg-background/40'}"></div>
      <div class="absolute inset-0 hidden bg-background/55 dark:block"></div>
    {/if}
  </div>
{/if}
