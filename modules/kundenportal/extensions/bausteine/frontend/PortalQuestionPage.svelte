<script lang="ts">
  import { page } from '$app/state';
  import { beforeNavigate, goto } from '$app/navigation';
  import { toast } from 'svelte-sonner';
  import { ArrowLeft } from '@lucide/svelte';
  import { requireUser } from '#core/auth/auth.ts';
  import PageShell from '#core/shell/PageShell.svelte';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Progress } from '#core/design/ui/progress/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { language, t } from '#core/i18n/i18n.svelte.ts';
  import { canWrite } from '#modules/kundenportal/public/index.ts';
  import {
    AnswerField, answered, cleanAnswers, missingRequired, progress, questionsIn, type Answer, type Section
  } from '#modules/projekte/public/index.ts';
  import { loadQuestions, removeAnswerFile, saveAnswers, sendToTeam, uploadAnswerFiles, type PortalFile, type PortalQuestions } from './api';
  import { refreshNav } from './nav.svelte';

  /**
   * Fragen eines Bausteins beantworten (`/kundenportal/fragen/<id>`) - dieselben Felder wie im Team
   * (`AnswerField` aus den Projekten): die Bereiche untereinander, große Felder, oben der Fortschritt.
   * Speichert sich kurz nach jeder Änderung von selbst; „An das Team senden“ verlangt die Pflichtfragen -
   * danach liest der Kunde nur, bis das Team ihn erneut fragt. Fertig setzt den Baustein nur das Team.
   * Nur lesen: Zugang „nur lesen“ und die Kundenansicht des Teams (`canWrite`).
   */
  const DELAY = 1000;

  let data = $state<PortalQuestions | null>(null);
  let loading = $state(true);
  let answers = $state<Record<string, Answer>>({});
  let files = $state<PortalFile[]>([]);
  let saved = $state('');
  let failed = $state('');
  let saving = $state(false);
  let sending = $state(false);
  let tried = $state(false);
  let loadedId = '';
  let timer: ReturnType<typeof setTimeout> | null = null;

  const id = $derived(page.params.id ?? '');
  const questions = $derived(data?.questions ?? []);
  const editable = $derived(!!data && data.state === 'waiting' && canWrite());
  const fileQuestions = $derived(new Set(files.map((f) => f.question_id)));
  const missing = $derived(missingRequired(questions, answers, fileQuestions));
  const done = $derived(progress(questions, answers, fileQuestions));
  const current = $derived(JSON.stringify(cleanAnswers(questions, answers)));
  const dirty = $derived(!loading && !!data && current !== saved);

  $effect(() => {
    if (id && id !== loadedId) void load(id);
  });

  // Speichert sich von selbst - kurz nach der letzten Änderung.
  $effect(() => {
    const wanted = current;
    if (loading || saving || !editable || wanted === saved || wanted === failed) return;
    if (timer) clearTimeout(timer);
    timer = setTimeout(() => void save(), DELAY);
    return () => {
      if (timer) clearTimeout(timer);
    };
  });

  async function load(wanted: string) {
    loadedId = wanted;
    loading = true;
    if (!(await requireUser())) return;
    try {
      apply(await loadQuestions(wanted));
    } catch {
      data = null;
    } finally {
      loading = false;
    }
  }

  function apply(next: PortalQuestions) {
    data = next;
    answers = { ...next.answers };
    files = next.files;
    saved = JSON.stringify(cleanAnswers(next.questions, answers));
    failed = '';
  }

  async function save(): Promise<boolean> {
    if (timer) clearTimeout(timer);
    if (!data || saving) return false;
    saving = true;
    const sent = current;
    try {
      const next = await saveAnswers(data.id, JSON.parse(sent));
      data = { ...next, answers: data.answers };
      saved = sent;
      failed = '';
      return true;
    } catch (e) {
      failed = sent;
      toast.error(t('kundenportal.bausteine.notSaved'), { description: (e as Error).message });
      return false;
    } finally {
      saving = false;
    }
  }

  async function send() {
    if (!data) return;
    if (missing.length) {
      tried = true;
      toast.error(t('kundenportal.bausteine.missing', { count: missing.length }), { description: missing.join(', ') });
      return;
    }
    sending = true;
    try {
      if (dirty && !(await save())) return;
      apply(await sendToTeam(data.id));
      refreshNav();
      toast.success(t('kundenportal.bausteine.sent'), { description: t('kundenportal.bausteine.sentText') });
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      sending = false;
    }
  }

  async function upload(questionId: string, chosen: File[]) {
    if (!data) return;
    try {
      files = [...files, ...(await uploadAnswerFiles(data.id, questionId, chosen))];
      toast.success(t('kundenportal.bausteine.files.uploaded', { count: chosen.length }));
    } catch (e) {
      toast.error((e as Error).message);
    }
  }

  async function removeFile(file: { id: string }) {
    if (!data) return;
    try {
      await removeAnswerFile(data.id, file.id);
      files = files.filter((f) => f.id !== file.id);
      toast.success(t('kundenportal.bausteine.files.removed'));
    } catch (e) {
      toast.error((e as Error).message);
    }
  }

  // Vor dem Verlassen noch speichern, was offen ist.
  beforeNavigate(async (navigation) => {
    if (!dirty || !editable || navigation.type === 'leave') return;
    const target = navigation.to?.url.href;
    if (!target) return;
    navigation.cancel();
    await save();
    saved = current;
    await goto(target);
  });

  function sectionLabel(section: Section, index: number, count: number): string {
    if (section.label.trim()) return section.label.trim();
    return count === 1 ? t('kundenportal.bausteine.questions') : t('kundenportal.bausteine.section.unnamed', { n: index + 1 });
  }

  const day = (iso: string | null) => (iso ? new Date(iso).toLocaleDateString(language.locale) : '');
  const status = $derived(saving ? t('kundenportal.bausteine.saving') : editable && data && !dirty && saved !== '{}' ? t('kundenportal.bausteine.saved') : '');
