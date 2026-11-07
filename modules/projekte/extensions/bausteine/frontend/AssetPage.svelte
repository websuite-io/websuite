<script lang="ts">
  import { page } from '$app/state';
  import { beforeNavigate, goto } from '$app/navigation';
  import { toast } from 'svelte-sonner';
  import { ArrowRight, BookOpen, Ellipsis, ListChecks, Trash2 } from '@lucide/svelte';
  import { requireUser } from '#core/auth/auth.ts';
  import { db } from '#core/api/db.ts';
  import AppSidebarLayout from '#core/shell/AppSidebarLayout.svelte';
  import PageShell from '#core/shell/PageShell.svelte';
  import type { SideGroup } from '#core/shell/sideList.ts';
  import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
  import ChangeHistory from '#core/design/ChangeHistory.svelte';
  import InfoHint from '#core/design/InfoHint.svelte';
  import * as DropdownMenu from '#core/design/ui/dropdown-menu/index.ts';
  import { Button, buttonVariants } from '#core/design/ui/button/index.ts';
  import { Progress } from '#core/design/ui/progress/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { t, language } from '#core/i18n/i18n.svelte.ts';
  import {
    createAsset, deleteAsset, deleteFile, findAsset, loadAsset, loadFiles, loadType, updateAsset, uploadFiles,
    type Asset, type AssetFile, type AssetType
  } from './api.svelte';
  import {
    STATES, answered, backPath, cleanAnswers, missingRequired, progress, questionsIn, stateOf, withSections,
    type Answer, type Question, type Section
  } from './logic';
  import { AnswerField } from '#modules/projekte/public/index.ts';
  import Contributions from '#core/shell/Contributions.svelte';
  import Markdown from './Markdown.svelte';
  import StateDot from './StateDot.svelte';

  /**
   * Einen Baustein ausfüllen (`/projekte/bausteine/<id>`; noch keiner: `/neu?art=…&organisation=…[&projekt=…]`)
   * - über den ganzen Bildschirm und schlicht wie ein Skript: links „So erstellst du das“ und die Bereiche der
   * Art (`?bereich=<id>`), darunter klein Kunde, Stand und Fortschritt; in der Mitte die Fragen des Bereichs
   * mit großen Feldern, ohne Kästen.
   *
   * Ein Entwurf speichert sich von selbst (der erste Eintrag legt den Baustein an). „Fertig“ verlangt alle
   * Pflichtfragen (der Server prüft dasselbe) und zählt die Version hoch; an einem fertigen Baustein heißt
   * der Knopf „Speichern“ (neue Version), an einem abgelaufenen „Bestätigen“ - dort speichert nichts von selbst.
   * `?von=` sagt, wohin „Zurück“ führt (Organisation, Projekt) - nur Wege innerhalb der App (`backPath`).
   */
  const GUIDE = 'anleitung';
  const DELAY = 1000;

  let loadedKey = $state<string | null>(null);
  let loading = $state(true);
  let kind = $state<AssetType | null>(null);
  let sections = $state<Section[]>([]);
  let questions = $state<Question[]>([]);
  let asset = $state<Asset | null>(null);
  let organizationName = $state('');
  let answers = $state<Record<string, Answer>>({});
  let files = $state<AssetFile[]>([]);
  let saved = $state('');
  let failed = $state('');
  let saving = $state(false);
  let tried = $state(false);
  let version = $state(0);
  let timer: ReturnType<typeof setTimeout> | null = null;

  let routeId = $derived(page.params.id ?? 'neu');
  let typeId = $derived(asset?.asset_type_id ?? page.url.searchParams.get('art') ?? '');
  let organizationId = $derived(asset?.organization_id ?? page.url.searchParams.get('organisation') ?? '');
  let projectId = $derived(page.url.searchParams.get('projekt'));
  let back = $derived(backPath(page.url.searchParams.get('von')));
  let assetState = $derived(stateOf(asset));
  let draft = $derived(assetState === 'missing' || assetState === 'draft');
  let fileQuestions = $derived(new Set(files.map((f) => f.question_id)));
  let missing = $derived(missingRequired(questions, answers, fileQuestions));
  let done = $derived(progress(questions, answers, fileQuestions));
  let current = $derived(JSON.stringify(cleanAnswers(questions, answers)));
  let dirty = $derived(!loading && current !== saved);
  let requested = $derived(page.url.searchParams.get('bereich'));
  let active = $derived(
    requested && (requested === GUIDE || sections.some((s) => s.id === requested)) ? requested : (sections[0]?.id ?? GUIDE)
  );
  let activeSection = $derived(sections.find((s) => s.id === active) ?? null);

  $effect(() => {
    const key = `${routeId}|${routeId === 'neu' ? page.url.searchParams.get('art') + '|' + page.url.searchParams.get('organisation') : ''}`;
    if (key !== loadedKey) void load(key, routeId);
  });

  // Ein Entwurf speichert sich von selbst - kurz nach der letzten Änderung; ein leerer entsteht nicht.
  $effect(() => {
    const wanted = current;
    if (loading || saving || !draft || !kind || wanted === saved || wanted === failed || (!asset && wanted === '{}')) return;
    if (timer) clearTimeout(timer);
    timer = setTimeout(() => void save(false, true), DELAY);
    return () => {
      if (timer) clearTimeout(timer);
    };
  });

  async function load(key: string, id: string) {
    loadedKey = key;
    loading = true;
    tried = false;
    if (!(await requireUser())) return;
    try {
      let found = id === 'neu' ? null : await loadAsset(id);
      const wantedType = found?.asset_type_id ?? page.url.searchParams.get('art') ?? '';
      const wantedOrg = found?.organization_id ?? page.url.searchParams.get('organisation') ?? '';
      if (id === 'neu' && wantedType && wantedOrg) {
        // Gibt es ihn schon, öffnet sich der vorhandene - höchstens einer je Art und Kunde.
        found = await findAsset(wantedType, wantedOrg);
        if (found) {
          loadedKey = `${found.id}|`;
          await goto(withQuery(`/projekte/bausteine/${found.id}`, ['art', 'organisation', 'projekt']), { replace: true, reset: false });
        }
      }
      asset = found;
      kind = wantedType ? await loadType(wantedType) : null;
      if (!kind) {
        toast.error(t('projekte.bausteine.notFound'));
        return;
      }
      ({ questions, sections } = withSections(kind.questions, kind.sections));
      organizationName = found?.organization_name ?? (await organizationOf(wantedOrg));
      answers = { ...(found?.answers ?? {}) };
      files = found ? await loadFiles(found.id) : [];
      saved = JSON.stringify(cleanAnswers(questions, answers));
      failed = '';
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      loading = false;
    }
  }

  async function organizationOf(id: string): Promise<string> {
    if (!id) return '';
    const { data } = await db.from('crm_organizations').select('name').eq('id', id);
    return ((data as { name: string }[] | null) ?? [])[0]?.name ?? '';
  }

  /** Die jetzige Adresse ohne `drop` - etwa nach dem Anlegen ohne `art` und `organisation`. */
  function withQuery(path: string, drop: string[] = []): string {
    const query = new URLSearchParams(page.url.search);
    for (const key of drop) query.delete(key);
    const text = query.toString();
    return `${path}${text ? `?${text}` : ''}`;
  }

  function hrefFor(id: string): string {
    const query = new URLSearchParams(page.url.search);
    query.set('bereich', id);
    return `${page.url.pathname}?${query}`;
  }

  function sectionLabel(section: Section, index: number): string {
    if (section.label.trim()) return section.label.trim();
    return sections.length === 1 ? t('projekte.bausteine.types.questions') : t('projekte.bausteine.section.unnamed', { n: index + 1 });
  }

  function openIn(sectionId: string): number {
    return questionsIn(questions, sectionId).filter((q) => q.required && !answered(q, answers, fileQuestions)).length;
  }

  let groups = $derived<SideGroup[]>([
    ...(kind?.description.trim() ? [{ items: [{ id: GUIDE, label: t('projekte.bausteine.howto'), href: hrefFor(GUIDE), icon: BookOpen }] }] : []),
    {
      label: t('projekte.bausteine.sections'),
      items: sections.map((section, index) => ({ id: section.id, label: sectionLabel(section, index), href: hrefFor(section.id), icon: ListChecks }))
    }
  ]);

  let nextSection = $derived.by(() => {
    const at = sections.findIndex((s) => s.id === active);
    return at >= 0 ? (sections[at + 1] ?? null) : (sections[0] ?? null);
  });

  // --- Speichern ----------------------------------------------------------------------------------

  async function afterCreate(created: Asset) {
    asset = created;
    loadedKey = `${created.id}|`;
    await goto(withQuery(`/projekte/bausteine/${created.id}`, ['art', 'organisation', 'projekt']), { replace: true, reset: false });
  }

  async function ensureAsset(): Promise<Asset> {
    if (asset) return asset;
    const sent = current;
    const created = await createAsset({
      asset_type_id: typeId, organization_id: organizationId, answers: JSON.parse(sent),
      ...(projectId ? { source_project_id: projectId } : {})
    });
    saved = sent;
    await afterCreate(created);
    return created;
  }

  /** `quiet`: von selbst gespeicherter Entwurf - ohne Meldung, außer es geht schief. */
  async function save(finish: boolean, quiet = false): Promise<boolean> {
    if (timer) clearTimeout(timer);
    if (finish && missing.length) {
      tried = true;
      toast.error(t('projekte.bausteine.missing', { count: missing.length }), { description: missing.join(', ') });
      const first = sections.find((s) => openIn(s.id) > 0);
      if (first && first.id !== active) await goto(hrefFor(first.id), { reset: false });
      return false;
    }
    if (saving) return false;
    saving = true;
    const sent = current;
    try {
      const status = finish || !draft ? 'done' : 'draft';
      const clean = JSON.parse(sent);
      if (asset) asset = await updateAsset(asset.id, { answers: clean, status });
      else {
        const created = await createAsset({
          asset_type_id: typeId, organization_id: organizationId, answers: clean, status,
          ...(projectId ? { source_project_id: projectId } : {})
        });
        await afterCreate(created);
      }
      saved = sent;
      failed = '';
      version += 1;
      if (!quiet) toast.success(status === 'done' ? t('projekte.bausteine.saved.done', { version: asset?.version ?? 1 }) : t('projekte.bausteine.saved.draft'));
      return true;
    } catch (e) {
      failed = sent;
      toast.error(t('projekte.bausteine.notSaved'), { description: (e as Error).message });
      return false;
    } finally {
      saving = false;
    }
  }

  async function upload(questionId: string, chosen: File[]) {
    try {
      const target = await ensureAsset();
      files = [...files, ...(await uploadFiles(target.id, questionId, chosen))];
      toast.success(t('projekte.bausteine.files.uploaded', { count: chosen.length }));
    } catch (e) {
      toast.error((e as Error).message);
    }
  }

  async function removeFile(file: AssetFile) {
    try {
      await deleteFile(file);
      files = files.filter((f) => f.id !== file.id);
      toast.success(t('projekte.bausteine.files.removed'));
    } catch (e) {
      toast.error((e as Error).message);
    }
  }

  async function remove() {
    if (!asset || !kind) return;
    const ok = await confirmAction({
      title: t('projekte.bausteine.delete.title'),
      description: t('projekte.bausteine.delete.description', { name: kind.name }),
      confirmLabel: t('common.delete'),
      destructive: true
    });
    if (!ok) return;
    try {
      await deleteAsset(asset.id);
      toast.success(t('projekte.bausteine.deleted'));
      saved = current;
      await goto(back);
    } catch (e) {
      toast.error((e as Error).message);
    }
  }

  // Ein Entwurf wird vor dem Verlassen gespeichert; Änderungen an einem fertigen Baustein werden erfragt.
  beforeNavigate(async (navigation) => {
    if (!dirty || navigation.type === 'leave' || navigation.to?.url.pathname === page.url.pathname) return;
    navigation.cancel();
    const target = navigation.to?.url.href;
    if (!target) return;
    if (draft && (await save(false, true))) return void goto(target);
    const leave = await confirmAction({
      title: t('projekte.bausteine.leave.title'),
      description: t('projekte.bausteine.leave.text'),
      confirmLabel: t('common.discard'),
      destructive: true
    });
    if (leave) {
      saved = current;
      await goto(target);
    }
  });

  const day = (iso: string | null) => (iso ? new Date(iso.length === 10 ? `${iso}T12:00:00` : iso).toLocaleDateString(language.locale) : '');
  let historyLabels = $derived({ answers: t('projekte.bausteine.field.answers'), status: t('projekte.bausteine.field.status') });
  let primaryLabel = $derived(
    assetState === 'stale' ? t('projekte.bausteine.confirm') : assetState === 'ready' ? t('common.save') : t('projekte.bausteine.markDone')
  );
  let title = $derived(kind?.name ?? t('projekte.bausteine.asset'));
  let backLabel = $derived(back === '/projekte/bausteine' ? t('projekte.bausteine.title') : t('common.back'));
  let status = $derived(saving ? t('projekte.bausteine.saving') : draft && asset && !dirty ? t('projekte.bausteine.savedShort') : '');
