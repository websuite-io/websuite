<!--
  „YAML importieren“ (Dashboard 0.3): Datei wählen oder einfügen → Vorschau mit allem, was
  übersprungen wird → ersetzen oder als neue Seiten anhängen. Gespeichert wird erst beim Knopf;
  der Server prüft die Anordnung dann noch einmal (`backend/state.py`).
-->
<script lang="ts">
  import * as Dialog from '#core/design/ui/dialog/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Textarea } from '#core/design/ui/textarea/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import type { RegisteredWidget } from '#core/shell/widgets.ts';
  import { FileUp } from '@lucide/svelte';
  import { describe, parseDashboardYaml, YAML_MAX_BYTES, type ImportContext, type ImportResult } from '../lib/yamlFormat';
  import YamlReport from './YamlReport.svelte';

  interface Props {
    open: boolean;
    context: ImportContext;
    widgets: Map<string, RegisteredWidget>;
    onimport: (result: Extract<ImportResult, { ok: true }>['report'], mode: 'replace' | 'append') => void;
  }

  let { open = $bindable(), context, widgets, onimport }: Props = $props();

  let text = $state('');
  let fileName = $state('');
  let readError = $state('');
  let input = $state<HTMLInputElement | null>(null);
  /** Geprüft wird kurz nach der letzten Eingabe, nicht bei jedem Zeichen. */
  let checked = $state('');
  let timer: ReturnType<typeof setTimeout> | null = null;

  $effect(() => {
    const current = text;
    if (timer) clearTimeout(timer);
    timer = setTimeout(() => (checked = current), 250);
    return () => {
      if (timer) clearTimeout(timer);
    };
  });

  $effect(() => {
    if (!open) {
      text = '';
      checked = '';
      fileName = '';
      readError = '';
    }
  });

  const result = $derived(checked.trim() ? parseDashboardYaml(checked, context) : null);
  const ready = $derived(result?.ok && checked === text ? result.report : null);

  async function pick(event: Event) {
    const file = (event.currentTarget as HTMLInputElement).files?.[0];
    (event.currentTarget as HTMLInputElement).value = '';
    if (!file) return;
    readError = '';
    if (file.size > YAML_MAX_BYTES) {
      readError = t('dashboard.yaml.error.tooLarge', { max: YAML_MAX_BYTES / 1024 });
      return;
    }
    try {
      text = await file.text();
      checked = text;
      fileName = file.name;
    } catch {
      readError = t('dashboard.yaml.import.readFailed');
    }
  }

</script>

<Dialog.Root bind:open>
  <Dialog.Content class="max-h-[90dvh] overflow-y-auto sm:max-w-2xl">
    <Dialog.Header>
      <Dialog.Title>{t('dashboard.yaml.import.title')}</Dialog.Title>
      <Dialog.Description>{t('dashboard.yaml.import.description')}</Dialog.Description>
    </Dialog.Header>

    <div class="space-y-4">
      <div class="flex flex-wrap items-center gap-2">
        <input
          bind:this={input}
          type="file"
          accept=".yaml,.yml,application/yaml,text/yaml,text/plain"
          class="hidden"
          onchange={pick}
        />
        <Button variant="outline" size="sm" onclick={() => input?.click()}>
          <FileUp /> {t('dashboard.yaml.import.choose')}
        </Button>
        {#if fileName}<span class="truncate font-mono text-xs text-muted-foreground">{fileName}</span>{/if}
      </div>

      <Textarea
        bind:value={text}
        aria-label={t('dashboard.yaml.import.text')}
        placeholder={t('dashboard.yaml.import.paste')}
        spellcheck={false}
        aria-invalid={result && !result.ok ? true : undefined}
        class="field-sizing-fixed h-40 resize-y font-mono text-xs md:text-xs"
      />

      {#if readError}
        <p class="text-sm text-destructive">{readError}</p>
      {:else if result && !result.ok}
        <p class="text-sm text-destructive">
          {#if result.error.line}<span class="font-mono">{t('dashboard.yaml.line', { line: result.error.line })}:</span>{/if}
          {describe(result.error, t)}
        </p>
      {:else if result?.ok}
        <YamlReport report={result.report} {widgets} />
      {/if}
    </div>

    <Dialog.Footer>
      <Button variant="outline" onclick={() => (open = false)}>{t('common.cancel')}</Button>
      <Button variant="outline" disabled={!ready || ready.boards.length === 0} onclick={() => ready && onimport(ready, 'append')}>
        {t('dashboard.yaml.import.append')}
      </Button>
      <Button disabled={!ready || ready.boards.length === 0} onclick={() => ready && onimport(ready, 'replace')}>
        {t('dashboard.yaml.import.replace')}
      </Button>
    </Dialog.Footer>
  </Dialog.Content>
</Dialog.Root>
