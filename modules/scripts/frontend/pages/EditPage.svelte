<script lang="ts">
  import { ToggleGroup, type ToggleOption } from '#core/design/ui/toggle-group/index.ts';
  import { onMount } from 'svelte';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { page } from '$app/state';
  import { goto } from '$app/navigation';
  import { db } from '#core/api/db.ts';
  import { currentUser, requireUser } from '#core/auth/auth.ts';
  import { sectionName, type Script, type ScriptKind, type ScriptSection, type ScriptBranch, type ScriptOpenAnswer } from '#modules/scripts/frontend/types.ts';
  import { sanitizeText } from '#modules/scripts/frontend/lib/errorDetection.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Card, CardContent, CardHeader, CardTitle } from '#core/design/ui/card/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Textarea } from '#core/design/ui/textarea/index.ts';
  import { suggestKeyWords } from '#modules/scripts/frontend/lib/gist.ts';
  import SectionList from '#modules/scripts/frontend/components/SectionList.svelte';
  import SectionEditor from '#modules/scripts/frontend/components/SectionEditor.svelte';
  import { insertAt, moveTo, renumber, changedOrder, splitText } from '#modules/scripts/frontend/lib/sectionOrder.ts';
  import { cleanKeyPoints } from '#modules/scripts/frontend/lib/keyPoints.ts';
  import { editHeaderRequests } from '#modules/scripts/frontend/lib/scriptHeader.ts';
  import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
  import { parseImport } from '#modules/scripts/frontend/lib/scriptImport.ts';
  import { ClipboardPaste } from '@lucide/svelte';
  import { formatSeconds, sizeHint, spokenSeconds, SIZE_HINT_TEXT } from '#modules/scripts/frontend/lib/chunkSize.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import TagInput from '#modules/scripts/frontend/components/TagInput.svelte';
  import { Save, X, Plus, Trash2, List, Workflow, Flag, Pencil, Check } from '@lucide/svelte';
  import ScriptTreeEditor from '#modules/scripts/frontend/components/ScriptTreeEditor.svelte';
  import ScriptTextPreview from '#modules/scripts/frontend/components/ScriptTextPreview.svelte';
  import { loadBranches, loadOpenAnswers, loadScriptTitles } from '#modules/scripts/frontend/lib/scriptTree.ts';
  import OutcomeSelect from '#modules/scripts/frontend/components/OutcomeSelect.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';

  let script: Script | null = null;
  let sections: ScriptSection[] = [];
  let loading = true;
  let saving = false;
  let error = '';

  let title = '';
  let description = '';
  let tags: string[] = [];
  /** Whether this script's passages carry notes. On until it is settled. */
  let notesEnabled = true;
  let kind: ScriptKind = 'phone';

  let view: 'list' | 'tree' = 'list';
  let branches: ScriptBranch[] = [];
  let openAnswers: ScriptOpenAnswer[] = [];
  let rootId: string | null = null;
  let selectedId: string | null = null;
  /** Opened by clicking the title in the layout above. */
  let editingHeader = false;
  let seenHeaderRequests = 0;
  /** Nur für ein noch leeres Skript: der ganze Text auf einmal. */
  let pasted = '';
  let pasting = false;
  let sectionList: { edit: (id: string) => void } | null = null;
  /** The other scripts a passage can hand over to. */
  let scriptTitles: { id: string; title: string }[] = [];

  $: selected = sections.find((s) => s.id === selectedId) ?? null;
  $: selectedBranches = branches
    .filter((b) => b.from_section_id === selectedId)
    .sort((a, b) => a.position - b.position);
  $: selectedAnswers = openAnswers.filter((a) => a.from_section_id === selectedId);

  // A reactive statement, not a function: a call in the markup would only be
  // re-evaluated when `branch` changes, so a renamed passage would keep its
  // old name on every arrow pointing at it.
  $: targetNames = new Map(sections.map((section, i) => [section.id, sectionName(section, i)]));
  $: targetName = (sectionId: string) => targetNames.get(sectionId) ?? '?';

  $: scriptId = page.params.id;
  // The title lives in the layout; clicking it counts up here.
  $: if ($editHeaderRequests > seenHeaderRequests) {
    seenHeaderRequests = $editHeaderRequests;
    editingHeader = true;
  }

  onMount(async () => {
    if (!(await requireUser())) return;

    await loadScript();
    loading = false;
  });

  /**
   * Switching a passage to gist grading proposes its key words, because an
   * empty list would mean "nothing has to be said" and pass everything.
   * They are a starting point and meant to be corrected.
   */
  function setGrading(section: ScriptSection, grading: 'verbatim' | 'gist') {
    section.grading = grading;
    if (grading === 'gist' && (section.key_words ?? []).length === 0) {
      section.key_words = suggestKeyWords(section.section_text);
    }
    sections = sections;
  }

  async function loadScript() {
    const { data: scriptData, error: scriptError } = await db
      .from('scripts')
      .select('*')
      .eq('id', scriptId)
      .eq('user_id', $currentUser!.id)
      .maybeSingle();

    if (scriptError || !scriptData) {
      goto('/scripts');
      return;
    }
    // Nur zum Lesen geteilt (1.0): Bearbeiten gibt es nicht - die Übersicht statt stiller Fehler.
    if (scriptData.share_level === 'read') {
      goto(`/scripts/${scriptId}`);
      return;
    }

    script = scriptData;
    title = scriptData.title;
    description = scriptData.description || '';
    tags = scriptData.tags ?? [];
    // Rows from before notes existed have no flag, and no flag means on.
    notesEnabled = scriptData.notes_enabled !== false;
    kind = scriptData.kind === 'video' ? 'video' : 'phone';

    const { data: sectionsData } = await db
      .from('script_sections')
      .select('*')
      .eq('script_id', scriptId)
      .order('section_order');

    if (sectionsData) {
      sections = sectionsData;
    }

    rootId = scriptData.root_section_id ?? null;
    if (scriptId) {
      branches = await loadBranches(scriptId);
      openAnswers = await loadOpenAnswers(scriptId);
    }
    scriptTitles = (await loadScriptTitles($currentUser!.id)).filter((s) => s.id !== scriptId);
  }

  // --- tree editing -------------------------------------------------------
  // Structure is written through immediately, unlike the section texts, which
  // are collected until "Speichern". Dragging and connecting produce many
  // small changes and there is no sensible way to batch them.

  /**
   * Adds a passage, optionally between two others.
   *
   * `at` is where it lands in the list; leaving it out appends, which is what
   * the tree canvas wants. Putting one in the middle used to mean adding at
   * the end and moving every text up by hand.
   */
  async function handleAddSection(
    position?: { x: number; y: number },
    at?: number
  ) {
    if (!scriptId) return;
    const index = at ?? sections.length;

    const { data, error: insertError } = await db
      .from('script_sections')
      .insert({
        script_id: scriptId,
        section_order: index + 1,
        section_text: '',
        pos_x: position?.x ?? null,
        pos_y: position?.y ?? null
      })
      .select()
      .single();

    if (insertError || !data) {
      error = t('scripts.msg.fehlerBeimHinzufuegenDesAbschnitts');
      return;
    }

    sections = insertAt(sections, data, index);
    await persistOrder();
    selectedId = data.id;
    // A new passage is empty; opening it saves the extra click that every
    // insert would otherwise need.
    sectionList?.edit(data.id);
  }

  /**
   * Writes the order of the list back, but only for the rows that moved.
   *
   * Reordering is a structural change, so it is saved at once rather than
   * waiting for the save button - losing it to a stray navigation would be
   * worse than a few requests.
   */
  async function persistOrder() {
    const before = sections;
    const after = renumber(sections);
    const changed = changedOrder(before, after);
    sections = after;

    for (const section of changed) {
      const { error: orderError } = await db
        .from('script_sections')
        .update({ section_order: section.section_order })
        .eq('id', section.id);
      if (orderError) {
        error = t('scripts.msg.dieNeueReihenfolgeKonnteNicht');
        return;
      }
    }
  }

  /**
   * Macht aus eingefügtem Text die Abschnitte.
   *
   * Ein neues Skript hat keine eigene Seite mehr - es ist ein Skript ohne
   * Abschnitte, und hier steht das Feld, das es füllt. Geparst wird mit
   * demselben Werkzeug wie der Import: nummerierte Überschriften und
   * eingerückte Antworten werden zum Gesprächsbaum, gewöhnlicher Text fällt
   * auf die Trennung an Leerzeilen zurück.
   */
  async function handlePaste() {
    if (!pasted.trim() || pasting || !scriptId) return;
    pasting = true;
    error = '';

    const parsed = parseImport(pasted);
    const keyToId = new Map<string, string>();

    for (const [index, section] of parsed.sections.entries()) {
      const { data, error: insertError } = await db
        .from('script_sections')
        .insert({
          script_id: scriptId,
          section_order: index + 1,
          title: section.title || null,
          goal: section.goal || null,
          outcome: section.outcome ?? '',
          section_text: sanitizeText(section.text)
        })
        .select()
        .single();

      if (insertError || !data) {
        error = t('scripts.msg.dieAbschnitteKonntenNichtAngelegt');
        pasting = false;
        return;
      }
      keyToId.set(section.key, data.id);
    }

    for (const branch of parsed.branches) {
      const from = keyToId.get(branch.from);
      const to = keyToId.get(branch.to);
      if (!from || !to) continue;
      await db.from('script_branches').insert({
        script_id: scriptId,
        from_section_id: from,
        to_section_id: to,
        label: branch.label,
        position: 0,
        outcome: branch.outcome ?? ''
      });
    }

    // Einen Titel schlägt der Parser nur vor, wenn der Text einen hergibt -
    // und überschreiben soll er nur den Platzhalter vom Anlegen.
    if (parsed.title && (!title.trim() || title === 'Neues Skript' || title === t('scripts.list.newTitle'))) {
      title = parsed.title;
      await db.from('scripts').update({ title }).eq('id', scriptId);
    }

    pasted = '';
    pasting = false;
    await loadScript();
  }

  async function handleMoveInList(from: number, to: number) {
    if (to < 0 || to >= sections.length) return;
    sections = moveTo(sections, from, to);
    await persistOrder();
  }

  /**
   * Splits a passage at a sentence boundary into two.
   *
   * The length hint says a passage is too long; this is the answer to it that
   * does not involve cutting and pasting into a new one.
   */
  async function handleSplitSection(sectionId: string, at: number) {
    const index = sections.findIndex((section) => section.id === sectionId);
    if (index === -1) return;

    const original = sections[index];
    const halves = splitText(original.section_text, at);
    if (!halves) return;
    const { head, tail } = halves;

    const { data, error: insertError } = await db
      .from('script_sections')
      .insert({
        script_id: scriptId,
        section_order: index + 2,
        section_text: tail,
        title: original.title ? `${original.title} (2)` : null
      })
      .select()
      .single();

    if (insertError || !data) {
      error = t('scripts.e.edit.splitFailed');
      return;
    }

    original.section_text = head;
    await db
      .from('script_sections')
      .update({ section_text: head })
      .eq('id', original.id);

    sections = insertAt(sections, data, index + 1);
    await persistOrder();
  }

  async function handleMoveSection(sectionId: string, x: number, y: number) {
    sections = sections.map((s) => (s.id === sectionId ? { ...s, pos_x: x, pos_y: y } : s));
    await db.from('script_sections').update({ pos_x: x, pos_y: y }).eq('id', sectionId);
  }

  /**
   * The answer itself is typed into the diagram afterwards, not asked for in a
   * dialog first - so the branch is created with a placeholder and its id is
   * handed back, which is what opens the field on the new connection.
   */
  async function handleConnect(
    fromId: string,
    toId: string,
    handles: { from: string | null; to: string | null }
  ): Promise<string | null> {
    if (!$currentUser || !scriptId || fromId === toId) return null;

    const { data, error: insertError } = await db
      .from('script_branches')
      .insert({
        user_id: $currentUser.id,
        script_id: scriptId,
        from_section_id: fromId,
        to_section_id: toId,
        label: t('scripts.edit.defaultAnswer'),
        position: branches.filter((b) => b.from_section_id === fromId).length,
        from_handle: handles.from,
        to_handle: handles.to
      })
      .select()
      .single();

    if (insertError || !data) {
      error = t('scripts.e.edit.branchFailed');
      return null;
    }
    branches = [...branches, data];
    return data.id;
  }

  async function handleRenameBranch(branchId: string, label: string) {
    const next = label.trim();
    if (!next) return;

    branches = branches.map((b) => (b.id === branchId ? { ...b, label: next } : b));
    await db.from('script_branches').update({ label: next }).eq('id', branchId);
  }

  /** Was die Antwort für den Anruf bedeutet - wie der Text sofort geschrieben. */
  async function handleBranchOutcome(branchId: string, outcome: string) {
    branches = branches.map((b) => (b.id === branchId ? { ...b, outcome } : b));
    await db.from('script_branches').update({ outcome }).eq('id', branchId);
  }

  async function handleDeleteBranch(branchId: string) {
    branches = branches.filter((b) => b.id !== branchId);
    await db.from('script_branches').delete().eq('id', branchId);
  }

  /**
   * Turns the existing order into real connections. Without this you would
   * have to drag fourteen links by hand before you could branch anything -
   * and until then the tree view is just a stack of loose boxes.
   */
  async function handleChainSections() {
    if (!$currentUser || !scriptId || sections.length < 2) return;

    const ordered = [...sections].sort((a, b) => a.section_order - b.section_order);
    const rows = ordered.slice(0, -1).map((section, i) => ({
      user_id: $currentUser!.id,
      script_id: scriptId,
      from_section_id: section.id,
      to_section_id: ordered[i + 1].id,
      label: 'weiter',
      position: 0
    }));

    const { data, error: insertError } = await db
      .from('script_branches')
      .insert(rows)
      .select();

    if (insertError || !data) {
      error = t('scripts.msg.fehlerBeimVerbindenDerAbschnitte');
      return;
    }

    branches = data;
    if (!rootId) await handleSetRoot(ordered[0].id);
  }

  /** Writes every computed position at once. Placing a graph of a dozen
   *  passages by hand is the thing that stops people building one at all. */
  async function handleLayout(positions: { id: string; x: number; y: number }[]) {
    const byId = new Map(positions.map((p) => [p.id, p]));
    sections = sections.map((section) => {
      const next = byId.get(section.id);
      return next ? { ...section, pos_x: next.x, pos_y: next.y } : section;
    });

    for (const position of positions) {
      await db
        .from('script_sections')
        .update({ pos_x: position.x, pos_y: position.y })
        .eq('id', position.id);
    }
  }

  /**
   * Points a passage at another script. Written through at once like the rest
   * of the structure - and the text is cleared, because a handover is not
   * something you recite: reaching it ends the run and opens the next script.
   */
  async function handleLinkScript(sectionId: string, targetScriptId: string | null) {
    sections = sections.map((section) =>
      section.id === sectionId ? { ...section, links_to_script_id: targetScriptId } : section
    );
    await db
      .from('script_sections')
      .update({ links_to_script_id: targetScriptId })
      .eq('id', sectionId);
  }

  async function handleSetRoot(sectionId: string) {
    rootId = sectionId;
    await db.from('scripts').update({ root_section_id: sectionId }).eq('id', scriptId);
  }

  /** Turns a noted answer into a real branch with an empty passage to fill. */
  async function promoteAnswer(answer: ScriptOpenAnswer) {
    if (!$currentUser || !scriptId) return;

    const { data: node, error: nodeError } = await db
      .from('script_sections')
      .insert({
        script_id: scriptId,
        section_order: sections.length + 1,
        // Named after the objection it answers, so the new box is findable
        // on the canvas before anyone has written a word into it.
        title: `Antwort: ${answer.answer_text.slice(0, 40)}`,
        section_text: ''
      })
      .select()
      .single();
    if (nodeError || !node) {
      error = t('scripts.e.edit.sectionFailed');
      return;
    }

    const { data: branch } = await db
      .from('script_branches')
      .insert({
        user_id: $currentUser.id,
        script_id: scriptId,
        from_section_id: answer.from_section_id,
        to_section_id: node.id,
        label: answer.answer_text.slice(0, 60),
        position: branches.filter((b) => b.from_section_id === answer.from_section_id).length
      })
      .select()
      .single();

    await db.from('script_open_answers').update({ resolved: true }).eq('id', answer.id);

    sections = [...sections, node];
    if (branch) branches = [...branches, branch];
    openAnswers = openAnswers.filter((a) => a.id !== answer.id);
    selectedId = node.id;
  }

  async function dismissAnswer(answerId: string) {
    openAnswers = openAnswers.filter((a) => a.id !== answerId);
    await db.from('script_open_answers').update({ resolved: true }).eq('id', answerId);
  }

  async function handleSave() {
    if (!title.trim()) {
      error = t('scripts.msg.titelIstErforderlich');
      return;
    }

    saving = true;
    error = '';

    const { error: updateError } = await db
      .from('scripts')
      .update({
        title: title.trim(),
        description: description.trim(),
        tags,
        notes_enabled: notesEnabled,
        kind
      })
      .eq('id', scriptId);

    if (updateError) {
      error = t('scripts.e.edit.saveFailed');
      saving = false;
      return;
    }

    for (const section of sections) {
      const { error: sectionError } = await db
        .from('script_sections')
        .update({
          title: section.title?.trim() || null,
          section_order: section.section_order,
          section_text: sanitizeText(section.section_text),
          goal: section.goal?.trim() || null,
          grading: section.grading ?? 'verbatim',
          key_words: section.key_words ?? null,
          // Always the array, never null: `coerce_null` drops a null for a
          // JSON field, and what the payload leaves out stays in the row - a
          // list that was emptied would never become empty.
          key_points: cleanKeyPoints(section.key_points),
          note: (section.note ?? '').trim(),
          outcome: section.outcome ?? ''
        })
        .eq('id', section.id);

      if (sectionError) {
        error = t('scripts.msg.fehlerBeimSpeichernDerAbschnitte');
        saving = false;
        return;
      }
    }

    saving = false;
    goto(`/scripts/${scriptId}`);
  }

  function handleCancel() {
    goto(`/scripts/${scriptId}`);
  }

  async function handleDeleteSection(sectionId: string) {
    const confirmed = await confirmAction({
      title: t('scripts.msg.abschnittLoeschen'),
      description: t('scripts.msg.derAbschnittUndSeinLernfortschritt'),
      confirmLabel: t('scripts.ui.loeschen'),
      destructive: true
    });
    if (!confirmed) return;

    const { error: deleteError } = await db
      .from('script_sections')
      .delete()
      .eq('id', sectionId);

    if (deleteError) {
      error = t('scripts.msg.fehlerBeimLoeschenDesAbschnitts');
      return;
    }

    sections = sections.filter(s => s.id !== sectionId);
    sections = sections.map((s, index) => ({
      ...s,
      section_order: index + 1
    }));

    for (const section of sections) {
      await db
        .from('script_sections')
        .update({ section_order: section.section_order })
        .eq('id', section.id);
    }
  }


  /** Liste oder Baum - dieselbe Auswahl wie überall (`ToggleGroup`). */
  const VIEWS: ToggleOption<'list' | 'tree'>[] = [
    { value: 'list', label: t('scripts.msg.liste'), icon: List, hint: t('scripts.msg.abschnitteUntereinander') },
    { value: 'tree', label: t('scripts.msg.baum'), icon: Workflow, hint: t('scripts.msg.gespraechsverlaeufeAlsBaum') }
  ];
