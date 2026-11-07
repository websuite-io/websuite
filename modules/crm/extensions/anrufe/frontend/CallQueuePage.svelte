<script lang="ts">
  import { BRAND } from '#core/design/brand/brand.ts';
  import { onDestroy, onMount } from 'svelte';
  import { page } from '$app/state';
  import { goto } from '$app/navigation';
  import { requireUser } from '#core/auth/auth.ts';
  import PageShell from '#core/shell/PageShell.svelte';
  import { fromSearchParams } from '#core/design/data-table/dataTable.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { Textarea } from '#core/design/ui/textarea/index.ts';
  import { toast } from 'svelte-sonner';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { ArrowLeft, Check, PhoneOff, RotateCcw, SkipForward, Timer, Undo2 } from '@lucide/svelte';
  import {
    continuationsFrom,
    initialPath,
    listPhoneScripts,
    loadScriptTree,
    OUTCOMES,
    sectionName,
    type Continuation,
    type Script,
    type ScriptChoice,
    type ScriptSection,
    type ScriptTree
  } from '#modules/scripts/public/index.ts';
  import { db } from '#core/api/db.ts';
  import { loadCustomFields } from '#core/api/customFields.ts';
  import {
    contactPhone,
    expandStatusAlias,
    formatDuration,
    LEAD_STATUSES,
    loadCrmSettings,
    loadPage,
    loadTeam,
    organizationTableConfig,
    patchCrmSettings,
    PhoneLink,
    StatusBadge,
    type CrmSettings,
    type Organization
  } from '#modules/crm/public/index.ts';
  import { loadCallTypes, NOT_REACHED, saveCall, type CallType } from './calls';

  /**
   * Telefonieren als Abarbeitung (CRM 0.4): eine Liste von Organisationen - die gefilterte Liste
   * (seit CRM 0.7 die der Organisationen) oder eine einzelne (`?organisation=`) -,
   * und je Organisation derselbe Ablauf:
   *
   * 1. **Anruftyp** (Kaltakquise …) - gilt für die ganze Runde, umstellbar.
   * 2. Wählen, dann **erreicht?** *Nein* → Grund antippen, gespeichert, nächste Organisation.
   * 3. *Ja* → das **Skript des Typs** (eigenes je Konto, Einstellungen im CRM).
   *    Die Antworten tragen ihre Bedeutung (`OUTCOMES` aus `modules/scripts/public`).
   * 4. **Abschluss:** der Status, der daraus folgt (je Typ eingestellt) - änderbar -,
   *    eine Notiz, speichern, nächste Organisation.
   *
   * Gespeichert wird am Server in einem Zug (`/api/crm/anrufe/calls`) - an der Organisation
   * (seit CRM 0.9 ohne Lead), mit ihrem Ansprechpartner.
   */

  type Step = 'dial' | 'notReached' | 'script' | 'wrap' | 'done';

  let loading = $state(true);
  let queue = $state<Organization[]>([]);
  let index = $state(0);
  let org = $derived<Organization | null>(queue[index] ?? null);
  let called = $state(0);
  let notReachedCount = $state(0);

  let types = $state<CallType[]>([]);
  let typeId = $state('');
  let callType = $derived(types.find((x) => x.id === typeId) ?? null);
  let settings = $state<CrmSettings | null>(null);
  let scripts = $state<ScriptChoice[]>([]);

  let step = $state<Step>('dial');
  let scriptId = $state('');
  let script = $state<Script | null>(null);
  let tree = $state<ScriptTree | null>(null);
  let walked = $state<ScriptSection[]>([]);
  let outcomes = $state<string[]>([]);
  let answers = $state<{ section_id: string; text: string }[]>([]);
  let otherAnswer = $state('');
  let statusChoice = $state('');
  let notes = $state('');
  let saving = $state(false);

  let startedAt = $state(Date.now());
  let now = $state(Date.now());
  let clock: ReturnType<typeof setInterval>;
  let seconds = $derived(Math.max(0, Math.round((now - startedAt) / 1000)));

  let current = $derived(walked.at(-1));
  let continuations = $derived<Continuation[]>(tree && current ? continuationsFrom(tree, current.id) : []);
  /** Der Status, der aus den Ergebnissen folgt - das letzte, das der Typ zuordnet. */
  let suggested = $derived.by(() => {
    if (!callType) return '';
    for (const outcome of [...outcomes].reverse()) {
      const status = callType.outcome_status[outcome];
      if (status) return status;
    }
    return '';
  });
  let backToList = $derived(listHref());

  onMount(async () => {
    if (!(await requireUser())) return;
    clock = setInterval(() => (now = Date.now()), 1000);
    const [loadedTypes, loadedSettings, loadedScripts, team] = await Promise.all([
      loadCallTypes().catch(() => []),
      loadCrmSettings(),
      listPhoneScripts().catch(() => []),
      loadTeam().catch(() => new Map())
    ]);
    types = loadedTypes;
    settings = loadedSettings;
    scripts = loadedScripts;
    typeId = types.some((x) => x.id === loadedSettings.last_call_type) ? loadedSettings.last_call_type : (types[0]?.id ?? '');
    queue = await loadQueue(team).catch((e) => {
      toast.error((e as Error).message);
      return [];
    });
    loading = false;
    startLead();
  });

  onDestroy(() => clearInterval(clock));


  /** Die Organisationen der Runde: eine oder die Liste mit ihrem Filter, am längsten nicht angerufen zuerst. */
  async function loadQueue(team: Map<number, never> | Map<number, unknown>): Promise<Organization[]> {
    const params = new URLSearchParams(expandStatusAlias(page.url.searchParams) ?? page.url.search);
    if (params.has('organisation')) {
      const single = params.get('organisation') ?? '';
      if (!single) return [];
      const { data } = await db.from('crm_organizations').select('*').eq('id', single).maybeSingle();
      return data ? [data as Organization] : [];
    }
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const base = organizationTableConfig(team as any, await loadCustomFields('crm_organizations'));
    const config = { ...base, defaultSort: { column: 'last_contacted_at', ascending: true }, pageSize: 500 };
    const state = { ...fromSearchParams(params, config), page: 0 };
    return (await loadPage<Organization>('crm_organizations', state, config)).rows;
  }

  function listHref() {
    const params = new URLSearchParams(page.url.search);
    if (params.has('organisation')) return org ? `/crm/organisation/${org.id}` : '/crm';
    return params.toString() ? `/crm?${params}` : '/crm';
  }

  function startLead() {
    step = queue.length ? 'dial' : 'done';
    walked = [];
    outcomes = [];
    answers = [];
    otherAnswer = '';
    notes = '';
    statusChoice = '';
    startedAt = Date.now();
    now = startedAt;
  }

  function next() {
    if (index + 1 >= queue.length) {
      step = 'done';
      return;
    }
    index += 1;
    startLead();
  }

  function chooseType(id: string) {
    typeId = id;
    void patchCrmSettings({ last_call_type: id }).catch(() => undefined);
  }

  async function reached() {
    startedAt = Date.now();
    now = startedAt;
    step = 'script';
    const own = settings?.call_scripts[typeId] ?? '';
    await chooseScript(scripts.some((s) => s.id === own) ? own : '');
  }

  async function chooseScript(id: string) {
    scriptId = id;
    walked = [];
    outcomes = [];
    script = null;
    tree = null;
    if (!id) return;
    const loaded = await loadScriptTree(id).catch(() => null);
    script = loaded?.script ?? null;
    tree = loaded?.tree ?? null;
    if (tree) {
      const first = initialPath(tree).slice(0, 1);
      walked = first;
      noteSection(first[0]);
    }
  }

  function noteSection(section: ScriptSection | undefined) {
    if (section?.outcome) outcomes = [...outcomes, section.outcome];
  }

  function keepOtherAnswer() {
    if (current && otherAnswer.trim()) answers = [...answers, { section_id: current.id, text: otherAnswer.trim() }];
    otherAnswer = '';
  }

  function go(c: Continuation) {
    keepOtherAnswer();
    if (c.outcome) outcomes = [...outcomes, c.outcome];
    walked = [...walked, c.to];
    noteSection(c.to);
  }

  function stepBack() {
    if (walked.length < 2) return;
    walked = walked.slice(0, -1);
    // Das zuletzt erreichte Ergebnis gilt nicht mehr - zurück heisst: nicht so gesagt.
    outcomes = outcomes.slice(0, -1);
  }

  function wrapUp() {
    keepOtherAnswer();
    statusChoice = suggested || org?.status || '';
    step = 'wrap';
  }

  async function store(draft: { reached: boolean; reason?: string }) {
    if (!org) return;
    saving = true;
    try {
      const result = await saveCall({
        organization_id: org.id,
        call_type_id: typeId || null,
        reached: draft.reached,
        not_reached_reason: draft.reason ?? '',
        outcomes: draft.reached ? outcomes : [],
        // Nur mitschicken, wenn von Hand anders als das, was aus dem Skript folgt.
        status: draft.reached && statusChoice && statusChoice !== (suggested || org.status) ? statusChoice : undefined,
        occurred_at: new Date(startedAt).toISOString(),
        duration_seconds: draft.reached ? seconds : 0,
        script_id: draft.reached ? (script?.id ?? null) : null,
        script_title: draft.reached ? (script?.title ?? '') : '',
        path: draft.reached ? walked.map((s) => s.id) : [],
        answers: draft.reached ? answers : [],
        notes: notes.trim()
      });
      called += 1;
      if (!draft.reached) notReachedCount += 1;
      if (result.status_to !== result.status_from) {
        toast.success(t('crm.anrufe.queue.savedStatus', { status: t(LEAD_STATUSES.find((s) => s.value === result.status_to)?.labelKey ?? result.status_to) }));
      } else {
        toast.success(t('crm.anrufe.call.saved'));
      }
      next();
    } catch (e) {
      toast.error(t('crm.common.notSaved', { error: (e as Error).message }));
    } finally {
      saving = false;
    }
  }

  function outcomeLabel(value: string) {
    const known = OUTCOMES.find((o) => o.value === value);
    return known ? t(known.labelKey) : value;
  }

  function personOf(o: Organization) {
    return [o.contact_first_name, o.contact_last_name].filter(Boolean).join(' ') || o.name;
  }
