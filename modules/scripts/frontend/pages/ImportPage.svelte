<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { goto } from '$app/navigation';
  import { currentUser } from '#core/auth/auth.ts';
  import { sanitizeText } from '#modules/scripts/frontend/lib/errorDetection.ts';
  import { parseImport, type ImportedScript } from '#modules/scripts/frontend/lib/scriptImport.ts';
  import { acceptedFiles, readerFor } from '#modules/scripts/frontend/lib/documentFormats.ts';
  import { createVersion, snapshotFromImport } from '#modules/scripts/frontend/lib/scriptVersions.ts';
  import { detectVersion, stripVersion } from '#modules/scripts/frontend/lib/version.ts';
  import { createScriptFromImport } from '#modules/scripts/frontend/lib/scriptCreate.ts';
  import type { ScriptSection, ScriptBranch } from '#modules/scripts/frontend/types.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Card, CardContent, CardHeader, CardTitle } from '#core/design/ui/card/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { Textarea } from '#core/design/ui/textarea/index.ts';
  import ScriptTreeEditor from '#modules/scripts/frontend/components/ScriptTreeEditor.svelte';
  import ScriptTextPreview from '#modules/scripts/frontend/components/ScriptTextPreview.svelte';
  import { formatSeconds, sizeHint, spokenSeconds } from '#modules/scripts/frontend/lib/chunkSize.ts';
  import { ArrowLeft, Upload, FileText } from '@lucide/svelte';
  import PageShell from '#core/shell/PageShell.svelte';

  let raw = $state('');
  let title = $state('');
  let description = $state('');
  let version = $state('1.0');
  let error = $state('');
  let saving = $state(false);
  let reading = $state(false);

  /**
   * The Word file itself, kept aside.
   *
   * The wording of these scripts is written in Word and changed there, round
   * after round. Storing the original with the first version is what makes the
   * next import a comparison instead of a fresh start.
   */
  let originalFile = $state<File | null>(null);
  /** Per section title, from the grey italic lines inside a Word section. */
  let goals = $state<Record<string, string>>({});

  let parsed = $derived<ImportedScript>(parseImport(raw));
  let branchCount = $derived(parsed.branches.length);

  // The preview is drawn with the real canvas rather than a second, similar
  // one: what is shown here is exactly what the editor will show afterwards.
  let previewSections = $derived<ScriptSection[]>(
    parsed.sections.map((section, index) => ({
      id: section.key,
      script_id: 'preview',
      section_text: section.text,
      section_order: index + 1,
      created_at: '',
      title: section.title || null
    }))
  );

  let previewBranches = $derived<ScriptBranch[]>(
    parsed.branches.map((branch, index) => ({
      id: `b${index}`,
      user_id: 'preview',
      script_id: 'preview',
      from_section_id: branch.from,
      to_section_id: branch.to,
      label: branch.label,
      position: index
    }))
  );

  async function readFile(event: Event) {
    const input = event.currentTarget as HTMLInputElement;
    const file = input.files?.[0];
    // Allows picking the same file again after an edit outside the browser.
    input.value = '';
    if (!file) return;

    error = '';
    reading = true;
    try {
      if (readerFor(file.name)) await readDocx(file);
      else readText(await file.text(), file.name);
    } catch (cause) {
      // The reader throws with a sentence meant for this box; anything else
      // would leave the dialog saying nothing at all.
      error = cause instanceof Error ? t(cause.message, (cause as Error & { vars?: Record<string, number> }).vars) : t('scripts.msg.dieDateiKonnteNichtGelesen');
    } finally {
      reading = false;
    }
  }

  function readText(text: string, fileName: string) {
    originalFile = null;
    goals = {};
    raw = sanitizeText(text);
    if (!title.trim()) title = fileName.replace(/\.[^.]+$/, '');
  }

  /**
   * Word carries more than text: the name, the version, the description and
   * each passage's goal. All four are put in front of you as editable fields
   * rather than written straight through - the file is a draft, not a decree.
   */
  async function readDocx(file: File) {
    // Word und andere Formate liest eine Erweiterung (`scripts.word`, `documentFormats.ts`).
    const result = await readerFor(file.name)!.read(file);

    raw = result.outline;
    goals = result.goals;
    originalFile = file;

    const detected = result.version ?? detectVersion(file.name);
    if (detected) version = detected;
    if (result.description) description = result.description;

    const fromDocument = result.title ? stripVersion(result.title) : '';
    const fromName = stripVersion(file.name.replace(/\.[^.]+$/, ''));
    if (!title.trim()) title = fromDocument || fromName;
  }

  async function handleImport() {
    if (!effectiveTitle) {
      error = t('scripts.msg.titelIstErforderlich');
      return;
    }
    if (parsed.sections.length === 0) {
      error = t('scripts.msg.esWurdeKeinAbschnittErkannt');
      return;
    }

    saving = true;
    error = '';

    // Derselbe Weg wie Vorlagen und Kopien (`scriptCreate.ts`).
    const created = await createScriptFromImport(parsed, {
      title: effectiveTitle,
      description,
      version,
      goals
    });
    if (!created) {
      error = t('scripts.e.import.createFailed');
      saving = false;
      return;
    }
    const script = created.script;

    // The first round, with the file it came from. From here on every further
    // import of this template is a new version of this script rather than a
    // second script beside it.
    await createVersion({
      scriptId: script.id,
      userId: $currentUser!.id,
      version: version.trim() || '1.0',
      snapshot: snapshotFromImport(parsed, goals, description),
      file: originalFile
    });

    saving = false;
    goto(`/scripts/${script.id}/edit`);
  }

  /** Typed title first, otherwise whatever stood above the first heading.
   *  Deliberately not an $effect writing `title`: an effect that reads and
   *  writes the same state re-runs itself, and there is nothing to gain. */
  let effectiveTitle = $derived(title.trim() || parsed.title.trim());