</script>

<svelte:head>
  <title>{t('scripts.e.edit.pageTitle', { title: script?.title || t('scripts.ui.skript') })}</title>
</svelte:head>

<div class="space-y-8">
  {#if loading}
    <div class="flex min-h-[400px] items-center justify-center">
      <div class="size-12 animate-spin rounded-full border-4 border-muted border-t-primary"></div>
    </div>
  {:else if script}
    <div class="flex flex-wrap items-center justify-between gap-2">
      <h1 class="text-2xl font-bold tracking-tight">{t('scripts.ui.bearbeiten')}</h1>
      <div class="flex gap-2">
        <Button variant="outline" size="sm" onclick={handleCancel} disabled={saving}>
          <X size={16} />
          {t('scripts.e.common.cancel')}
        </Button>
        <Button size="sm" onclick={handleSave} disabled={saving}>
          <Save size={16} />
          {saving ? t('scripts.ui.speichern') : t('scripts.ui.speichern2')}
        </Button>
      </div>
    </div>

    {#if error}
      <Card class="border-destructive bg-destructive/10">
        <CardContent class="pt-6">
          <p class="text-sm text-destructive font-medium">{error}</p>
        </CardContent>
      </Card>
    {/if}

    {#if editingHeader}
      <!-- Opened from the title above, which is the only one on the page. -->
      <Card>
        <CardContent class="space-y-4 pt-6">
          <div class="space-y-2">
            <Label for="title">{t('scripts.e.edit.title')}</Label>
            <!-- svelte-ignore a11y_autofocus -->
            <Input id="title" bind:value={title} placeholder={t('scripts.ui.skriptTitel')} spellcheck="true" autofocus />
          </div>
          <div class="space-y-2">
            <Label for="description">{t('scripts.ui.beschreibungOptional')}</Label>
            <Textarea
              id="description"
              bind:value={description}
              placeholder={t('scripts.ui.beschreibungDesSkripts')}
              rows={2}
              spellcheck="true"
            />
          </div>
          <div class="space-y-2">
            <Label for="tags">{t('scripts.ui.tagsOptional')}</Label>
            <TagInput {tags} disabled={saving} onchange={(next) => (tags = next)} />
          </div>
          <div class="space-y-2">
            <Label for="kind">{t('scripts.e.edit.kind')}</Label>
            <!-- Steuert Verhalten: ein Videoskript hat keine Kette, und nur
                 Telefonskripte erscheinen in der Anrufansicht des CRM. -->
            <select
              id="kind"
              bind:value={kind}
              disabled={saving}
              class="h-9 w-full rounded-md border border-input bg-background px-3 text-sm"
            >
              <option value="phone">{t('scripts.e.edit.kindPhone')}</option>
              <option value="video">{t('scripts.e.edit.kindVideo')}</option>
            </select>
          </div>
          <!-- Pro Skript, nicht global: an einem Skript, das noch geschrieben
               wird, sind Notizen die halbe Arbeit; an einem fertigen stehen
               sie beim Üben nur im Weg. -->
          <label class="flex items-start gap-2 text-sm">
            <input type="checkbox" bind:checked={notesEnabled} disabled={saving} class="mt-0.5" />
            <span>
              <span class="font-medium">{t('scripts.ui.notizenZuAbschnitten')}</span><br />
              <span class="text-xs text-muted-foreground">
                {t('scripts.ui.erlaubtJeAbschnittEineNotiz')}
              </span>
            </span>
          </label>
          <Button size="sm" variant="outline" onclick={() => (editingHeader = false)}>
            <Check size={15} class="mr-1" />{t('scripts.e.edit.done')}
          </Button>
        </CardContent>
      </Card>
    {/if}

    <div class="flex flex-wrap items-center justify-between gap-2">
      <h2 class="text-lg font-semibold tracking-tight">{t('scripts.e.overview.sections')}</h2>
      <div class="flex items-center gap-2">
        <ToggleGroup
          label={t('scripts.ui.ansicht')}
          options={VIEWS}
          value={view}
          onchange={(next) => (view = next)}
        />
        {#if view === 'list'}
          <Button size="sm" variant="outline" onclick={() => handleAddSection()}>
            <Plus size={16} />
            {t('scripts.ui.abschnittHinzufuegen')}
          </Button>
        {/if}
      </div>
    </div>

    {#if view === 'tree'}
      <ScriptTreeEditor
        {sections}
        {branches}
        {openAnswers}
        {rootId}
        {scriptTitles}
        onAddSection={handleAddSection}
        onEditSection={(id) => (selectedId = id)}
        onMoveSection={handleMoveSection}
        onConnect={handleConnect}
        onLayout={handleLayout}
        onRenameBranch={handleRenameBranch}
        onDeleteBranch={handleDeleteBranch}
        onSetRoot={handleSetRoot}
        onChainSections={handleChainSections}
      />

      {#if selected}
        <Card>
          <CardHeader class="pb-4">
            <div class="flex flex-wrap items-center justify-between gap-2">
              <CardTitle>{sectionName(selected, sections.indexOf(selected))}</CardTitle>
              <div class="flex gap-2">
                {#if rootId !== selected.id}
                  <Button size="sm" variant="outline" onclick={() => handleSetRoot(selected.id)}>
                    <Flag size={16} class="mr-1.5" />{t('scripts.ui.alsEinstieg')}
                  </Button>
                {/if}
                <Button
                  variant="ghost"
                  size="sm"
                  class="hover:bg-destructive/10 hover:text-destructive"
                  onclick={() => handleDeleteSection(selected.id)}
                >
                  <Trash2 size={16} />{t('scripts.ui.loeschen')}
                </Button>
              </div>
            </div>
          </CardHeader>
          <CardContent class="space-y-4">
            <Input
              bind:value={selected.title}
              placeholder={t('scripts.ui.nameDesAbschnittsZB')}
              aria-label={t('scripts.ui.nameDesAbschnitts')}
              class="font-medium"
            />

            {#if selected.links_to_script_id}
              <p class="rounded-md border border-primary/40 bg-primary/5 p-3 text-sm">
                {t('scripts.ui.dieserAbschnittUebergibtAnEin')}
              </p>
            {:else}
              <!-- Derselbe Editor wie in der Liste: ein Abschnitt hat einen
                   Ort, an dem er bearbeitet wird, nicht zwei. -->
              <SectionEditor
                bind:section={sections[sections.findIndex((entry) => entry.id === selected.id)]}
                onsplit={(at) => handleSplitSection(selected.id, at)}
                {notesEnabled}
                phone={kind !== 'video'}
                onchange={() => (sections = sections)}
              />
            {/if}

            {#if scriptTitles.length > 0}
              <div class="space-y-1.5">
                <Label for="link-script">{t('scripts.ui.uebergangZuEinemAnderenSkript')}</Label>
                <select
                  id="link-script"
                  value={selected.links_to_script_id ?? ''}
                  onchange={(event) =>
                    handleLinkScript(
                      selected.id,
                      (event.currentTarget as HTMLSelectElement).value || null
                    )}
                  class="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm ring-offset-background focus-visible:outline-hidden focus-visible:ring-2 focus-visible:ring-ring"
                >
                  <option value="">{t('scripts.ui.keinUebergang')}</option>
                  {#each scriptTitles as other (other.id)}
                    <option value={other.id}>{other.title}</option>
                  {/each}
                </select>
              </div>
            {/if}

            {#if selectedBranches.length > 0}
              <!-- The same answers as on the diagram's edges, as a list: on the
                   canvas two labels can end up on top of each other, here every
                   answer of this passage is reachable in a fixed order. -->
              <div class="space-y-1.5">
                <p class="flex items-center gap-1.5 text-xs font-medium text-muted-foreground">
                  {t('scripts.e.edit.answersFromHere')}
                  {#if kind !== 'video'}
                    <!-- Die Auswahl je Zeile ist die Bedeutung beim Anruf (0.11). -->
                    <InfoHint text={`${t('scripts.outcome.label')}: ${t('scripts.outcome.hint')}`} />
                  {/if}
                </p>
                {#each selectedBranches as branch (branch.id)}
                  <div class="flex flex-wrap items-center gap-2 sm:flex-nowrap">
                    <Input
                      value={branch.label}
                      class="h-8 min-w-0 flex-1 basis-40 text-sm"
                      aria-label={t('scripts.ui.antwort')}
                      onchange={(event) =>
                        handleRenameBranch(branch.id, (event.target as HTMLInputElement).value)}
                    />
                    <span class="shrink-0 text-xs text-muted-foreground">
                      → {targetName(branch.to_section_id)}
                    </span>
                    {#if kind !== 'video'}
                      <OutcomeSelect
                        value={branch.outcome}
                        size="sm"
                        class="sm:w-44 sm:shrink-0"
                        ariaLabel={t('scripts.outcome.ofAnswer', { label: branch.label })}
                        onchange={(next) => handleBranchOutcome(branch.id, next)}
                      />
                    {/if}
                    <Button
                      variant="ghost"
                      size="sm"
                      class="shrink-0 hover:bg-destructive/10 hover:text-destructive"
                      onclick={() => handleDeleteBranch(branch.id)}
                    >
                      <Trash2 size={14} />
                    </Button>
                  </div>
                {/each}
              </div>
            {/if}

            {#if selectedAnswers.length > 0}
              <!-- What real calls produced here. One click turns an objection
                   into a branch with an empty passage to fill. -->
              <div class="space-y-2 rounded-lg border border-warning-border bg-warning-subtle p-3">
                <p class="text-xs font-medium">{t('scripts.ui.hierNotierteAntworten')}</p>
                {#each selectedAnswers as answer (answer.id)}
                  <div class="flex flex-wrap items-center gap-2 text-xs">
                    <span class="flex-1">{t('scripts.e.edit.quoted', { text: answer.answer_text })}</span>
                    <Button size="sm" variant="outline" onclick={() => promoteAnswer(answer)}>
                      {t('scripts.ui.alsZweigAnlegen')}
                    </Button>
                    <button type="button" class="underline text-muted-foreground"
                      onclick={() => dismissAnswer(answer.id)}>{t('scripts.e.edit.dismiss')}</button>
                  </div>
                {/each}
              </div>
            {/if}
          </CardContent>
        </Card>
      {/if}
    {:else if sections.length === 0}
      <!--
        Ein Skript ohne Abschnitte ist ein neues Skript. Statt einer leeren
        Liste steht hier das Feld, das es füllt - dieselbe Seite, auf der es
        danach bearbeitet wird, nicht mehr eine eigene davor.
      -->
      <Card>
        <CardHeader>
          <CardTitle class="flex items-center gap-2">
            <ClipboardPaste size={18} />
            {t('scripts.ui.skriptEinfuegen')}
            <InfoHint text={t('scripts.e.edit.pasteHint')} />
          </CardTitle>
        </CardHeader>
        <CardContent class="space-y-3">
          <!-- svelte-ignore a11y_autofocus -->
          <Textarea
            bind:value={pasted}
            rows={14}
            spellcheck="true"
            placeholder={t('scripts.ui.halloHierIstNNkennst')}
            class="font-mono text-sm"
            autofocus
          />
          <div class="flex flex-wrap items-center gap-2">
            <Button onclick={handlePaste} disabled={!pasted.trim() || pasting}>
              {pasting ? t('scripts.ui.wirdAngelegt') : t('scripts.ui.abschnitteAnlegen')}
            </Button>
            <Button variant="outline" onclick={() => handleAddSection()} disabled={pasting}>
              <Plus size={16} />
              {t('scripts.ui.leerenAbschnittAnlegen')}
            </Button>
          </div>
        </CardContent>
      </Card>
    {:else}
    <SectionList
      bind:this={sectionList}
      bind:sections
      {rootId}
      oninsert={(index) => handleAddSection(undefined, index)}
      onmove={handleMoveInList}
      ondelete={handleDeleteSection}
      onsetroot={handleSetRoot}
      onsplit={handleSplitSection}
      {notesEnabled}
      phone={kind !== 'video'}
      onchange={() => (sections = sections)}
    />
    {/if}
  {/if}
</div>
