<script lang="ts">
  import { toast } from 'svelte-sonner';
  import { FileUp, RotateCcw } from '@lucide/svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import * as Table from '#core/design/ui/table/index.ts';
  import InfoHint from '#core/design/InfoHint.svelte';
  import Hint from '#core/design/Hint.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
  import {
    analyzeImport,
    missingRequired,
    runImport,
    type DuplicateMode,
    type ImportAnalysis,
    type ImportField,
    type ImportReport
  } from '#core/api/imports.ts';

  /**
   * Der Import des Core (1.3.8) für ein Ziel, das ein Modul anmeldet (`register_import`): Datei
   * wählen, Spalten zuordnen (mit Vorschlag), Umgang mit Dubletten, Probe-Lauf, Import - mit Bericht
   * je Zeile. Die Datei bleibt im Browser und geht bei jedem Schritt mit; der Server speichert sie nie.
   */
  let { name, onfinished }: { name: string; onfinished?: (report: ImportReport) => void } = $props();

  let file = $state<File | null>(null);
  let analysis = $state<ImportAnalysis | null>(null);
  let mapping = $state<Record<string, string>>({});
  let mode = $state<DuplicateMode>('skip');
  let report = $state<ImportReport | null>(null);
  let busy = $state(false);
  let input = $state<HTMLInputElement>();

  const selectClass = 'h-9 w-full rounded-md border border-input bg-background px-3 text-sm';

  let moduleFields = $derived((analysis?.fields ?? []).filter((f) => !f.custom));
  let customFields = $derived((analysis?.fields ?? []).filter((f) => f.custom));
  let missing = $derived(analysis ? missingRequired(analysis.fields, mapping) : []);
  let used = $derived(new Set(Object.values(mapping).filter(Boolean)));
  let problems = $derived((report?.rows ?? []).filter((row) => row.status === 'failed' || row.status === 'skipped'));

  const fieldLabel = (field: ImportField) => (field.custom ? field.label : t(field.label));

  async function choose(event: Event) {
    const chosen = (event.currentTarget as HTMLInputElement).files?.[0];
    if (!chosen) return;
    busy = true;
    try {
      analysis = await analyzeImport(name, chosen);
      file = chosen;
      mapping = { ...analysis.mapping };
      report = null;
    } catch (e) {
      toast.error(t('imports.file.failed'), { description: (e as Error).message });
    } finally {
      busy = false;
      if (input) input.value = '';
    }
  }

  function example(column: number): string {
    return (analysis?.sample ?? []).map((row) => row[column]).filter(Boolean).slice(0, 2).join(' · ');
  }

  function setField(column: number, field: string) {
    const next = { ...mapping };
    // Ein Feld nur einmal: wer es einer zweiten Spalte gibt, nimmt es der ersten.
    for (const [key, value] of Object.entries(next)) if (value === field && field) delete next[key];
    if (field) next[String(column)] = field;
    else delete next[String(column)];
    mapping = next;
    report = null;
  }

  async function start(dryRun: boolean) {
    if (!file || !analysis || missing.length) return;
    if (!dryRun) {
      const ok = await confirmAction({
        title: t('imports.run.confirm', { total: analysis.total }),
        description: t('imports.run.confirmText', { mode: t(`imports.duplicates.${mode}`) }),
        confirmLabel: t('imports.run')
      });
      if (!ok) return;
    }
    busy = true;
    try {
      report = await runImport(name, file, mapping, { duplicates: mode, dryRun });
      if (!dryRun) {
        toast.success(t('imports.done', { ...report.counts }));
        onfinished?.(report);
      }
    } catch (e) {
      toast.error(t('imports.failed'), { description: (e as Error).message });
    } finally {
      busy = false;
    }
  }

  function reset() {
    file = null;
    analysis = null;
    mapping = {};
    report = null;
  }
</script>

