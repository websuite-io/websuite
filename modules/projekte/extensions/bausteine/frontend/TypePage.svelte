<script lang="ts">
  import { page } from '$app/state';
  import { beforeNavigate, goto } from '$app/navigation';
  import { toast } from 'svelte-sonner';
  import { ArrowDown, ArrowUp, BookOpen, Clock, Ellipsis, Info, ListChecks, Plus, Trash2 } from '@lucide/svelte';
  import { currentUser, requireUser } from '#core/auth/auth.ts';
  import AppSidebarLayout from '#core/shell/AppSidebarLayout.svelte';
  import PageShell from '#core/shell/PageShell.svelte';
  import CompanyField from '#core/shell/CompanyField.svelte';
  import type { SideGroup } from '#core/shell/sideList.ts';
  import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
  import InfoHint from '#core/design/InfoHint.svelte';
  import * as DropdownMenu from '#core/design/ui/dropdown-menu/index.ts';
  import * as Popover from '#core/design/ui/popover/index.ts';
  import { Button, buttonVariants } from '#core/design/ui/button/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { Textarea } from '#core/design/ui/textarea/index.ts';
  import { ToggleGroup } from '#core/design/ui/toggle-group/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { deleteType, loadType, saveType, type AssetType } from './api.svelte';
  import {
    choicesFrom, emptyQuestion, emptySection, moveQuestion, moveTo, questionsIn, withSections, type DraftQuestion, type Section
  } from './logic';
  import Markdown from './Markdown.svelte';
  import QuestionEditor from './QuestionEditor.svelte';

  /**
   * Eine Bausteinart bearbeiten (`/projekte/bausteine/art/<id>`, neu: `/art/neu`) - über den ganzen Bildschirm
   * und so schlicht wie ein Skript: der Name ist der Titel und wird dort geändert, klein darunter die
   * Gültigkeit. Links „So erstellst du das“ und die Bereiche (`?bereich=<id>`, „+ Bereich“ unten in der
   * Leiste); in der Mitte nur der gewählte Bereich - sein Name direkt bearbeitbar, darunter die Fragen als
   * Liste, „+ Frage“ am Ende. Hinweise, Verschieben und Entfernen im ⋯-Menü - der Bereiche auch direkt in
   * der Leiste (umbenennen, ziehen, Alt + Pfeil; Core 1.3.8).
   *
   * Gespeichert wird von selbst, kurz nach der letzten Änderung (und vor dem Verlassen der Seite); eine
   * neue Art entsteht, sobald sie einen Namen hat. Fragen ohne Text bleiben hier stehen, bis man sie
   * ausfüllt. Der Server prüft das Recht `projekte.bausteine.arten` und bringt Fragen und Bereiche in feste
   * Form (`questions.clean_type`).
   */
  const RIGHT = 'projekte.bausteine.arten';
  const GUIDE = 'anleitung';
  const DELAY = 800;

  let loadedId = $state<string | null>(null);
  let current = $state<AssetType | null>(null);
  let loading = $state(true);
  let saving = $state(false);
  let name = $state('');
  let description = $state('');
  let months = $state<number | null>(null);
  let companyId = $state('');
  let sections = $state<Section[]>([]);
  let questions = $state<DraftQuestion[]>([]);
  let saved = $state('');
  let failed = $state('');
  let dragging = $state<string | null>(null);
  let dropTarget = $state<string | null>(null);
  let preview = $state<'write' | 'preview'>('write');
  let sectionHelp = $state(false);
  let timer: ReturnType<typeof setTimeout> | null = null;

  let canEdit = $derived(Boolean($currentUser?.is_staff || $currentUser?.rights?.includes(RIGHT)));
  let routeId = $derived(page.params.id ?? 'neu');
  let requested = $derived(page.url.searchParams.get('bereich'));
  let active = $derived(
    requested && (requested === GUIDE || sections.some((s) => s.id === requested)) ? requested : (sections[0]?.id ?? GUIDE)
  );
  let activeIndex = $derived(sections.findIndex((s) => s.id === active));
  let payload = $derived(JSON.stringify(build()));
  let dirty = $derived(!loading && payload !== saved);
  /** Was das Speichern aufhält - ohne Namen oder mit einer Auswahl ohne Antworten. */
  let blocker = $derived(
    !name.trim()
      ? t('projekte.bausteine.types.nameMissing')
      : questions.some((q) => q.kind === 'choice' && q.label.trim() && !choicesFrom(q.choicesText).length)
        ? t('projekte.bausteine.types.choicesMissing')
        : ''
  );

  $effect(() => {
    const id = routeId;
    if (id !== loadedId) void load(id);
  });

  // Von selbst speichern - kurz nach der letzten Änderung, nicht bei jedem Tastendruck.
  $effect(() => {
    const wanted = payload;
    if (loading || saving || !canEdit || wanted === saved || wanted === failed || blocker) return;
    if (timer) clearTimeout(timer);
    timer = setTimeout(() => void save(), DELAY);
    return () => {
      if (timer) clearTimeout(timer);
    };
  });

  async function load(id: string) {
    loadedId = id;
    loading = true;
    if (!(await requireUser())) return;
    try {
      current = id === 'neu' ? null : await loadType(id);
      if (id !== 'neu' && !current) toast.error(t('projekte.bausteine.types.notFound'));
      fill(current);
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      loading = false;
    }
  }

  function fill(row: AssetType | null) {
    name = row?.name ?? '';
    description = row?.description ?? '';
    months = row?.valid_months ?? null;
    companyId = '';
    const shaped = row ? withSections(row.questions, row.sections) : { questions: [], sections: [emptySection(t('projekte.bausteine.section.first'))] };
    sections = shaped.sections;
    questions = shaped.questions.map((q) => ({ ...q, choicesText: (q.choices ?? []).join('\n') }));
    saved = row ? JSON.stringify(build()) : '';
    failed = '';
  }

  /** Was an den Server geht - Fragen ohne Text bleiben nur hier. */
  function build(): Partial<AssetType> {
    return {
      name: name.trim(),
      description,
      valid_months: months ? Number(months) : null,
      sections: sections.map((s) => ({ id: s.id, label: s.label.trim(), help: s.help.trim() })),
      questions: questions
        .filter((q) => q.label.trim())
        .map((q) => ({
          id: q.id, label: q.label.trim(), kind: q.kind, required: q.required, help: q.help.trim(), section: q.section,
          ...(q.kind === 'choice' ? { choices: choicesFrom(q.choicesText) } : {})
        }))
    };
  }

  async function save(): Promise<boolean> {
    if (timer) clearTimeout(timer);
    if (blocker || saving) return false;
    const sent = payload;
    saving = true;
    try {
      const row = JSON.parse(sent) as Partial<AssetType>;
      const stored = await saveType(current?.id ?? null, { ...row, ...(!current && companyId ? { company_id: companyId } : {}) });
      const created = !current;
      current = stored;
      saved = sent;
      failed = '';
      if (created) {
        loadedId = stored.id;
        await goto(`/projekte/bausteine/art/${stored.id}${page.url.search}`, { replace: true, reset: false });
      }
      return true;
    } catch (e) {
      failed = sent;
      toast.error(t('projekte.bausteine.types.notSaved'), { description: (e as Error).message });
      return false;
    } finally {
      saving = false;
    }
  }

  /** Der Name eines Bereichs - ohne Namen (ältere Arten) „Fragen“ bzw. „Bereich n“. */
  function sectionLabel(section: Section, index: number): string {
    if (section.label.trim()) return section.label.trim();
    return sections.length === 1 ? t('projekte.bausteine.types.questions') : t('projekte.bausteine.section.unnamed', { n: index + 1 });
  }

  function hrefFor(id: string): string {
    const query = new URLSearchParams(page.url.search);
    query.set('bereich', id);
    return `${page.url.pathname}?${query}`;
  }

  let groups = $derived<SideGroup[]>([
    { items: [{ id: GUIDE, label: t('projekte.bausteine.howto'), href: hrefFor(GUIDE), icon: BookOpen }] },
    {
      label: t('projekte.bausteine.sections'),
      // Umbenennen, Verschieben, Hinweis und Entfernen direkt in der Leiste (⋯, Rechtsklick, langes Tippen).
      onreorder: canEdit ? (from: number, to: number) => moveSection(from, to) : undefined,
      items: sections.map((section, index) => ({
        id: section.id,
        label: sectionLabel(section, index),
        href: hrefFor(section.id),
        icon: ListChecks,
        ...(canEdit
          ? {
              onrename: (label: string) => renameSection(section.id, label),
              menu: [
                { label: t('projekte.bausteine.section.help'), icon: Info, onselect: () => void editSectionHelp(section.id) },
                { label: t('projekte.bausteine.section.addAfter'), icon: Plus, onselect: () => void addSection(index) },
                { label: t('projekte.bausteine.section.remove'), icon: Trash2, destructive: true, onselect: () => void removeSection(index) }
              ]
            }
          : {})
      }))
    }
  ]);

  // --- Bereiche ---------------------------------------------------------------------------------

  async function addSection(after = sections.length - 1) {
    const section = emptySection();
    sections = [...sections.slice(0, after + 1), section, ...sections.slice(after + 1)];
    sectionHelp = false;
    await goto(hrefFor(section.id), { reset: false });
    document.getElementById('section-label')?.focus();
  }

  function moveSection(from: number, to: number) {
    sections = moveTo(sections, from, to);
    const order = new Map(sections.map((s, n) => [s.id, n]));
    questions = [...questions].sort((a, b) => (order.get(a.section ?? '') ?? 0) - (order.get(b.section ?? '') ?? 0));
  }

  async function removeSection(index: number) {
    const section = sections[index];
    const inside = questionsIn(questions, section.id).length;
    if (inside) {
      const ok = await confirmAction({
        title: t('projekte.bausteine.section.deleteTitle'),
        description: t('projekte.bausteine.section.deleteDescription', { name: sectionLabel(section, index), count: inside }),
        confirmLabel: t('common.delete'),
        destructive: true
      });
      if (!ok) return;
    }
    sections = sections.filter((s) => s.id !== section.id);
    questions = questions.filter((q) => q.section !== section.id);
    await goto(hrefFor(sections[Math.max(0, index - 1)]?.id ?? GUIDE), { reset: false });
  }

  function renameSection(id: string, label: string) {
    sections = sections.map((s) => (s.id === id ? { ...s, label } : s));
  }

  /** Den Hinweis eines Bereichs bearbeiten - aus der Leiste wechselt das erst zu diesem Bereich. */
  async function editSectionHelp(id = active) {
    if (id !== active) await goto(hrefFor(id), { reset: false });
    sectionHelp = true;
    requestAnimationFrame(() => document.getElementById('section-help')?.focus());
  }

  // --- Fragen -----------------------------------------------------------------------------------

  function addQuestion(sectionId: string) {
    const question = { ...emptyQuestion(sectionId), choicesText: '' };
    questions = moveQuestion([...questions, question], sections, question.id, { section: sectionId }) as DraftQuestion[];
    requestAnimationFrame(() => document.getElementById(`q-${question.id}-label`)?.focus());
  }

  function toSection(id: string, sectionId: string) {
    questions = moveQuestion(questions, sections, id, { section: sectionId }) as DraftQuestion[];
    const at = sections.findIndex((s) => s.id === sectionId);
    if (at >= 0) toast.success(t('projekte.bausteine.types.moved', { name: sectionLabel(sections[at], at) }));
  }

  function dropQuestion(event: DragEvent, targetId: string, index: number) {
    event.preventDefault();
    if (dragging && dragging !== targetId) questions = moveQuestion(questions, sections, dragging, { index }) as DraftQuestion[];
    dragging = null;
    dropTarget = null;
  }

  // --- Löschen, Verlassen -------------------------------------------------------------------------

  async function remove() {
    if (!current) return;
    const ok = await confirmAction({
      title: t('projekte.bausteine.types.deleteTitle'),
      description: t('projekte.bausteine.types.deleteDescription', { name: current.name }),
      confirmLabel: t('common.delete'),
      destructive: true
    });
    if (!ok) return;
    try {
      await deleteType(current.id);
      toast.success(t('projekte.bausteine.types.deleted'));
      saved = payload;
      await goto('/projekte/bausteine');
    } catch (e) {
      toast.error((e as Error).message);
    }
  }

  // Vor dem Verlassen noch speichern; geht das nicht (kein Name, Auswahl leer), fragen.
  beforeNavigate(async (navigation) => {
    const untouched = !current && !name.trim() && !questions.some((q) => q.label.trim());
    if (!dirty || untouched || navigation.type === 'leave' || navigation.to?.url.pathname === page.url.pathname) return;
    navigation.cancel();
    const target = navigation.to?.url.href;
    if (!target) return;
    if (!blocker && (await save())) return void goto(target);
    const leave = await confirmAction({
      title: t('projekte.bausteine.leave.title'),
      description: blocker || t('projekte.bausteine.leave.text'),
      confirmLabel: t('common.discard'),
      destructive: true
    });
    if (leave) {
      saved = payload;
      await goto(target);
    }
  });

  let shownSections = $derived(sections.map((section, index) => ({ section, label: sectionLabel(section, index) })));
  let title = $derived(name.trim() || t('projekte.bausteine.types.create'));
  let status = $derived(
    saving ? t('projekte.bausteine.saving') : dirty && blocker && (current || name.trim()) ? blocker : !dirty && current ? t('projekte.bausteine.savedShort') : ''
  );
  const plain = 'w-full min-w-0 bg-transparent outline-none placeholder:text-muted-foreground/70';