</script>

<svelte:head><title>{organizationName ? `${title} · ${organizationName}` : title}</title></svelte:head>

<AppSidebarLayout {title} back={{ label: backLabel, href: back }} {groups} activeId={active}>
  {#snippet meta()}
    {#if kind}
      {#if organizationId}<a href="/crm/organisation/{organizationId}" class="basis-full truncate text-sm hover:text-foreground hover:underline">{organizationName}</a>{/if}
      <span class="flex items-center gap-1.5"><StateDot state={assetState} />{t(STATES[assetState].labelKey)}</span>
      {#if asset?.version}<span>· v{asset.version}</span>{/if}
      {#if asset?.valid_until}<span>· {t('projekte.bausteine.validUntil', { date: day(asset.valid_until) })}</span>{/if}
      {#if status}<span aria-live="polite">· {status}</span>{/if}
      {#if asset}
        <span class="ml-auto flex items-center">
          <ChangeHistory table="projekte_assets" id={asset.id} name={kind.name} labels={historyLabels} {version} />
          <DropdownMenu.Root>
            <DropdownMenu.Trigger class="{buttonVariants({ variant: 'ghost', size: 'icon-sm' })} text-muted-foreground" aria-label={t('projekte.bausteine.menu')}>
              <Ellipsis />
            </DropdownMenu.Trigger>
            <DropdownMenu.Content align="end" class="w-52">
              <DropdownMenu.Item variant="destructive" onSelect={remove}><Trash2 />{t('projekte.bausteine.delete.title')}</DropdownMenu.Item>
            </DropdownMenu.Content>
          </DropdownMenu.Root>
        </span>
      {/if}
      {#if done.total}
        <div class="basis-full space-y-1 pt-1">
          <Progress value={done.done} max={done.total} aria-label={t('projekte.bausteine.progress', { done: done.done, total: done.total })} />
          <span class="tabular-nums">{t('projekte.bausteine.progress', { done: done.done, total: done.total })}</span>
        </div>
      {/if}
      <!-- Was Erweiterungen am Baustein zeigen, etwa „Im Portal freigeben“ (`kundenportal.bausteine`). -->
      {#if asset}<Contributions name="projekte.bausteine.asset" props={{ assetId: asset.id, questions, sections }} />{/if}
    {/if}
  {/snippet}

  <PageShell>
    {#if loading}
      <div class="space-y-4"><Skeleton class="h-7 w-48" /><Skeleton class="h-64 w-full" /></div>
    {:else if !kind}
      <div class="rounded-lg border border-dashed bg-card p-8 text-center text-sm text-muted-foreground">{t('projekte.bausteine.notFound')}</div>
    {:else}
      <form class="space-y-8" onsubmit={(e) => { e.preventDefault(); void save(true); }}>
        <div class="flex flex-wrap items-center justify-between gap-2">
          <h2 class="flex min-w-0 items-center gap-1 text-lg font-semibold tracking-tight">
            <span class="truncate">{activeSection ? sectionLabel(activeSection, sections.indexOf(activeSection)) : t('projekte.bausteine.howto')}</span>
            {#if activeSection?.help}<InfoHint text={activeSection.help} />{/if}
          </h2>
          <Button type="submit" disabled={saving || (assetState === 'ready' && !dirty)}>{primaryLabel}</Button>
        </div>

        {#if !activeSection}
          <Markdown source={kind.description} />
        {:else}
          {@const own = questionsIn(questions, activeSection.id)}
          {#if own.length}
            {#each own as question (question.id)}
              <AnswerField
                {question}
                bind:value={answers[question.id]}
                invalid={tried && question.required && !answered(question, answers, fileQuestions)}
                files={files.filter((f) => f.question_id === question.id)}
                onupload={(chosen) => upload(question.id, chosen)}
                onremovefile={removeFile}
              />
            {/each}
          {:else}
            <p class="text-sm text-muted-foreground">{t('projekte.bausteine.section.empty')}</p>
          {/if}
        {/if}

        {#if nextSection || asset?.source_project_id}
          <div class="flex flex-wrap items-center justify-between gap-2">
            {#if asset?.source_project_id}
              <p class="text-xs text-muted-foreground">
                {t('projekte.bausteine.fromProject')}
                <a href="/projekte/projekt/{asset.source_project_id}" class="hover:underline">{asset.source_project_name}</a>
              </p>
            {/if}
            {#if nextSection}
              <Button variant="ghost" class="ml-auto text-muted-foreground" href={hrefFor(nextSection.id)}>
                {t('projekte.bausteine.next', { name: sectionLabel(nextSection, sections.indexOf(nextSection)) })}<ArrowRight />
              </Button>
            {/if}
          </div>
        {/if}
      </form>
    {/if}
  </PageShell>
</AppSidebarLayout>
