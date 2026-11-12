<script lang="ts">
  /**
   * Prüfseite des Blockeditors - nur in der Entwicklung (`/dev/editor`), für `editor.browser.mjs`. Bindet den
   * Editor ein wie ein Modul, ohne Learn: Dokument laden, ändern, „speichern“ und lesen. Dateien gehen in die echte
   * Ablage des Core (`coreMedia`, Ort `core.dev:<konto>` - den gibt es nur bei `DEBUG`); das Dokument hält der
   * Browser (`localStorage`), damit es ein Neuladen übersteht.
   */
  import { onMount } from 'svelte';
  import { currentUser } from '#core/auth/auth.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import InfoHint from '#design/InfoHint.svelte';
  import PageShell from '#design/PageShell.svelte';
  import { Button } from '#design/ui/button/index.ts';
  import BlockEditor from './BlockEditor.svelte';
  import BlockPalette from './BlockPalette.svelte';
  import BlockView from './BlockView.svelte';
  import { Label } from '#design/ui/label/index.ts';
  import { Textarea } from '#design/ui/textarea/index.ts';
  import { fromMarkdown, toMarkdown } from './markdown.ts';
  import { coreMedia } from './media.ts';
  import { emptyDoc, type BlockDoc } from './schema.ts';

  let doc = $state<BlockDoc>({
    schemaVersion: 1,
    content: [
      { id: 'start', type: 'heading', attrs: { level: 1 }, text: [{ text: 'Blockeditor' }] },
      { id: 'eins', type: 'paragraph', text: [{ text: 'Ein ' }, { text: 'Absatz', marks: ['bold'] }, { text: '.' }] }
    ]
  });
  let saved = $state<BlockDoc>(emptyDoc());
  let markdown = $state('');
  let editor = $state<ReturnType<typeof BlockEditor> | null>(null);

  const media = $derived($currentUser ? coreMedia(`core.dev:${$currentUser.id}`) : undefined);
  const storageKey = $derived($currentUser ? `dev-editor:${$currentUser.id}` : '');

  onMount(() => {
    try {
      const stored = storageKey && localStorage.getItem(storageKey);
      if (stored) doc = saved = JSON.parse(stored);
      markdown = toMarkdown(saved);
    } catch {
      // Ohne gespeichertes Dokument beginnt die Seite neu.
    }
  });

  function save() {
    saved = $state.snapshot(doc) as BlockDoc;
    markdown = toMarkdown(saved);
    try {
      if (storageKey) localStorage.setItem(storageKey, JSON.stringify(saved));
    } catch {
      // Privates Fenster: dann eben nur bis zum Neuladen.
    }
  }
</script>

<PageShell width="xl">
  <div class="space-y-8">
    <h1 class="text-2xl font-bold tracking-tight">{t('editor.menu')}</h1>
    <div class="grid items-start gap-4 lg:grid-cols-[minmax(0,1fr)_16rem]">
      <section class="rounded-lg border bg-card p-4 sm:p-5">
        <BlockEditor bind:this={editor} bind:doc {media} label={t('editor.menu')} />
      </section>
      <aside class="rounded-lg border bg-card p-4 sm:p-5 lg:sticky lg:top-4">
        <div class="space-y-4">
          <h2 class="flex items-center gap-1 text-sm font-medium">{t('editor.menu')}<InfoHint text={t('editor.palette.hint')} /></h2>
          <BlockPalette {media} oninsert={(block) => editor?.insert(block)} />
        </div>
      </aside>
    </div>
    <div class="flex gap-2">
      <Button data-testid="save" onclick={save}>{t('common.save')}</Button>
      <Button variant="outline" onclick={() => (doc = fromMarkdown(markdown))}>{t('editor.markdownLoad')}</Button>
    </div>
    <section class="rounded-lg border bg-card p-4 sm:p-5" data-testid="view">
      <BlockView doc={saved} {media} />
    </section>
    <section class="space-y-1.5">
      <Label for="markdown">{t('editor.markdown')}</Label>
      <Textarea id="markdown" class="min-h-48 font-mono text-xs" bind:value={markdown} data-testid="markdown" />
    </section>
    <pre class="hidden" data-testid="json">{JSON.stringify(saved)}</pre>
  </div>
</PageShell>