<div class="space-y-8">
  <section class="space-y-4 rounded-lg border bg-card p-4 sm:p-5">
    <h2 class="flex items-center gap-1 text-sm font-medium">{t('imports.file')}<InfoHint text={t('imports.file.hint')} /></h2>
    <div class="flex flex-wrap items-center gap-2">
      <input bind:this={input} id="import-file-{name}" aria-label={t('imports.file.choose')} tabindex="-1" type="file" accept=".csv,.txt,.tsv,.xlsx,.vcf,.vcard" class="sr-only" onchange={choose} />
      <Button variant={analysis ? 'outline' : 'default'} disabled={busy} onclick={() => input?.click()}>
        <FileUp size={16} class="mr-1" />{analysis ? t('imports.again') : t('imports.file.choose')}
      </Button>
      {#if analysis && file}
        <span class="text-sm text-muted-foreground">{t('imports.file.read', { total: analysis.total, name: file.name })}</span>
        <Hint text={t('imports.again')}>
          <Button size="icon-sm" variant="ghost" onclick={reset} aria-label={t('imports.again')}><RotateCcw /></Button>
        </Hint>
      {/if}
    </div>
  </section>

  {#if analysis}
    <section class="space-y-4 rounded-lg border bg-card p-4 sm:p-5">
      <h2 class="flex items-center gap-1 text-sm font-medium">{t('imports.mapping')}<InfoHint text={t('imports.mapping.hint')} /></h2>
      <!-- Eine Zeile je Spalte der Datei; am Handy untereinander, ab Tablet in drei Spalten. -->
      <div class="divide-y text-sm">
        <div class="hidden gap-4 pb-2 font-medium text-muted-foreground sm:grid sm:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_14rem]">
          <span>{t('imports.mapping.column')}</span><span>{t('imports.mapping.example')}</span><span>{t('imports.mapping.field')}</span>
        </div>
        {#each analysis.headers as header, column (column)}
          <div class="grid items-center gap-2 py-2 sm:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_14rem] sm:gap-4">
            <div class="min-w-0">
              <div class="truncate font-medium">{header}</div>
              <div class="truncate text-xs text-muted-foreground sm:hidden">{example(column)}</div>
            </div>
            <div class="hidden truncate text-muted-foreground sm:block">{example(column) || '–'}</div>
            <select
              class={selectClass}
              aria-label={t('imports.mapping.fieldFor', { column: header })}
              value={mapping[String(column)] ?? ''}
              onchange={(e) => setField(column, e.currentTarget.value)}
            >
              <option value="">{t('imports.mapping.none')}</option>
              {#each moduleFields as field (field.key)}
                <option value={field.key} disabled={used.has(field.key) && mapping[String(column)] !== field.key}>
                  {fieldLabel(field)}{field.required ? ' *' : ''}
                </option>
              {/each}
              {#if customFields.length}
                <optgroup label={t('imports.mapping.custom')}>
                  {#each customFields as field (field.key)}
                    <option value={field.key} disabled={used.has(field.key) && mapping[String(column)] !== field.key}>{fieldLabel(field)}</option>
                  {/each}
                </optgroup>
              {/if}
            </select>
          </div>
        {/each}
      </div>
      {#if missing.length}
        <p class="text-sm text-destructive">{t('imports.mapping.missing', { fields: missing.map(fieldLabel).join(', ') })}</p>
      {/if}

      <div class="space-y-1.5">
        <Label for="import-mode-{name}" class="inline-flex items-center gap-1.5">
          {t('imports.duplicates')}
          {#if analysis.duplicate_key}<InfoHint text={t('imports.duplicates.hint', { key: t(analysis.duplicate_key) })} />{/if}
        </Label>
        <select id="import-mode-{name}" class="{selectClass} block sm:w-80" bind:value={mode} onchange={() => (report = null)}>
          <option value="skip">{t('imports.duplicates.skip')}</option>
          <option value="update">{t('imports.duplicates.update')}</option>
          <option value="create">{t('imports.duplicates.create')}</option>
        </select>
      </div>

      <div class="flex flex-wrap gap-2">
        <Hint text={t('imports.check.hint')}>
          <Button variant="outline" disabled={busy || missing.length > 0} onclick={() => start(true)}>{t('imports.check')}</Button>
        </Hint>
        <Button disabled={busy || missing.length > 0} onclick={() => start(false)}>{t('imports.run')}</Button>
      </div>
    </section>
  {/if}

  {#if report}
    <section class="space-y-4 rounded-lg border bg-card p-4 sm:p-5" aria-live="polite">
      <h2 class="text-sm font-medium">{report.dry_run ? t('imports.report.dry') : t('imports.report')}</h2>
      {#if report.limited}<p class="text-xs text-muted-foreground">{t('imports.report.limited', { checked: report.checked ?? 0, total: report.total })}</p>{/if}
      <div class="grid grid-cols-2 gap-2 sm:grid-cols-4">
        {#each ['created', 'updated', 'skipped', 'failed'] as const as kind (kind)}
          <div class="rounded-md border bg-muted/40 p-3">
            <div class="text-xs text-muted-foreground">{t(`imports.report.${kind}`)}</div>
            <div class="text-lg font-semibold tabular-nums {kind === 'failed' && report.counts.failed ? 'text-destructive' : ''}">{report.counts[kind]}</div>
          </div>
        {/each}
      </div>
      {#if problems.length}
        <div class="overflow-x-auto">
          <Table.Root>
            <Table.Header>
              <Table.Row>
                <Table.Head class="w-20">{t('imports.report.row')}</Table.Head>
                <Table.Head>{t('imports.report.what')}</Table.Head>
              </Table.Row>
            </Table.Header>
            <Table.Body>
              {#each problems as row (row.row)}
                <Table.Row>
                  <Table.Cell class="tabular-nums">{row.row}</Table.Cell>
                  <Table.Cell>
                    {#if row.status === 'skipped' && row.duplicate}
                      {t('imports.report.duplicateOf', { label: row.duplicate.label })}
                    {:else}
                      <span class="text-destructive">{row.message}</span>
                    {/if}
                  </Table.Cell>
                </Table.Row>
              {/each}
            </Table.Body>
          </Table.Root>
        </div>
        {#if report.truncated}<p class="text-xs text-muted-foreground">{t('imports.report.truncated', { count: report.rows.length })}</p>{/if}
      {:else}
        <p class="text-sm text-muted-foreground">{t('imports.report.allGood')}</p>
      {/if}
    </section>
  {/if}
</div>
