<!--
  Was ein Import übernimmt und was nicht - für die Vorschau beim Importieren und das Prüfen beim
  Bearbeiten als Text. Ein Klick auf eine Zeile springt im Text dorthin (`online`).
-->
<script lang="ts">
  import { Badge } from '#core/design/ui/badge/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import type { RegisteredWidget } from '#core/shell/widgets.ts';
  import { describe, preview, type ImportReport, type Message } from '../lib/yamlFormat';

  interface Props {
    report: ImportReport;
    widgets: Map<string, RegisteredWidget>;
    /** Die Seiten zeigen (Import) oder nur Übersprungenes und Hinweise (Text). */
    pages?: boolean;
    online?: (line: number) => void;
  }

  let { report, widgets, pages = true, online }: Props = $props();

  const shown = $derived(preview(report.boards, widgets, t));

  const say = (m: Message) => describe(m, t);
</script>

{#snippet line(m: Message)}
  {#if m.line}
    {#if online}
      <button
        type="button"
        class="shrink-0 font-mono text-xs text-muted-foreground underline-offset-2 hover:text-foreground hover:underline"
        title={t('dashboard.yaml.text.goto')}
        onclick={() => online?.(m.line!)}
      >
        {t('dashboard.yaml.line', { line: m.line })}
      </button>
    {:else}
      <span class="shrink-0 font-mono text-xs text-muted-foreground">{t('dashboard.yaml.line', { line: m.line })}</span>
    {/if}
  {/if}
{/snippet}

<div class="space-y-4">
  {#if pages}
    <div class="space-y-1.5">
      <div class="flex items-center gap-2">
        <h3 class="text-sm font-medium">{t('dashboard.yaml.preview')}</h3>
        <Badge variant="secondary">
          {t(report.format === 'glance' ? 'dashboard.yaml.preview.glance' : 'dashboard.yaml.preview.websuite')}
        </Badge>
      </div>
      <ul class="space-y-2">
        {#each shown as page, i (i)}
          <li class="rounded-md border bg-muted/40 p-3">
            <div class="flex items-baseline justify-between gap-2">
              <span class="truncate font-medium">{page.name}</span>
              <span class="shrink-0 text-xs text-muted-foreground">
                {page.widgets.length ? t('dashboard.yaml.preview.widgets', { count: page.widgets.length }) : t('dashboard.yaml.preview.empty')}
              </span>
            </div>
            {#if page.widgets.length}
              <div class="mt-2 flex flex-wrap gap-1.5">
                {#each page.widgets as widget, j (j)}
                  <Badge variant="outline" title={widget.type}>{widget.title}</Badge>
                {/each}
              </div>
            {/if}
          </li>
        {/each}
      </ul>
    </div>
  {/if}

  {#if report.skipped.length}
    <div class="space-y-1.5">
      <h3 class="text-sm font-medium">{t('dashboard.yaml.skipped', { count: report.skipped.length })}</h3>
      <ul class="space-y-1 text-sm">
        {#each report.skipped as item, i (i)}
          <li class="flex items-baseline gap-2">
            <span class="size-1.5 shrink-0 translate-y-[-1px] rounded-full bg-warning" aria-hidden="true"></span>
            <span class="min-w-0 flex-1">
              <span class="font-mono text-xs">{item.type}</span>
              <span class="text-muted-foreground"> · {item.page} · {say(item)}</span>
            </span>
            {@render line(item)}
          </li>
        {/each}
      </ul>
    </div>
  {/if}

  {#if report.notes.length}
    <details class="group space-y-1.5" open={!pages}>
      <summary class="cursor-pointer text-sm font-medium">{t('dashboard.yaml.notes', { count: report.notes.length })}</summary>
      <ul class="mt-1.5 space-y-1 text-sm text-muted-foreground">
        {#each report.notes as note, i (i)}
          <li class="flex items-baseline gap-2">
            <span class="min-w-0 flex-1">{say(note)}</span>
            {@render line(note)}
          </li>
        {/each}
      </ul>
    </details>
  {/if}
</div>
