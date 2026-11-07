<script lang="ts">
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { Alert, AlertDescription } from '#core/design/ui/alert/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import SettingsSection from '#core/platform/SettingsSection.svelte';
  import ReplaceDataDialog from '#core/platform/ReplaceDataDialog.svelte';
  import { Download, Upload } from '@lucide/svelte';
  import { canExport, currentUser } from '#core/auth/auth.ts';
  import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
  import { modules } from '#core/shell/registry.svelte.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import {
    exportEstimate,
    exportUrl,
    formatBytes,
    importBackup,
    reloadAfterImport,
    type ExportEstimate
  } from '#core/api/account.ts';

  /**
   * Die Sicherung - und zwar eine, die nicht lügt.
   *
   * Vorher lief sie über `local/backup.ts`, das direkt die Browser-Datenbank
   * las statt über die Datenschicht zu gehen. Weil die App längst gegen Django
   * läuft, war die leer: der Export lieferte ~300 Bytes mit dreizehn leeren
   * Arrays, und die Oberfläche meldete „Sicherung heruntergeladen." Der Import
   * bestätigte destruktiv, löschte dann die ungenutzte Datenbank, schrieb
   * dorthin und lud neu - danach stand alles wie vorher auf dem Schirm.
   *
   * Jetzt holt sie der Server, und es gibt nur noch diesen einen Weg.
   *
   * Zwei Unterseiten unter Einstellungen → Daten (`part`): „Sicherung“ (herunterladen) und
   * „Import“ (einlesen).
   */
  interface Props {
    part: 'export' | 'import';
  }

  let { part }: Props = $props();

  let estimate = $state<ExportEstimate | null>(null);
  let busy = $state(false);
  let fileInput = $state<HTMLInputElement | null>(null);

  /** Die gewählte Datei, solange der Ersetzen-Dialog offen ist. */
  let pending = $state<File | null>(null);
  let replaceOpen = $state(false);

  let lastResult = $state<{ ok: boolean; text: string } | null>(null);

  onMount(() => {
    if (part === 'export') void refreshEstimate();
  });

  async function refreshEstimate() {
    // Ohne das Recht „Daten exportieren“ gibt es keine Sicherung - und keine Schätzung (403).
    if (!$canExport) return;
    estimate = await exportEstimate();
  }

  let rowSummary = $derived(
    estimate
      ? Object.entries(estimate.rows)
          .filter(([, count]) => count > 0)
          .map(([name, count]) => `${count} ${TABLE_LABELS[name] ?? name}`)
          .join(', ')
      : ''
  );

  /**
   * Wie die Tabellen heissen. Die der Plattform stehen hier, die der Module
   * bringen die Module mit (`backupLabels` an ihrem Registry-Eintrag) - bis zum
   * Umbau nach dem White Paper stand hier die Liste von „Skript üben".
   */
  const TABLE_LABELS: Record<string, string> = $derived({
    user_settings: t('backup.table.userSettings'),
    module_settings: t('backup.table.moduleSettings'),
    ...Object.fromEntries(
      modules.all.flatMap((entry) => Object.entries(entry.backupLabels ?? {}).map(([name, label]) => [name, t(label)]))
    )
  });

  /** Was der nächste Dateiwunsch werden soll, bevor die Datei da ist. */
  let nextMode = $state<'merge' | 'replace'>('merge');

  function pick(mode: 'merge' | 'replace') {
    nextMode = mode;
    fileInput?.click();
  }

  async function handleChange() {
    // Über die gebundene Referenz statt über `event.currentTarget`: das ist nach
    // dem ersten `await` null, und die Fragen unten bringen genau solche mit sich.
    const file = fileInput?.files?.[0];
    // Ohne diesen Reset feuert `change` beim erneuten Wählen derselben Datei
    // nicht mehr - wer einmal abbricht, könnte den Import nie wiederholen.
    if (fileInput) fileInput.value = '';
    if (!file) return;

    if (nextMode === 'replace') {
      // Der eigene Dialog verlangt den getippten Benutzernamen. Keine Frage
      // davor: zwei Rückfragen hintereinander liest niemand mehr.
      pending = file;
      replaceOpen = true;
      return;
    }

    // Hinzufügen löscht nichts, also braucht es keine Rückfrage. Genau das ist
    // der Grund, warum es die Vorgabe ist.
    await run(file, 'merge');
  }

  async function run(file: File, mode: 'merge' | 'replace', confirm = '') {
    busy = true;
    lastResult = null;

    const result = await importBackup(file, { mode, confirm });
    busy = false;

    if (!result.ok) {
      lastResult = { ok: false, text: result.message };
      toast.error(t('backup.import.failed'), {
        description: result.message
      });
      // Der Dialog bleibt offen: der Benutzername kann falsch getippt gewesen
      // sein, und dann will man es gleich nochmal versuchen.
      return;
    }

    replaceOpen = false;
    pending = null;

    const summary = Object.entries(result.written)
      .filter(([, count]) => count > 0)
      .map(([name, count]) => `${count} ${name}`)
      .join(', ');

    // Leer heisst „keine Zeilen" - übersetzt erst beim Zeichnen.
    lastResult = { ok: true, text: summary };
    toast.success(t('backup.import.done'), { description: summary });

    /*
     * Die lokalen Kopien von Design, Akzent und Helligkeit sind jetzt veraltet.
     *
     * Erst wegräumen, dann neu laden. Der alte Code lud nur neu und liess sie
     * stehen - danach lag das alte Design über den importierten Daten, und das
     * sah aus, als wäre der Import fehlgeschlagen.
     *
     * Die kurze Pause ist für den Toast: ohne sie ist die Meldung weg, bevor
     * man sie gelesen hat.
     */
    if (result.reload) setTimeout(reloadAfterImport, 1500);
  }