</script>

<svelte:head>
  <title>{t('crm.anrufe.queue.title')} · CRM - {BRAND.name}</title>
</svelte:head>

<PageShell>
  {#if loading}
    <div class="space-y-3"><Skeleton class="h-8 w-64" /><Skeleton class="h-64 w-full" /></div>
  {:else}
    <div class="space-y-8">
      <div class="flex flex-wrap items-center justify-between gap-3">
        <div class="space-y-1">
          <a href={backToList} class="inline-flex items-center gap-1 text-sm text-muted-foreground hover:underline">
            <ArrowLeft size={14} />{t('crm.anrufe.queue.back')}
          </a>
          <h1 class="text-2xl font-bold tracking-tight">{t('crm.anrufe.queue.title')}</h1>
          {#if queue.length && step !== 'done'}
            <p class="text-sm text-muted-foreground">{t('crm.anrufe.queue.progress', { n: index + 1, total: queue.length })}</p>
          {/if}
        </div>
        <div class="flex flex-wrap items-center gap-2">
          <label class="text-sm text-muted-foreground" for="call-type">{t('crm.anrufe.queue.type')}</label>
          <select
            id="call-type"
            class="h-9 rounded-md border border-input bg-background px-2 text-sm"
            value={typeId}
            disabled={step === 'script' || step === 'wrap'}
            onchange={(e) => chooseType(e.currentTarget.value)}
          >
            {#each types as type (type.id)}<option value={type.id}>{type.name}</option>{/each}
          </select>
          {#if step === 'script' || step === 'wrap'}
            <span class="inline-flex items-center gap-1 rounded-md bg-muted px-2 py-1 font-mono text-sm" aria-live="off">
              <Timer size={14} />{formatDuration(seconds)}
              <button class="ml-1 text-muted-foreground hover:text-foreground" onclick={() => { startedAt = Date.now(); now = startedAt; }} aria-label={t('crm.anrufe.call.restartTimer')}>
                <RotateCcw size={12} />
              </button>
            </span>
          {/if}
        </div>
      </div>

      {#if step === 'done'}
        <div class="space-y-4 rounded-lg border bg-card p-4 sm:p-5">
          <h2 class="text-lg font-semibold tracking-tight">{queue.length ? t('crm.anrufe.queue.done') : t('crm.anrufe.queue.empty')}</h2>
          {#if queue.length}
            <p class="text-sm text-muted-foreground">{t('crm.anrufe.queue.summary', { called, notReached: notReachedCount })}</p>
          {/if}
          <Button href={backToList}>{t('crm.anrufe.queue.back')}</Button>
        </div>
      {:else if org}
        <div class="grid gap-4 lg:grid-cols-[20rem_minmax(0,1fr)]">
          <!-- Wen man anruft -->
          <div class="h-fit space-y-3 rounded-lg border bg-card p-4 sm:p-5">
            <div>
              <a href="/crm/organisation/{org.id}" class="text-lg font-semibold tracking-tight hover:underline">{personOf(org)}</a>
              <p class="text-sm text-muted-foreground">
                {#if org.contact_role}{org.contact_role} · {/if}<a href="/crm/organisation/{org.id}" class="hover:underline">{org.name}</a>
              </p>
            </div>
            <PhoneLink phone={contactPhone(org)} big />
            <div class="flex flex-wrap items-center gap-2 text-sm"><StatusBadge status={org.status} /></div>
            {#if org.notes}
              <p class="line-clamp-6 whitespace-pre-line rounded-md border bg-muted/40 p-3 text-sm">{org.notes}</p>
            {/if}
          </div>

          <!-- Der Ablauf -->
          <div class="space-y-4 rounded-lg border bg-card p-4 sm:p-5">
            {#if step === 'dial'}
              <h2 class="text-lg font-semibold tracking-tight">{t('crm.anrufe.queue.reachedQuestion')}</h2>
              <div class="flex flex-wrap gap-2">
                <Button onclick={reached}><Check size={16} class="mr-1" />{t('crm.anrufe.queue.reached')}</Button>
                <Button variant="outline" onclick={() => (step = 'notReached')}><PhoneOff size={16} class="mr-1" />{t('crm.anrufe.queue.notReached')}</Button>
                <Button variant="ghost" onclick={next}><SkipForward size={16} class="mr-1" />{t('crm.anrufe.queue.skip')}</Button>
              </div>
            {:else if step === 'notReached'}
              <h2 class="text-lg font-semibold tracking-tight">{t('crm.anrufe.queue.why')}</h2>
              <div class="flex flex-wrap gap-2">
                {#each NOT_REACHED as reason (reason.value)}
                  <Button variant="outline" disabled={saving} onclick={() => store({ reached: false, reason: reason.value })}>{t(reason.labelKey)}</Button>
                {/each}
              </div>
              <Textarea rows={2} placeholder={t('crm.anrufe.call.notes')} bind:value={notes} />
              <Button variant="ghost" size="sm" onclick={() => (step = 'dial')}><Undo2 size={14} class="mr-1" />{t('crm.anrufe.call.stepBack')}</Button>
            {:else if step === 'script'}
              <div class="flex flex-wrap items-center justify-between gap-2">
                <h2 class="text-lg font-semibold tracking-tight">{t('crm.anrufe.call.guide')}</h2>
                <select
                  class="h-9 rounded-md border border-input bg-background px-2 text-sm"
                  value={scriptId}
                  onchange={(e) => chooseScript(e.currentTarget.value)}
                  aria-label={t('crm.anrufe.call.script')}
                >
                  <option value="">{t('crm.anrufe.call.noScript')}</option>
                  {#each scripts as choice (choice.id)}<option value={choice.id}>{choice.title}</option>{/each}
                </select>
              </div>
              {#if current && tree}
                <ol class="flex flex-wrap gap-1 text-xs text-muted-foreground">
                  {#each walked as stepItem, i (stepItem.id + i)}<li>{i > 0 ? '→ ' : ''}{sectionName(stepItem)}</li>{/each}
                </ol>
                <div class="space-y-2">
                  <h3 class="text-sm font-medium">{sectionName(current)}</h3>
                  <p class="whitespace-pre-line text-base leading-relaxed">{current.section_text}</p>
                </div>
                {#if continuations.length}
                  <div class="flex flex-wrap gap-2">
                    {#each continuations as c (c.to.id + (c.branchId ?? ''))}
                      <Button variant="outline" onclick={() => go(c)}>{c.label}</Button>
                    {/each}
                  </div>
                {/if}
                <Textarea rows={2} placeholder={t('crm.anrufe.call.otherAnswer')} bind:value={otherAnswer} />
              {:else if !scripts.length}
                <p class="text-sm text-muted-foreground">
                  {t('crm.anrufe.call.noScripts.before')} <a href="/scripts" class="underline">{t('crm.anrufe.call.noScripts.link')}</a>
                  {t('crm.anrufe.call.noScripts.after')}
                </p>
              {:else if !scriptId}
                <p class="text-sm text-muted-foreground">{t('crm.anrufe.queue.noScriptForType')} <a href="/crm/einstellungen" class="underline">{t('crm.nav.settings')}</a></p>
              {/if}
              {#if outcomes.length}
                <p class="text-xs text-muted-foreground">{t('crm.anrufe.queue.outcomes', { list: outcomes.map(outcomeLabel).join(' · ') })}</p>
              {/if}
              <div class="flex flex-wrap gap-2">
                <Button onclick={wrapUp}>{t('crm.anrufe.queue.finish')}</Button>
                <Button variant="ghost" disabled={walked.length < 2} onclick={stepBack}>{t('crm.anrufe.call.stepBack')}</Button>
              </div>
            {:else if step === 'wrap'}
              <h2 class="text-lg font-semibold tracking-tight">{t('crm.anrufe.call.outcome')}</h2>
              {#if outcomes.length}
                <p class="text-sm">{outcomes.map(outcomeLabel).join(' · ')}</p>
              {/if}
              <div class="space-y-1.5">
                <label class="text-sm font-medium" for="call-status">{t('crm.anrufe.call.newStatus')}</label>
                <select id="call-status" class="h-9 w-full rounded-md border border-input bg-background px-3 text-sm sm:w-72" bind:value={statusChoice}>
                  {#each LEAD_STATUSES as status (status.value)}<option value={status.value}>{t(status.labelKey)}</option>{/each}
                </select>
              </div>
              <Textarea rows={3} placeholder={t('crm.anrufe.call.notes')} bind:value={notes} />
              <div class="flex flex-wrap gap-2">
                <Button disabled={saving} onclick={() => store({ reached: true })}>
                  <Check size={16} class="mr-1" />{saving ? t('crm.common.saving') : t('crm.anrufe.queue.saveNext')}
                </Button>
                <Button variant="ghost" onclick={() => (step = 'script')}>{t('crm.anrufe.call.stepBack')}</Button>
              </div>
            {/if}
          </div>
        </div>
      {/if}
    </div>
  {/if}
</PageShell>
