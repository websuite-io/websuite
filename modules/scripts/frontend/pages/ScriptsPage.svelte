<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { db } from '#core/api/db.ts';
  import { requireUser } from '#core/auth/auth.ts';
  import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
  import { goto } from '$app/navigation';
  import type { Script } from '#modules/scripts/frontend/types.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '#core/design/ui/card/index.ts';
  import { Badge } from '#core/design/ui/badge/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import * as DropdownMenu from '#core/design/ui/dropdown-menu/index.ts';
  import { ToggleGroup, type ToggleOption } from '#core/design/ui/toggle-group/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import ScriptProgressMeter from '#modules/scripts/frontend/components/ScriptProgressMeter.svelte';
  import TemplateDialog from '#modules/scripts/frontend/components/TemplateDialog.svelte';
  import ShareDialog from '#core/platform/sharing/ShareDialog.svelte';
  import { accessOf, canEdit, isOwner } from '#core/api/shares.ts';
  import { collectTags, matchesTags } from '#modules/scripts/frontend/lib/tags.ts';
  import type { SectionScores } from '#modules/scripts/frontend/lib/progressLevels.ts';
  import { loadOverview, type ScriptOverview } from '#modules/scripts/frontend/lib/scriptsApi.ts';
  import { copyScript } from '#modules/scripts/frontend/lib/scriptCreate.ts';
  import { loadAllLearning } from '#modules/scripts/frontend/lib/scriptLearning.ts';
  import { matchesSearch, normalizeQuery } from '#modules/scripts/frontend/lib/scriptSearch.ts';
  import {
    Archive, ArchiveRestore, Clock, Copy, FileText, LayoutTemplate, MoreHorizontal, Pencil, Plus,
    Search, Share2, Trash2, Upload, Users
  } from '@lucide/svelte';
  import PageShell from '#core/shell/PageShell.svelte';

  interface ScriptWithProgress extends Script {
    scores: SectionScores[];
    /** Abschnitte, deren Termin gekommen ist. */
    due: number;
    /** Meisterprüfung bestanden - je Konto (`script_learning`). */
    master: boolean;
    /** Eigene Skripte: mit diesen Gruppen geteilt. */
    sharedWith: string[];
  }

  type View = 'all' | 'shared' | 'archived' | 'templates';

  let scripts = $state<ScriptWithProgress[]>([]);
  let loading = $state(true);
  let creating = $state(false);
  let activeTags = $state<string[]>([]);
  let view = $state<View>('all');
  let query = $state('');
  /** Skripte, in deren Abschnitten die Suche steht - vom Server (`q=` über die Abschnitte). */
  let sectionHits = $state<Set<string>>(new Set());
  let choosingTemplate = $state(false);
  let sharing = $state<Script | null>(null);

  const VIEWS: ToggleOption<View>[] = [
    { value: 'all', label: t('scripts.list.viewAll'), icon: FileText },
    { value: 'shared', label: t('scripts.list.viewShared'), icon: Users },
    { value: 'archived', label: t('scripts.list.viewArchived'), icon: Archive },
    { value: 'templates', label: t('scripts.list.viewTemplates'), icon: LayoutTemplate }
  ];

  function inView(script: Script, which: View): boolean {
    if (which === 'templates') return script.is_template === true;
    if (script.is_template) return false;
    if (which === 'archived') return script.archived === true;
    if (script.archived) return false;
    return which === 'all' || accessOf(script) !== 'owner';
  }

  const inCurrentView = $derived(scripts.filter((script) => inView(script, view)));
  const availableTags = $derived(collectTags(inCurrentView));
  const needle = $derived(normalizeQuery(query));
  const visibleScripts = $derived(
    inCurrentView.filter(
      (script) => matchesTags(script.tags, activeTags) && (!needle || matchesSearch(script, needle) || sectionHits.has(script.id))
    )
  );
  // Nicht „heute“: die ersten Abstände sind zwanzig Minuten und ein paar Stunden.
  const dueNow = $derived(
    scripts.filter((s) => inView(s, 'all')).reduce((sum, script) => sum + script.due, 0)
  );
  const ownTemplates = $derived(scripts.filter((s) => s.is_template));

  function toggleTag(tag: string) {
    activeTags = isActive(tag)
      ? activeTags.filter((x) => x.toLowerCase() !== tag.toLowerCase())
      : [...activeTags, tag];
  }

  function isActive(tag: string): boolean {
    return activeTags.some((x) => x.toLowerCase() === tag.toLowerCase());
  }

  onMount(async () => {
    if (!(await requireUser())) return;
    await loadScripts();
    loading = false;
  });

  /**
   * Drei Anfragen für die ganze Liste, egal wie viele Skripte - nicht zwei je Skript wie bis 1.0.
   * Bei zweihundert Skripten waren das vierhundert Anfragen, bevor die Liste stand. Den Lernstand
   * je Skript rechnet der Server (`/api/scripts/overview`).
   */
  async function loadScripts() {
    const [{ data: scriptRows, error }, overview, learning] = await Promise.all([
      db.from('scripts').select('*').order('updated_at', { ascending: false }),
      loadOverview().catch(() => ({}) as Record<string, ScriptOverview>),
      loadAllLearning()
    ]);
    if (error) {
      toast.error(t('scripts.list.loadFailed'));
      return;
    }
    scripts = ((scriptRows ?? []) as Script[]).map((script) => {
      const entry = overview[script.id];
      const scores = (entry?.scores ?? []).map(([typed, spoken]) => ({ typed: Number(typed) || 0, spoken: Number(spoken) || 0 }));
      const due = entry?.due ?? 0;
      return {
        ...script, scores, due, sharedWith: entry?.shared ?? [],
        master: learning.get(script.id)?.master_practice_completed === true
      };
    });
  }

  // Volltext über die Abschnitte - verzögert, damit nicht jeder Buchstabe eine Anfrage ist.
  let searchTimer: ReturnType<typeof setTimeout> | undefined;
  $effect(() => {
    const text = needle;
    clearTimeout(searchTimer);
    if (text.length < 2) {
      sectionHits = new Set();
      return;
    }
    searchTimer = setTimeout(async () => {
      const { data } = await db.from('script_sections').select('script_id').search(text).range(0, 4999);
      if (text === needle) sectionHits = new Set((data ?? []).map((row) => row.script_id as string));
    }, 250);
    return () => clearTimeout(searchTimer);
  });

  async function createScript() {
    if (creating) return;
    creating = true;
    const { data, error } = await db
      .from('scripts')
      .insert({ title: t('scripts.list.newTitle'), description: '', tags: [] })
      .select()
      .single();
    creating = false;
    if (error || !data) {
      toast.error(t('scripts.list.createFailed'));
      return;
    }
    goto(`/scripts/${data.id}/edit`);
  }

  async function setArchived(script: Script, archived: boolean) {
    const { error } = await db.from('scripts').update({ archived }).eq('id', script.id);
    if (error) {
      toast.error(t('scripts.list.saveFailed'));
      return;
    }
    toast.success(t(archived ? 'scripts.list.archived' : 'scripts.list.restored', { title: script.title }));
    await loadScripts();
  }

  async function saveAsTemplate(script: Script) {
    const copy = await copyScript(script.id, {
      title: t('scripts.list.templateTitle', { title: script.title }),
      isTemplate: true
    });
    if (!copy) {
      toast.error(t('scripts.list.saveFailed'));
      return;
    }
    toast.success(t('scripts.list.templateSaved', { title: script.title }));
    await loadScripts();
  }

  async function deleteScript(script: Script) {
    const confirmed = await confirmAction({
      title: t('scripts.e.list.deleteTitle', { title: script.title }),
      description: t('scripts.msg.dasSkriptUndSeinLernfortschritt'),
      confirmLabel: t('scripts.ui.loeschen'),
      destructive: true
    });
    if (!confirmed) return;
    const { error } = await db.from('scripts').delete().eq('id', script.id);
    if (error) {
      toast.error(t('scripts.list.saveFailed'));
      return;
    }
    await loadScripts();
  }

  function emptyText(): string {
    if (needle || activeTags.length) return t('scripts.list.noMatch');
    return t(`scripts.list.empty.${view}`);
  }
