<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { currentUser } from '#core/auth/auth.ts';
  import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Card, CardContent, CardHeader, CardTitle } from '#core/design/ui/card/index.ts';
  import { Badge } from '#core/design/ui/badge/index.ts';
  import { Download, Eye, History, RotateCcw } from '@lucide/svelte';
  import type { ScriptBranch, ScriptSection, ScriptVersion } from '#modules/scripts/frontend/types.ts';
  import ScriptTreeEditor from './ScriptTreeEditor.svelte';
  import ScriptTextPreview from './ScriptTextPreview.svelte';
  import {
    applySnapshot,
    loadScriptBundle,
    loadVersions,
    scriptFileUrl
  } from '#modules/scripts/frontend/lib/scriptVersions.ts';
  import { db } from '#core/api/db.ts';

  interface Props {
    scriptId: string;
    /** Which version the passages currently show. */
    currentVersion?: string | null;
  }

  let { scriptId, currentVersion = null }: Props = $props();

  let versions = $state<ScriptVersion[]>([]);
  let loading = $state(true);
  let openId = $state<string | null>(null);
  let busy = $state(false);
  let error = $state('');

  $effect(() => {
    const id = scriptId;
    void (async () => {
      versions = await loadVersions(id);
      loading = false;
    })();
  });

  let shown = $derived(versions.find((row) => row.id === openId) ?? null);

  /**
   * A snapshot drawn with the real canvas.
   *
   * The passages in it are not rows - they were deleted when a later version
   * replaced them - so they are handed to the editor as read-only stand-ins
   * with the snapshot's own handles as ids. Same drawing, no second one.
   */
  let previewSections = $derived<ScriptSection[]>(
    (shown?.snapshot.sections ?? []).map((section, index) => ({
      id: section.key,
      script_id: scriptId,
      section_text: section.text,
      section_order: index + 1,
      created_at: '',
      title: section.title || null,
      goal: section.goal ?? null,
      outcome: section.outcome ?? null
    }))
  );

  let previewBranches = $derived<ScriptBranch[]>(
    (shown?.snapshot.branches ?? []).map((branch, index) => ({
      id: `b${index}`,
      user_id: 'preview',
      script_id: scriptId,
      from_section_id: branch.from,
      to_section_id: branch.to,
      label: branch.label,
      position: index,
      outcome: branch.outcome ?? null
    }))
  );

  function formatDate(iso: string): string {
    const date = new Date(iso);
    return Number.isNaN(date.getTime())
      ? ''
      : date.toLocaleDateString('de-DE', { day: '2-digit', month: '2-digit', year: 'numeric' });
  }

  async function download(version: ScriptVersion) {
    if (!version.file_path) return;
    error = '';
    const url = await scriptFileUrl(version.file_path);
    if (!url) {
      error = t('scripts.msg.dieWordDateiIstNicht');
      return;
    }
    const link = document.createElement('a');
    link.href = url;
    link.download = version.file_name ?? `${version.version}.docx`;
    link.click();
  }

  /**
   * Restores a round without inventing a number for it.
   *
   * Going back is not a new version - it is saying "this one again". So the
   * list stays as it is and only `current_version` moves; the same rule about
   * the learning progress applies as for an import, because the same thing
   * happens to the passages.
   */
  async function restore(version: ScriptVersion) {
    if (busy || !$currentUser) return;

    const confirmed = await confirmAction({
      title: t('scripts.c.versions.restoreTitle', { version: version.version }),
      description:
        t('scripts.msg.abschnitteDerenTextSichDabei'),
      confirmLabel: t('scripts.msg.wiederherstellen')
    });
    if (!confirmed) return;

    busy = true;
    error = '';

    const bundle = await loadScriptBundle(scriptId, $currentUser.id);
    if (!bundle) {
      error = t('scripts.msg.dasSkriptKonnteNichtGeladen');
      busy = false;
      return;
    }

    const result = await applySnapshot({
      scriptId,
      userId: $currentUser.id,
      snapshot: version.snapshot,
      sections: bundle.sections,
      branches: bundle.branches
    });

    if (!result.ok) {
      error = result.error ? t(result.error) : t('scripts.msg.dieVersionKonnteNichtWiederhergestellt');
      busy = false;
      return;
    }

    await db
      .from('scripts')
      .update({ current_version: version.version })
      .eq('id', scriptId);

    // Every passage of the script has just been rewritten; the pages read
    // their data on mount, so a full load is the honest way back.
    window.location.assign(`/scripts/${scriptId}/edit`);
  }
