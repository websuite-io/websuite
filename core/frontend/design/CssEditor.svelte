<script lang="ts">
  import { onMount } from 'svelte';
  import { theme as brightness } from '#core/design/theme.ts';
  import type { Monaco } from '#core/design/monaco.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';

  /**
   * Ein CSS-Editor mit dem Core von VS Code.
   *
   * Monaco wird erst geholt, wenn diese Komponente tatsächlich im Dokument
   * steht - siehe den langen Kommentar in `core/frontend/design/monaco.ts`. Bis er da ist,
   * steht hier ein einfaches Textfeld: tippen können soll man sofort, und
   * wenn das Nachladen scheitert, bleibt es dabei, statt dass gar nichts geht.
   */

  interface Props {
    value: string;
    /** Zum Einordnen der Fehleranzeige, z. B. `design.css`. */
    fileName?: string;
    height?: string;
    onchange: (value: string) => void;
  }

  let { value, fileName = 'design.css', height = '20rem', onchange }: Props = $props();

  let host = $state<HTMLDivElement | null>(null);
  let monaco = $state<Monaco | null>(null);
  let failed = $state(false);
  let editor: ReturnType<Monaco['editor']['create']> | null = null;

  onMount(() => {
    let disposed = false;

    void (async () => {
      let mod: typeof import('#core/design/monaco.ts');
      try {
        mod = await import('#core/design/monaco.ts');
      } catch (error) {
        console.error('[CssEditor] Monaco konnte nicht geladen werden:', error);
        failed = true;
        return;
      }
      if (disposed || !host) return;

      const api = mod.loadMonaco();
      mod.applyEditorTheme($brightness === 'dark');

      editor = api.editor.create(host, {
        value,
        language: 'css',
        automaticLayout: true,
        minimap: { enabled: true },
        scrollBeyondLastLine: false,
        tabSize: 2,
        fontSize: 13,
        lineNumbersMinChars: 3,
        padding: { top: 8, bottom: 8 },
        // Die eigene Datei bekommt einen Namen, damit die Fehleranzeige sie
        // benennen kann statt „Untitled".
        ariaLabel: fileName
      });

      editor.onDidChangeModelContent(() => {
        const next = editor?.getValue() ?? '';
        if (next !== value) onchange(next);
      });

      monaco = api;
    })();

    return () => {
      disposed = true;
      editor?.getModel()?.dispose();
      editor?.dispose();
      editor = null;
    };
  });

  // Der Editor muss sich mitverfärben - er ist das eine Fenster, in dem man
  // das Design gerade ändert.
  $effect(() => {
    const dark = $brightness === 'dark';
    if (!monaco) return;
    void import('#core/design/monaco.ts').then((mod) => mod.applyEditorTheme(dark));
  });

  // Von außen gesetzter Text (Vorgabe gewählt, zurückgesetzt) muss ankommen,
  // ohne den Cursor zu verwerfen, während jemand tippt.
  $effect(() => {
    const next = value;
    if (editor && editor.getValue() !== next) editor.setValue(next);
  });
</script>

{#if failed}
  <textarea
    {value}
    rows={12}
    spellcheck="false"
    class="w-full rounded-md border bg-card p-3 font-mono text-sm"
    oninput={(event) => onchange(event.currentTarget.value)}
  ></textarea>
  <p class="mt-1 text-xs text-muted-foreground">
    {t('design.css.failed')}
  </p>
{:else}
  <div class="overflow-hidden rounded-md border">
    <div bind:this={host} style={`height: ${height}`}></div>
  </div>
  {#if !monaco}
    <p class="mt-1 text-xs text-muted-foreground">{t('design.css.loading')}</p>
  {/if}
{/if}