</script>

<svelte:head><title>{title}</title></svelte:head>

<AppSidebarLayout {title} back={{ label: t('projekte.bausteine.title'), href: '/projekte/bausteine' }} {groups} activeId={active}>
  {#snippet heading()}
    <h1 class="text-2xl font-bold tracking-tight">
      <!-- svelte-ignore a11y_autofocus -->
      <input
        class="{plain} truncate"
        bind:value={name}
        maxlength={120}
        placeholder={t('projekte.bausteine.types.namePlaceholder')}
        aria-label={t('projekte.bausteine.types.name')}
        disabled={!canEdit}
        autofocus={routeId === 'neu'}
      />
    </h1>
  {/snippet}

  {#snippet meta()}
    {#if !loading && canEdit}
      <Popover.Root>
        <Popover.Trigger class="-ml-1 inline-flex h-6 items-center gap-1 rounded-md px-1 hover:bg-muted hover:text-foreground">
          <Clock size={12} />{months ? t('projekte.bausteine.types.validFor', { months }) : t('projekte.bausteine.types.validAlways')}
        </Popover.Trigger>
        <Popover.Content align="start" class="w-64 space-y-1.5 p-3">
          <Label for="asset-type-months" class="flex items-center gap-1">
            {t('projekte.bausteine.types.months')}<InfoHint text={t('projekte.bausteine.types.monthsHint')} />
          </Label>
          <Input id="asset-type-months" type="number" inputmode="numeric" min={1} max={120} bind:value={months} />
        </Popover.Content>
      </Popover.Root>
      {#if status}<span aria-live="polite">· {status}</span>{/if}
      {#if current}
        <DropdownMenu.Root>
          <DropdownMenu.Trigger class="{buttonVariants({ variant: 'ghost', size: 'icon-sm' })} ml-auto text-muted-foreground" aria-label={t('projekte.bausteine.types.menu')}>
            <Ellipsis />
          </DropdownMenu.Trigger>
          <DropdownMenu.Content align="end" class="w-52">
            <DropdownMenu.Item variant="destructive" onSelect={remove}><Trash2 />{t('projekte.bausteine.types.deleteTitle')}</DropdownMenu.Item>
          </DropdownMenu.Content>
        </DropdownMenu.Root>
      {/if}
    {/if}
  {/snippet}

  {#snippet footer()}
    {#if canEdit && !loading}
      <Button type="button" variant="ghost" size="sm" class="-ml-2 text-muted-foreground" onclick={() => addSection()}><Plus />{t('projekte.bausteine.section.add')}</Button>
    {/if}
  {/snippet}

  <PageShell>
    {#if loading}
      <div class="space-y-4"><Skeleton class="h-7 w-48" /><Skeleton class="h-40 w-full" /></div>
    {:else if !canEdit}
      <div class="rounded-lg border border-dashed bg-card p-8 text-center text-sm text-muted-foreground">{t('projekte.bausteine.types.noRight')}</div>
    {:else}
      <div class="space-y-4">
        {#if !current}<CompanyField id="asset-type-company" bind:value={companyId} />{/if}

        {#if activeIndex < 0}
          <div class="flex flex-wrap items-center justify-between gap-2">
            <h2 class="flex items-center gap-1 text-lg font-semibold tracking-tight">
              <label for="asset-type-howto">{t('projekte.bausteine.howto')}</label><InfoHint text={t('projekte.bausteine.types.howtoHint')} />
            </h2>
            <ToggleGroup
              label={t('projekte.bausteine.types.view')}
              value={preview}
              onchange={(v) => (preview = v)}
              options={[{ value: 'write' as const, label: t('projekte.bausteine.types.write') }, { value: 'preview' as const, label: t('projekte.bausteine.types.preview') }]}
            />
          </div>
          {#if preview === 'write'}
            <Textarea id="asset-type-howto" class="min-h-80 font-mono text-sm" bind:value={description} placeholder={t('projekte.bausteine.types.howtoPlaceholder')} />
          {:else if description.trim()}
            <Markdown source={description} />
          {:else}
            <p class="text-sm text-muted-foreground">{t('projekte.bausteine.types.previewEmpty')}</p>
          {/if}
        {:else}
          {@const section = sections[activeIndex]}
          {@const own = questionsIn(questions, section.id)}
          <div class="flex items-start gap-2">
            <div class="min-w-0 flex-1 space-y-1">
              <h2 class="text-lg font-semibold tracking-tight">
                <span class="sr-only">{sectionLabel(section, activeIndex)}</span>
                <input
                  id="section-label"
                  class={plain}
                  bind:value={sections[activeIndex].label}
                  maxlength={120}
                  placeholder={sectionLabel(section, activeIndex)}
                  aria-label={t('projekte.bausteine.section.name')}
                />
              </h2>
              {#if section.help || sectionHelp}
                <input
                  id="section-help"
                  class="{plain} text-sm text-muted-foreground"
                  bind:value={sections[activeIndex].help}
                  maxlength={500}
                  placeholder={t('projekte.bausteine.section.help')}
                  aria-label={t('projekte.bausteine.section.help')}
                />
              {/if}
            </div>
            <DropdownMenu.Root>
              <DropdownMenu.Trigger class="{buttonVariants({ variant: 'ghost', size: 'icon-sm' })} text-muted-foreground" aria-label={t('projekte.bausteine.section.menu')}>
                <Ellipsis />
              </DropdownMenu.Trigger>
              <DropdownMenu.Content align="end" class="w-56">
                <DropdownMenu.Item onSelect={() => editSectionHelp()}><Info />{t('projekte.bausteine.section.help')}</DropdownMenu.Item>
                <DropdownMenu.Item disabled={activeIndex === 0} onSelect={() => moveSection(activeIndex, activeIndex - 1)}><ArrowUp />{t('projekte.bausteine.types.up')}</DropdownMenu.Item>
                <DropdownMenu.Item disabled={activeIndex === sections.length - 1} onSelect={() => moveSection(activeIndex, activeIndex + 1)}><ArrowDown />{t('projekte.bausteine.types.down')}</DropdownMenu.Item>
                <DropdownMenu.Item onSelect={() => addSection(activeIndex)}><Plus />{t('projekte.bausteine.section.addAfter')}</DropdownMenu.Item>
                <DropdownMenu.Separator />
                <DropdownMenu.Item variant="destructive" onSelect={() => removeSection(activeIndex)}><Trash2 />{t('projekte.bausteine.section.remove')}</DropdownMenu.Item>
              </DropdownMenu.Content>
            </DropdownMenu.Root>
          </div>
          {#if own.length}
            <ul class="divide-y">
              {#each own as question, index (question.id)}
                {@const at = questions.findIndex((q) => q.id === question.id)}
                <QuestionEditor
                  bind:question={questions[at]}
                  {index}
                  count={own.length}
                  sections={shownSections}
                  dragging={dragging === question.id}
                  dropTarget={dropTarget === question.id && dragging !== question.id}
                  onmove={(direction) => (questions = moveQuestion(questions, sections, question.id, { index: index + direction }) as DraftQuestion[])}
                  onsection={(sectionId) => toSection(question.id, sectionId)}
                  onremove={() => (questions = questions.filter((q) => q.id !== question.id))}
                  ondragstart={(event) => { dragging = question.id; event.dataTransfer?.setData('text/plain', question.id); if (event.dataTransfer) event.dataTransfer.effectAllowed = 'move'; }}
                  ondragend={() => { dragging = null; dropTarget = null; }}
                  ondragover={(event) => { if (dragging) { event.preventDefault(); dropTarget = question.id; } }}
                  ondrop={(event) => dropQuestion(event, question.id, index)}
                />
              {/each}
            </ul>
          {/if}
          <Button type="button" variant="ghost" size="sm" class="-ml-2 text-muted-foreground" onclick={() => addQuestion(section.id)}><Plus />{t('projekte.bausteine.types.addQuestion')}</Button>
        {/if}
      </div>
    {/if}
  </PageShell>
</AppSidebarLayout>