</script>

<Card>
  <CardHeader class="pb-3">
    <CardTitle class="flex items-center gap-2">
      <History size={16} class="text-muted-foreground" />
      {t('scripts.c.versions.title')}
    </CardTitle>
  </CardHeader>

  <CardContent class="space-y-3">
    {#if loading}
      <p class="text-sm text-muted-foreground">{t('scripts.ui.wirdGeladen')}</p>
    {:else if versions.length === 0}
      <p class="text-sm text-muted-foreground">
        {t('scripts.ui.nochKeineVersionGespeichertSie')}
      </p>
    {:else}
      <ul class="divide-y">
        {#each versions as version (version.id)}
          <li class="flex flex-wrap items-center gap-x-3 gap-y-2 py-2.5">
            <span class="font-medium">{version.version}</span>
            {#if version.version === currentVersion}
              <Badge variant="success">{t('scripts.c.versions.current')}</Badge>
            {/if}
            <span class="text-sm text-muted-foreground">{formatDate(version.created_at)}</span>
            {#if version.note}
              <span class="min-w-0 flex-1 truncate text-sm text-muted-foreground" title={version.note}>
                {version.note}
              </span>
            {:else}
              <span class="flex-1"></span>
            {/if}

            <div class="flex shrink-0 items-center gap-1">
              {#if version.file_path}
                <Button variant="ghost" size="sm" onclick={() => download(version)}>
                  <Download size={14} class="mr-1" />Word
                </Button>
              {/if}
              <Button
                variant="ghost"
                size="sm"
                onclick={() => (openId = openId === version.id ? null : version.id)}
              >
                <Eye size={14} class="mr-1" />{openId === version.id ? t('scripts.c.versions.hide') : t('scripts.ui.ansehen')}
              </Button>
              {#if version.version !== currentVersion}
                <Button variant="ghost" size="sm" disabled={busy} onclick={() => restore(version)}>
                  <RotateCcw size={14} class="mr-1" />{t('scripts.msg.wiederherstellen')}
                </Button>
              {/if}
            </div>
          </li>
        {/each}
      </ul>

      {#if shown}
        <div class="space-y-4 rounded-md border bg-muted/40 p-3">
          <p class="text-sm font-medium">{t('scripts.c.versions.version', { version: shown.version })}</p>

          {#if previewBranches.length > 0}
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
            {#each previewSections as section, index (section.id)}
              <div class="rounded-lg border bg-background p-3">
                <p class="text-sm font-medium">{section.title || t('scripts.c.section', { n: index + 1 })}</p>
                {#if section.goal}
                  <p class="mt-1 text-xs italic text-muted-foreground">{t('scripts.c.versions.goal', { goal: section.goal })}</p>
                {/if}
                {#if section.section_text}
                  <p class="mt-1.5 whitespace-pre-wrap text-sm text-muted-foreground">
                    {section.section_text}
                  </p>
                  <div class="mt-2"><ScriptTextPreview text={section.section_text} /></div>
                {:else}
                  <p class="mt-1.5 text-sm italic text-muted-foreground">{t('scripts.ui.keinText')}</p>
                {/if}
              </div>
            {/each}
          </div>
        </div>
      {/if}
    {/if}

    {#if error}
      <p class="text-sm text-destructive">{error}</p>
    {/if}
  </CardContent>
</Card>