</script>

<svelte:head><title>{data?.name ?? t('kundenportal.bausteine.title')}</title></svelte:head>

<PageShell>
  {#if loading}
    <div class="space-y-3"><Skeleton class="h-8 w-64" /><Skeleton class="h-40 w-full" /></div>
  {:else if !data}
    <p class="text-muted-foreground">
      {t('kundenportal.bausteine.notFound')} <a href="/kundenportal/fragen" class="hover:underline">{t('kundenportal.bausteine.back')}</a>
    </p>
  {:else}
    <form class="space-y-8" onsubmit={(e) => { e.preventDefault(); void send(); }}>
      <div class="space-y-3">
        <a href="/kundenportal/fragen" class="inline-flex items-center gap-1 text-sm text-muted-foreground hover:underline">
          <ArrowLeft size={14} />{t('kundenportal.bausteine.back')}
        </a>
        <div class="flex flex-wrap items-start justify-between gap-3">
          <div class="min-w-0">
            <h1 class="text-2xl font-bold tracking-tight">{data.name}</h1>
            <div class="mt-1 flex flex-wrap items-center gap-x-2 gap-y-1 text-sm text-muted-foreground">
              <span class="flex items-center gap-1.5">
                <span class="size-2 shrink-0 rounded-full {data.state === 'waiting' ? 'bg-warning' : 'bg-success'}" aria-hidden="true"></span>
                {data.state === 'waiting' ? t('kundenportal.bausteine.state.waiting') : t('kundenportal.bausteine.state.sentOn', { date: day(data.sent_at) })}
              </span>
              {#if status}<span aria-live="polite">· {status}</span>{/if}
            </div>
          </div>
          {#if editable}
            <Button type="submit" disabled={sending || saving}>{t('kundenportal.bausteine.send')}</Button>
          {/if}
        </div>
        {#if done.total}
          <div class="max-w-md space-y-1">
            <Progress value={done.done} max={done.total} aria-label={t('kundenportal.bausteine.progress', done)} />
            <span class="text-xs text-muted-foreground tabular-nums">{t('kundenportal.bausteine.progress', done)}</span>
          </div>
        {/if}
        {#if data.state === 'sent'}
          <p class="rounded-md border bg-muted/40 p-3 text-sm">{t('kundenportal.bausteine.locked')}</p>
        {:else if !canWrite()}
          <p class="rounded-md border bg-muted/40 p-3 text-sm">{t('kundenportal.bausteine.readOnly')}</p>
        {/if}
      </div>

      {#each data.sections as section, index (section.id)}
        {@const own = questionsIn(questions, section.id)}
        {#if own.length}
          <section class="space-y-4" aria-labelledby="bereich-{section.id}">
            <h2 id="bereich-{section.id}" class="flex items-center gap-1 text-lg font-semibold tracking-tight">
              {sectionLabel(section, index, data.sections.length)}
              {#if section.help}<InfoHint text={section.help} />{/if}
            </h2>
            {#each own as question (question.id)}
              <AnswerField
                {question}
                bind:value={answers[question.id]}
                disabled={!editable}
                invalid={tried && question.required && !answered(question, answers, fileQuestions)}
                requiredText={t('kundenportal.bausteine.required')}
                files={files.filter((f) => f.question_id === question.id)}
                canRemove={(file) => files.some((f) => f.id === file.id && f.own)}
                onupload={(chosen) => upload(question.id, chosen)}
                onremovefile={removeFile}
              />
            {/each}
          </section>
        {/if}
      {/each}

      {#if editable}
        <div class="flex justify-end">
          <Button type="submit" variant="outline" disabled={sending || saving}>{t('kundenportal.bausteine.send')}</Button>
        </div>
      {/if}
    </form>
  {/if}
</PageShell>
