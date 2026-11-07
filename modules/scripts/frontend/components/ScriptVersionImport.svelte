<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { currentUser } from '#core/auth/auth.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Card, CardContent, CardHeader, CardTitle } from '#core/design/ui/card/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { Badge } from '#core/design/ui/badge/index.ts';
  import { Upload, X, FileText } from '@lucide/svelte';
  import type { ScriptSnapshot, ScriptVersion } from '#modules/scripts/frontend/types.ts';
  import { acceptedFiles, activeReaders, readScriptFile } from '#modules/scripts/frontend/lib/documentFormats.ts';
  import { parseImport } from '#modules/scripts/frontend/lib/scriptImport.ts';
  import { detectVersion } from '#modules/scripts/frontend/lib/version.ts';
  import { nextVersion } from '#modules/scripts/frontend/lib/version.ts';
  import {
    applySnapshot,
    createVersion,
    diffCounts,
    diffSnapshots,
    loadScriptBundle,
    loadVersions,
    snapshotFromImport,
    snapshotFromRows,
    type ScriptBundle,
    type SectionStatus,
    type VersionDiff
  } from '#modules/scripts/frontend/lib/scriptVersions.ts';

  interface Props {
    scriptId: string;
    onClose: () => void;
  }

  let { scriptId, onClose }: Props = $props();

  let bundle = $state<ScriptBundle | null>(null);
  let versions = $state<ScriptVersion[]>([]);
  let loading = $state(true);

  let file = $state<File | null>(null);
  let incoming = $state<ScriptSnapshot | null>(null);
  let diff = $state<VersionDiff | null>(null);
  let version = $state('');
  let note = $state('');
  let error = $state('');
  let busy = $state(false);

  let taken = $derived(new Set(versions.map((row) => row.version)));
  let counts = $derived(diff ? diffCounts(diff) : null);

  $effect(() => {
    const id = scriptId;
    if (!$currentUser) return;
    void (async () => {
      bundle = await loadScriptBundle(id, $currentUser!.id);
      versions = await loadVersions(id);
      version = nextVersion(versions.map((row) => row.version));
      loading = false;
    })();
  });

  async function readFile(event: Event) {
    const input = event.currentTarget as HTMLInputElement;
    const picked = input.files?.[0];
    input.value = '';
    if (!picked || !bundle) return;

    error = '';
    busy = true;
    try {
      // Word liest die Erweiterung `scripts.word`; Text (.md, .txt) das Modul selbst.
      const result = await readScriptFile(picked);
      const parsed = parseImport(result.outline);
      const next = snapshotFromImport(
        parsed,
        result.goals,
        result.description ?? bundle.script.description
      );

      file = picked;
      incoming = next;
      diff = diffSnapshots(
        snapshotFromRows(bundle.sections, bundle.branches, bundle.script.description),
        next
      );

      const detected = result.version ?? detectVersion(picked.name);
      if (detected && !taken.has(detected)) version = detected;
    } catch (cause) {
      error = cause instanceof Error ? t(cause.message, (cause as Error & { vars?: Record<string, number> }).vars) : t('scripts.msg.dieDateiKonnteNichtGelesen');
      file = null;
      incoming = null;
      diff = null;
    } finally {
      busy = false;
    }
  }

  async function apply() {
    if (!bundle || !incoming || !$currentUser || busy) return;

    const wanted = version.trim();
    if (!wanted) {
      error = t('scripts.msg.bitteEineVersionsnummerAngeben');
      return;
    }
    if (taken.has(wanted)) {
      error = t('scripts.c.import.versionTaken', { version: wanted });
      return;
    }

    busy = true;
    error = '';

    // A script imported before versions existed has no row for the state it is
    // in. Without one the previous wording would be gone for good, so it is
    // written down first - the point of versions is that nothing is.
    if (versions.length === 0) {
      const baseline = bundle.script.current_version?.trim() || '1.0';
      if (baseline !== wanted) {
        await createVersion({
          scriptId,
          userId: $currentUser.id,
          version: baseline,
          note: t('scripts.import.baselineNote'),
          snapshot: snapshotFromRows(
            bundle.sections,
            bundle.branches,
            bundle.script.description
          )
        });
      }
    }

    const result = await applySnapshot({
      scriptId,
      userId: $currentUser.id,
      snapshot: incoming,
      sections: bundle.sections,
      branches: bundle.branches
    });

    if (!result.ok) {
      error = result.error ? t(result.error) : t('scripts.msg.dieNeueVersionKonnteNicht');
      busy = false;
      return;
    }

    await createVersion({
      scriptId,
      userId: $currentUser.id,
      version: wanted,
      note,
      snapshot: incoming,
      file
    });

    // A full load rather than a client-side navigation: every passage of this
    // script has just been rewritten, and each page reads its own data on
    // mount - there is nothing left in memory worth keeping.
    window.location.assign(`/scripts/${scriptId}/edit`);
  }

  const STATUS: Record<SectionStatus, { label: string; variant: 'success' | 'warning' | 'destructive' | 'secondary' }> = {
    new: { label: 'scripts.c.import.status.new', variant: 'success' },
    changed: { label: 'scripts.c.import.status.changed', variant: 'warning' },
    removed: { label: 'scripts.c.import.status.removed', variant: 'destructive' },
    unchanged: { label: 'scripts.c.import.status.unchanged', variant: 'secondary' }
  };

  /** Unchanged passages last: what moved is what you came to look at. */
  const ORDER: SectionStatus[] = ['changed', 'new', 'removed', 'unchanged'];
  let ordered = $derived(
    diff ? [...diff.sections].sort((a, b) => ORDER.indexOf(a.status) - ORDER.indexOf(b.status)) : []
  );
