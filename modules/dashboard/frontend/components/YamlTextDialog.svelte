<!--
  „Als Text bearbeiten“ (Dashboard 0.3): das ganze Dashboard als YAML. „Prüfen“ zeigt Zeile und
  Grund jedes Fehlers, „Speichern“ übernimmt - mit denselben Regeln wie der Import. Was der Text
  nicht zeigt (Geheimnisse, Widgets eines abgeschalteten Moduls), bleibt erhalten (`carryOver`).
-->
<script lang="ts">
  import * as Dialog from '#core/design/ui/dialog/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Textarea } from '#core/design/ui/textarea/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import type { RegisteredWidget } from '#core/shell/widgets.ts';
  import { Check } from '@lucide/svelte';
  import type { DashboardState } from '../lib/layout';
  import { carryOver, describe, exportYaml, parseDashboardYaml, type ImportContext, type ImportResult } from '../lib/yamlFormat';
  import YamlReport from './YamlReport.svelte';

  interface Props {
    open: boolean;
    current: DashboardState | null;
    context: ImportContext;
    widgets: Map<string, RegisteredWidget>;
    onsave: (next: DashboardState) => void;
  }

  let { open = $bindable(), current, context, widgets, onsave }: Props = $props();

  let text = $state('');
  let result = $state<ImportResult | null>(null);
  let area = $state<HTMLTextAreaElement | null>(null);

  // Beim Öffnen der Stand von jetzt; danach gehört der Text dem Nutzer.
  let wasOpen = false;
  $effect(() => {
    if (open && !wasOpen && current) {
      text = exportYaml(current, widgets);
      result = null;
    }
    wasOpen = open;
  });

  /** Der Text, dessen Bericht schon zu sehen war - ein zweites „Speichern“ nimmt ihn so. */
  let seen = '';

  function check(): ImportResult {
    seen = text;
    result = parseDashboardYaml(text, { ...context, keepTypes: current?.boards.flatMap((b) => b.widgets.map((w) => w.type)) });
    return result;
  }

  function save() {
    const before = result?.ok && seen === text;
    const checkedResult = check();
    if (!checkedResult.ok || !current) return;
    // Fällt etwas weg (Widget, Feld), erst den Bericht zeigen; „Speichern“ noch einmal übernimmt.
    const losses = checkedResult.report.skipped.length + checkedResult.report.notes.length;
    if (losses && !before) {
      seen = text;
      return;
    }
    onsave(carryOver(current, checkedResult.report.boards, widgets));
  }

  /** Die Zeile im Text markieren und hinscrollen. */
  function gotoLine(line: number) {
    if (!area) return;
    const lines = text.split('\n');
    const start = lines.slice(0, line - 1).reduce((sum, l) => sum + l.length + 1, 0);
    area.focus();
    area.setSelectionRange(start, start + (lines[line - 1]?.length ?? 0));
    const height = parseFloat(getComputedStyle(area).lineHeight) || 16;
    area.scrollTop = Math.max(0, (line - 3) * height);
  }

  const problems = $derived(result?.ok ? result.report.skipped.length + result.report.notes.length : 0);
</script>

<Dialog.Root bind:open>
  <Dialog.Content class="max-h-[92dvh] overflow-y-auto sm:max-w-3xl">
    <Dialog.Header>
      <Dialog.Title>{t('dashboard.yaml.text.title')}</Dialog.Title>
      <Dialog.Description>{t('dashboard.yaml.text.description')}</Dialog.Description>
    </Dialog.Header>

    <div class="space-y-4">
      <Textarea
        bind:ref={area}
        bind:value={text}
        oninput={() => (result = null)}
        aria-label={t('dashboard.yaml.text.title')}
        spellcheck={false}
        wrap="off"
        aria-invalid={result && !result.ok ? true : undefined}
        class="field-sizing-fixed h-[50dvh] resize-y font-mono text-xs leading-5 md:text-xs"
      />

      {#if result && !result.ok}
        <p class="flex flex-wrap items-baseline gap-x-2 text-sm text-destructive" role="alert">
          {#if result.error.line}
            {@const errorLine = result.error.line}
            <button type="button" class="font-mono underline underline-offset-2" title={t('dashboard.yaml.text.goto')} onclick={() => gotoLine(errorLine)}>
              {t('dashboard.yaml.line', { line: errorLine })}:
            </button>
          {/if}
          <span>{describe(result.error, t)}</span>
        </p>
      {:else if result?.ok}
        {#if problems === 0}
          <p class="flex items-center gap-1.5 text-sm text-muted-foreground"><Check class="size-4 text-success" /> {t('dashboard.yaml.text.ok')}</p>
        {:else}
          <YamlReport report={result.report} {widgets} pages={false} online={gotoLine} />
        {/if}
      {/if}
    </div>

    <Dialog.Footer>
      <Button variant="outline" onclick={check}>{t('dashboard.yaml.text.check')}</Button>
      <Button onclick={save}>{t('dashboard.yaml.text.save')}</Button>
    </Dialog.Footer>
  </Dialog.Content>
</Dialog.Root>