</script>

<svelte:head>
  <title>{t('scripts.e.list.pageTitle')}</title>
</svelte:head>

<PageShell class="space-y-8">
  <div class="flex flex-wrap items-start justify-between gap-4">
    <h1 class="text-2xl font-bold tracking-tight">{t('scripts.ui.alleSkripte')}</h1>
    <div class="flex flex-wrap items-center gap-2">
      {#if dueNow > 0}
        <Button onclick={() => goto('/scripts/practice')} size="sm">
          <Clock size={16} />
          {t('scripts.e.list.practiceDue', { count: dueNow })}
        </Button>
      {/if}
      <Button variant="outline" onclick={() => goto('/scripts/import')} size="sm">
        <Upload size={16} />
        {t('scripts.e.list.import')}
      </Button>
      <DropdownMenu.Root>
        <DropdownMenu.Trigger>
          {#snippet child({ props })}
            <Button variant={dueNow > 0 ? 'outline' : 'default'} size="sm" disabled={creating} {...props}>
              <Plus size={16} />
              {creating ? t('scripts.ui.wirdAngelegt') : t('scripts.ui.neuesSkript')}
            </Button>
          {/snippet}
        </DropdownMenu.Trigger>
        <DropdownMenu.Content align="end" class="w-56">
          <DropdownMenu.Item onclick={createScript}>
            <FileText size={14} class="mr-2 text-muted-foreground" />{t('scripts.list.blank')}
          </DropdownMenu.Item>
          <DropdownMenu.Item onclick={() => (choosingTemplate = true)}>
            <LayoutTemplate size={14} class="mr-2 text-muted-foreground" />{t('scripts.list.fromTemplate')}
          </DropdownMenu.Item>
        </DropdownMenu.Content>
      </DropdownMenu.Root>
    </div>
  </div>

  <div class="space-y-4">
    <div class="flex flex-wrap items-center gap-2">
      <div class="relative w-full sm:w-auto sm:max-w-sm sm:flex-1">
        <Search size={14} class="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 text-muted-foreground" />
        <Input
          type="search"
          bind:value={query}
          class="h-8 pl-8"
          placeholder={t('scripts.list.searchPlaceholder')}
          aria-label={t('scripts.list.search')}
        />
      </div>
      <ToggleGroup options={VIEWS} value={view} onchange={(next) => (view = next)} label={t('scripts.list.view')} />
    </div>

    {#if !loading && availableTags.length > 0}
      <div class="flex flex-wrap items-center gap-1.5" role="group" aria-label={t('scripts.list.tags')}>
        {#each availableTags as entry (entry.tag)}
          <button
            type="button"
            class="rounded-full border px-2.5 py-1 text-xs transition-colors {isActive(entry.tag)
              ? 'border-primary bg-primary text-primary-foreground'
              : 'border-input text-muted-foreground hover:bg-secondary'}"
            aria-pressed={isActive(entry.tag)}
            onclick={() => toggleTag(entry.tag)}
          >
            {entry.tag}
            <span class="tabular-nums opacity-70">{entry.count}</span>
          </button>
        {/each}
        {#if activeTags.length > 0}
          <button type="button" class="px-2 text-xs text-muted-foreground underline" onclick={() => (activeTags = [])}>
            {t('scripts.ui.filterAufheben')}
          </button>
        {/if}
      </div>
    {/if}
  </div>

  {#if loading}
    <div class="flex min-h-[400px] items-center justify-center" role="status" aria-label={t('scripts.ui.wirdGeladen')}>
      <div class="size-12 animate-spin rounded-full border-4 border-muted border-t-primary"></div>
    </div>
  {:else if scripts.length === 0}
    <div class="flex flex-col items-center gap-4 rounded-lg border border-dashed bg-card p-8 text-center">
      <p class="text-sm font-medium">{t('scripts.ui.keineSkripteVorhanden')}</p>
      <div class="flex flex-wrap justify-center gap-2">
        <Button onclick={() => (choosingTemplate = true)}>
          <LayoutTemplate size={16} />{t('scripts.list.fromTemplate')}
        </Button>
        <Button variant="outline" onclick={createScript} disabled={creating}>
          <Plus size={16} />{t('scripts.list.blank')}
        </Button>
      </div>
    </div>
  {:else if visibleScripts.length === 0}
    <p class="rounded-lg border border-dashed bg-card p-6 text-center text-sm text-muted-foreground">{emptyText()}</p>
  {:else}
    <ul class="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3" aria-label={t('scripts.ui.skripte')}>
      {#each visibleScripts as script (script.id)}
        {@const access = accessOf(script)}
        <li>
          <!-- Die ganze Karte ist der Link; die Knöpfe liegen darüber (z-10). -->
          <Card class="group relative flex h-full flex-col transition-shadow focus-within:ring-2 focus-within:ring-ring hover:shadow-md">
            <a
              href={script.is_template ? `/scripts/${script.id}/edit` : `/scripts/${script.id}`}
              class="absolute inset-0 rounded-lg outline-hidden"
              aria-label={t('scripts.e.list.openScript', { title: script.title })}
            ></a>

            <CardHeader class="pb-3">
              <div class="mb-1.5 flex items-start justify-between gap-2">
                <div class="flex min-w-0 flex-1 items-center gap-2">
                  <CardTitle>{script.title}</CardTitle>
                  {#if script.master}
                    <Badge variant="award" class="shrink-0" aria-label={t('scripts.e.layout.masterBadge')}>🏆</Badge>
                  {/if}
                </div>
                <div class="relative z-10 flex shrink-0 gap-1">
                  {#if canEdit(script)}
                    <Hint text={t('scripts.ui.bearbeiten')}>
                      <Button
                        variant="ghost"
                        size="icon"
                        class="size-8"
                        aria-label={t('scripts.ui.bearbeiten')}
                        onclick={() => goto(`/scripts/${script.id}/edit`)}
                      >
                        <Pencil size={16} />
                      </Button>
                    </Hint>
                  {/if}
                  <DropdownMenu.Root>
                    <DropdownMenu.Trigger>
                      {#snippet child({ props })}
                        <Button variant="ghost" size="icon" class="size-8" aria-label={t('scripts.list.more', { title: script.title })} {...props}>
                          <MoreHorizontal size={16} />
                        </Button>
                      {/snippet}
                    </DropdownMenu.Trigger>
                    <DropdownMenu.Content align="end" class="w-56">
                      {#if isOwner(script)}
                        <DropdownMenu.Item onclick={() => (sharing = script)}>
                          <Share2 size={14} class="mr-2 text-muted-foreground" />{t('sharing.button')}
                        </DropdownMenu.Item>
                      {/if}
                      {#if !script.is_template}
                        <DropdownMenu.Item onclick={() => saveAsTemplate(script)}>
                          <Copy size={14} class="mr-2 text-muted-foreground" />{t('scripts.list.saveAsTemplate')}
                        </DropdownMenu.Item>
                      {/if}
                      {#if isOwner(script) && !script.is_template}
                        <DropdownMenu.Item onclick={() => setArchived(script, !script.archived)}>
                          {#if script.archived}
                            <ArchiveRestore size={14} class="mr-2 text-muted-foreground" />{t('scripts.list.restore')}
                          {:else}
                            <Archive size={14} class="mr-2 text-muted-foreground" />{t('scripts.list.archive')}
                          {/if}
                        </DropdownMenu.Item>
                      {/if}
                      {#if isOwner(script) && (script.archived || script.is_template)}
                        <DropdownMenu.Item class="text-destructive" onclick={() => deleteScript(script)}>
                          <Trash2 size={14} class="mr-2" />{t('scripts.ui.loeschen')}
                        </DropdownMenu.Item>
                      {/if}
                    </DropdownMenu.Content>
                  </DropdownMenu.Root>
                </div>
              </div>
              {#if script.description}
                <CardDescription class="line-clamp-2 text-sm">{script.description}</CardDescription>
              {/if}
              {#if access !== 'owner' && script.owner_name}
                <p class="mt-1 flex items-center gap-1 text-xs text-muted-foreground">
                  <Users size={12} aria-hidden="true" />
                  {t(access === 'read' ? 'sharing.sharedReadOnly' : 'sharing.sharedBy', { owner: script.owner_name })}
                </p>
              {:else if access === 'owner' && script.sharedWith.length}
                <!-- Der Besitzer sieht, dass sein Skript geteilt ist - und mit wem. -->
                <p class="mt-1 flex items-center gap-1 text-xs text-muted-foreground">
                  <Users size={12} aria-hidden="true" />
                  {t('sharing.sharedWith', { groups: script.sharedWith.join(', ') })}
                </p>
              {/if}

              {#if script.tags?.length}
                <div class="relative z-10 mt-2 flex flex-wrap gap-1.5">
                  {#each script.tags as tag (tag)}
                    <button
                      type="button"
                      class="rounded-full border px-2 py-0.5 text-xs transition-colors {isActive(tag)
                        ? 'border-primary bg-primary text-primary-foreground'
                        : 'border-input text-muted-foreground hover:bg-secondary'}"
                      aria-pressed={isActive(tag)}
                      title={isActive(tag) ? t('scripts.e.list.clearTagFilter', { tag }) : t('scripts.e.list.filterByTag', { tag })}
                      onclick={() => toggleTag(tag)}
                    >
                      {tag}
                    </button>
                  {/each}
                </div>
              {/if}
            </CardHeader>

            {#if !script.is_template}
              <CardContent class="mt-auto pt-0">
                <ScriptProgressMeter scores={script.scores} />
                {#if script.due > 0 && !script.archived}
                  <p class="mt-1.5 flex items-center gap-1 text-xs text-primary">
                    <Clock size={12} aria-hidden="true" />
                    {t('scripts.e.list.dueCount', { count: script.due })}
                  </p>
                {/if}
              </CardContent>
            {/if}
          </Card>
        </li>
      {/each}
    </ul>
  {/if}
</PageShell>

{#if choosingTemplate}
  <TemplateDialog own={ownTemplates} onClose={() => (choosingTemplate = false)} />
{/if}
{#if sharing}
  <ShareDialog table="scripts" id={sharing.id} name={sharing.title} onClose={() => (sharing = null)} onSaved={() => loadScripts()} />
{/if}