</script>

<Card>
  <CardHeader class="pb-4">
    <div class="flex flex-wrap items-center justify-between gap-2">
      <CardTitle>{t('scripts.ui.neueVersionAusWord')}</CardTitle>
      <Button variant="ghost" size="sm" onclick={onClose}>
        <X size={16} class="mr-1" />{t('scripts.c.close')}
      </Button>
    </div>
  </CardHeader>

  <CardContent class="space-y-4">
    {#if loading}
      <p class="text-sm text-muted-foreground">{t('scripts.ui.wirdGeladen')}</p>
    {:else if !bundle}
      <p class="text-sm text-destructive">{t('scripts.ui.dasSkriptKonnteNichtGeladen')}</p>
    {:else}
      <div class="flex flex-wrap items-center gap-3">
        <label class="inline-flex cursor-pointer items-center gap-2 text-sm text-muted-foreground hover:text-foreground">
          <Upload size={16} />
          <span class="underline">{activeReaders().length ? t('scripts.ui.wordDateiWaehlenDocx') : t('scripts.import.chooseText')}</span>
          <input
            type="file"
            accept={acceptedFiles()}
            class="sr-only"
            onchange={readFile}
          />
        </label>
        {#if file}
          <span class="inline-flex items-center gap-1.5 text-sm text-muted-foreground">
            <FileText size={14} />{file.name}
          </span>
        {/if}
      </div>

      {#if diff && counts}
        <div class="grid gap-4 sm:grid-cols-[10rem_1fr]">
          <div class="space-y-1.5">
            <Label for="version-number">{t('scripts.ui.version')}</Label>
            <Input id="version-number" bind:value={version} placeholder="1.3" />
          </div>
          <div class="space-y-1.5">
            <Label for="version-note">{t('scripts.c.import.note')}</Label>
            <Input
              id="version-note"
              bind:value={note}
              placeholder={t('scripts.ui.zBEinwandSammelMail')}
            />
          </div>
        </div>

        <div class="rounded-md border bg-muted/40 p-3">
          <p class="text-xs font-medium text-foreground">{t('scripts.ui.wasSichAendert')}</p>
          <p class="mt-1 text-xs text-muted-foreground">
            {t('scripts.c.import.counts', { changed: counts.changed, new: counts.new, removed: counts.removed, unchanged: counts.unchanged })}
            {#if counts.answersNew || counts.answersRemoved}
              <br />{t('scripts.c.import.answerCounts', { new: counts.answersNew, removed: counts.answersRemoved })}
            {/if}
          </p>
          <!-- Gesagt, bevor es passiert: geänderte und neue Abschnitte fangen
               beim Lernfortschritt wieder bei null an, unveränderte behalten
               ihren. -->
          {#if counts.changed || counts.new}
            <p class="mt-2 text-xs text-warning-subtle-foreground">
              {t(counts.changed + counts.new === 1 ? 'scripts.c.import.reset.one' : 'scripts.c.import.reset.other', { n: counts.changed + counts.new })}
              {t('scripts.c.import.keep', { n: counts.unchanged })}
            </p>
          {/if}
        </div>

        <ul class="space-y-1.5">
          {#each ordered as section (section.key ?? section.sectionId)}
            <li class="flex items-start gap-2 text-sm">
              <Badge variant={STATUS[section.status].variant} class="mt-0.5 shrink-0">
                {t(STATUS[section.status].label)}
              </Badge>
              <span class="min-w-0 break-words {section.status === 'unchanged' ? 'text-muted-foreground' : ''}">
                {section.name}
              </span>
            </li>
          {/each}
        </ul>

        {#if diff.answers.length > 0}
          <ul class="space-y-1.5">
            {#each diff.answers as answer, index (index)}
              <li class="flex items-start gap-2 text-sm">
                <Badge variant={answer.status === 'new' ? 'success' : 'destructive'} class="mt-0.5 shrink-0">
                  {answer.status === 'new' ? t('scripts.c.import.answerNew') : t('scripts.c.import.answerRemoved')}
                </Badge>
                <span class="min-w-0 break-words text-muted-foreground">
                  {answer.from} › {answer.label}
                </span>
              </li>
            {/each}
          </ul>
        {/if}

        <div class="flex justify-end">
          <Button onclick={apply} disabled={busy}>
            {busy ? t('scripts.c.import.applying') : t('scripts.c.import.apply', { version: version || '?' })}
          </Button>
        </div>
      {/if}

      {#if error}
        <p class="text-sm text-destructive">{error}</p>
      {/if}
    {/if}
  </CardContent>
</Card>