</script>

<svelte:head>
  <title>{t('scripts.e.import.pageTitle')}</title>
</svelte:head>

<PageShell class="space-y-6">
  <div class="flex items-center justify-between gap-3">
    <h1 class="text-2xl font-bold tracking-tight">{t('scripts.ui.skriptImportieren')}</h1>
    <Button variant="outline" size="sm" onclick={() => goto('/scripts')}>
      <ArrowLeft size={16} class="mr-2" />{t('scripts.ui.zuDenSkripten')}
    </Button>
  </div>

  <Card>
    <CardHeader class="pb-4">
      <CardTitle>{t('scripts.e.import.rawScript')}</CardTitle>
    </CardHeader>
    <CardContent class="space-y-4">
      <div class="grid gap-4 sm:grid-cols-[1fr_10rem]">
        <div class="space-y-1.5">
          <Label for="import-title">{t('scripts.ui.titel')}</Label>
          <Input
            id="import-title"
            bind:value={title}
            placeholder={parsed.title || t('scripts.ui.zBKaltakquiseTelefon')}
          />
        </div>

        <div class="space-y-1.5">
          <Label for="import-version">{t('scripts.e.import.version')}</Label>
          <Input id="import-version" bind:value={version} placeholder="1.0" />
        </div>
      </div>

      <div class="space-y-1.5">
        <Label for="import-description">{t('scripts.e.import.description')}</Label>
        <Textarea
          id="import-description"
          bind:value={description}
          rows={2}
          placeholder={t('scripts.ui.langsamRedenLaechelnLautDeutlich')}
        />
      </div>

      <div class="space-y-1.5">
        <Label for="import-raw">{t('scripts.ui.textEinfuegenOderDateiWaehlen')}</Label>
        <Textarea
          id="import-raw"
          bind:value={raw}
          rows={14}
          spellcheck="false"
          class="font-mono text-sm"
          placeholder={`1. Einstieg\n# Dritte Person hebt ab\nHallo, hier ist …\n\n  - Erfolg: durchgestellt:\n      Guten Tag, …\n  - Rückfrage: keine Zeit:\n      Wann soll ich wieder anrufen?`}
        />
        <div class="flex flex-wrap items-center gap-3">
          <label class="inline-flex cursor-pointer items-center gap-2 text-sm text-muted-foreground hover:text-foreground">
            <Upload size={16} />
            <span class="underline">{t('scripts.ui.dateiWaehlenDocxTxtMd')}</span>
            <input
              type="file"
              accept={acceptedFiles()}
              class="sr-only"
              onchange={readFile}
            />
          </label>
          {#if reading}
            <span class="text-sm text-muted-foreground">{t('scripts.ui.wirdGelesen')}</span>
          {:else if originalFile}
            <span class="inline-flex items-center gap-1.5 text-sm text-muted-foreground">
              <FileText size={14} />
              {t('scripts.e.import.fileKept', { name: originalFile.name })}
            </span>
          {/if}
        </div>
      </div>

      <!-- Eingeklappt: nachschlagen, wenn das Ergebnis nicht passt. -->
      <details class="rounded-md border bg-muted/40 p-3 text-xs text-muted-foreground">
        <summary class="cursor-pointer font-medium text-foreground">{t('scripts.ui.wieGelesenWird')}</summary>
        <p class="mt-2">
          <code>{t('scripts.ui.1Einstieg')}</code> {t('scripts.ui.eineKurzeNummerierteZeileBeginnt')}<br />
          <code>{t('scripts.ui.antwort2')}</code> {t('scripts.ui.einAufzaehlungspunktIstEineAntwort')}<br />
          <code># Text #</code> {t('scripts.ui.bleibtRegieanweisung')} <code>{t('scripts.e.import.placeholderExample')}</code>
          {t('scripts.ui.bleibtPlatzhalterBeidesWirdUnveraendert')}<br />
          {t('scripts.ui.enthaeltDieDateiJsonMit')} <code>sections</code> {t('scripts.e.common.and')} <code>branches</code>{t('scripts.ui.wirdDasDirektVerwendet')}
        </p>
        <p class="mt-2 border-t pt-2">
          <span class="font-medium text-foreground">{t('scripts.ui.ausWordDocx')}</span> {t('scripts.ui.dieGliederungWirdDirektAus')}
          <code>1. Script</code> {t('scripts.ui.beginntEinenAbschnittEineAufzaehlung')} <strong>{t('scripts.ui.unterAntwortenInWordMit')}</strong>{t('scripts.ui.grauerKursivtextObenWirdZur')} <code>#</code> {t('scripts.e.common.and')} <code>{'{}'}</code> {t('scripts.ui.bleibenWieGehabtDieDatei')}
        </p>
      </details>

      {#if error}
        <p class="text-sm text-destructive">{error}</p>
      {/if}
    </CardContent>
  </Card>

  {#if parsed.sections.length > 0}
    <Card>
      <CardHeader class="pb-4">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <CardTitle>
            {t(parsed.sections.length === 1 ? 'scripts.e.import.detectedOne' : 'scripts.e.import.detectedOther', { count: parsed.sections.length })}{#if branchCount > 0}{t(branchCount === 1 ? 'scripts.e.import.answersOne' : 'scripts.e.import.answersOther', { count: branchCount })}{/if}
          </CardTitle>
          <Button onclick={handleImport} disabled={saving}>
            {saving ? t('scripts.ui.importiert') : t('scripts.ui.importieren')}
          </Button>
        </div>
      </CardHeader>
      <CardContent class="space-y-5">
        {#if branchCount > 0}
          <ScriptTreeEditor
            readonly
            sections={previewSections}
            branches={previewBranches}
            openAnswers={[]}
            rootId={previewSections[0]?.id ?? null}
            scriptTitles={[]}
            onAddSection={() => {}}
            onEditSection={() => {}}
            onMoveSection={() => {}}
            onConnect={async () => null}
            onLayout={() => {}}
            onRenameBranch={() => {}}
            onDeleteBranch={() => {}}
            onSetRoot={() => {}}
            onChainSections={() => {}}
          />
        {/if}

        <div class="space-y-3">
          {#each parsed.sections as section, index (section.key)}
            <div class="rounded-lg border bg-card p-4">
              <p class="flex items-center gap-2 text-sm font-medium">
                <FileText size={14} class="text-muted-foreground" />
                {section.title || t('scripts.e.common.sectionN', { n: index + 1 })}
              </p>
              {#if section.goal || goals[section.title]}
                <p class="mt-1 text-xs italic text-muted-foreground">
                  {t('scripts.e.import.goal', { goal: section.goal || goals[section.title] })}
                </p>
              {/if}
              {#if section.text}
                <p class="mt-1.5 whitespace-pre-wrap text-sm text-muted-foreground">
                  {section.text}
                </p>
                <div class="mt-2"><ScriptTextPreview text={section.text} /></div>
                <!-- Said before importing, not discovered halfway through
                     learning: a passage that runs a minute is not one thing
                     to recall. -->
                <p class="mt-1 text-xs {sizeHint(section.text) === 'long' ? 'text-warning-subtle-foreground' : 'text-muted-foreground'}">
                  {formatSeconds(spokenSeconds(section.text))}{#if sizeHint(section.text) === 'long'}{t('scripts.e.import.tooLong')}{/if}
                </p>
              {:else}
                <p class="mt-1.5 text-sm italic text-muted-foreground">{t('scripts.ui.keinText')}</p>
              {/if}
            </div>
          {/each}
        </div>
      </CardContent>
    </Card>
  {/if}
</PageShell>