</script>

<!-- Eine Wurzel mit `space-y-8` statt eines Abstand-Divs (Designrichtlinie). -->
<div class="space-y-8">
<!-- Herunterladen nur mit dem Recht „Daten exportieren“ (`core.export`); der Server prüft es auch. -->
{#if part === 'export' && $canExport}
  <SettingsSection
    title={t('backup.download.title')}
    description={t('backup.download.description')}
  >
      {#if estimate}
        <!-- Vor dem Klick, nicht danach: das ist der Gewinn daran, den Export
             serverseitig zu machen. -->
        <p class="text-sm">
          {#if rowSummary}
            {rowSummary}.
          {/if}
          {#if estimate.files > 0}
            {t(estimate.files === 1 ? 'backup.download.files.one' : 'backup.download.files.other', {
              count: estimate.files
            })}{#if estimate.bytes > 0}{' '}{t('backup.download.size', {
                size: formatBytes(estimate.bytes)
              })}{/if}.
          {:else}
            {t('backup.download.noFiles')}
          {/if}
        </p>
      {/if}

      <div class="flex flex-wrap items-center gap-2">
        <!-- Ein Link und kein `fetch`: zwei Gigabyte durch JavaScript zu
             schleifen hiesse, sie vorher in den Speicher zu legen. So lädt der
             Browser selbst, mit Fortschritt und Wiederaufnahme. -->
        <Button size="sm" variant="outline" href={exportUrl('zip')} download>
          <Download size={16} class="mr-2" />{t('backup.download.zip')}
        </Button>
        <Button size="sm" variant="ghost" href={exportUrl('json')} download>
          {t('backup.download.json')}
        </Button>
      </div>
  </SettingsSection>
{/if}

{#if part === 'import'}
<SettingsSection
  title={t('backup.import.title')}
  description={t('backup.import.description')}
>
    <div class="flex flex-wrap items-center gap-2">
      <Button size="sm" variant="outline" disabled={busy} onclick={() => pick('merge')}>
        <Upload size={16} class="mr-2" />
        {busy ? t('backup.import.reading') : t('backup.import.merge')}
      </Button>
      <Button size="sm" variant="ghost" disabled={busy} onclick={() => pick('replace')}>
        {t('backup.import.replaceAll')}
      </Button>
      <input
        bind:this={fileInput}
        type="file"
        accept=".zip,.json,application/zip,application/json"
        class="hidden"
        onchange={handleChange}
      />
    </div>

    {#if lastResult}
      {@const result = lastResult}
      <Alert variant={result.ok ? 'success' : 'destructive'}>
        {#snippet children()}
          <AlertDescription>{result.text || (result.ok ? t('backup.import.empty') : '')}</AlertDescription>
        {/snippet}
      </Alert>
    {/if}
</SettingsSection>
{/if}
</div>

{#if pending}
  <ReplaceDataDialog
    open={replaceOpen}
    username={$currentUser?.username ?? ''}
    filename={pending.name}
    {busy}
    onconfirm={(confirm) => pending && run(pending, 'replace', confirm)}
    oncancel={() => {
      replaceOpen = false;
      pending = null;
    }}
  />
{/if}
