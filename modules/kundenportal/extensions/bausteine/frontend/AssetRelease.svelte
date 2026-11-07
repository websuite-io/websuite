<!--
  Am Baustein im Team (Platz `projekte.bausteine.asset` auf der Seite „Baustein ausfüllen“): „Im Portal
  freigeben“ - alle Fragen oder nur bestimmte (je Bereich wählbar). Freigegeben steht darunter der Stand
  (wartet auf Kunde / vom Kunden gesendet), mit „Freigabe ändern“ bzw. „Erneut freigeben“ und „Freigabe
  beenden“ im Dialog. Ist die Erweiterung aus, zeigt die Registry nichts davon.
-->
<script lang="ts">
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { Share2 } from '@lucide/svelte';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Checkbox } from '#core/design/ui/checkbox/index.ts';
  import * as Dialog from '#core/design/ui/dialog/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { RadioGroup, RadioGroupItem } from '#core/design/ui/radio-group/index.ts';
  import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
  import { language, t } from '#core/i18n/i18n.svelte.ts';
  import { questionsIn, type Question, type Section } from '#modules/projekte/public/index.ts';
  import { endRelease, loadRelease, saveRelease, type Release } from './api';
  import { forgetReleaseState } from './releaseStates.svelte';

  let { assetId, questions, sections }: { assetId: string; questions: Question[]; sections: Section[] } = $props();

  let release = $state<Release | null>(null);
  let loaded = $state(false);
  let open = $state(false);
  let busy = $state(false);
  let mode = $state<'all' | 'some'>('all');
  let chosen = $state<string[]>([]);

  onMount(async () => {
    release = await loadRelease(assetId).catch(() => null);
    loaded = true;
  });

  function start() {
    mode = release && release.question_ids ? 'some' : 'all';
    chosen = release?.question_ids ? [...release.question_ids] : questions.map((q) => q.id);
    open = true;
  }

  function toggle(ids: string[], on: boolean) {
    chosen = on ? [...new Set([...chosen, ...ids])] : chosen.filter((id) => !ids.includes(id));
  }

  async function confirm() {
    if (mode === 'some' && !chosen.length) {
      toast.error(t('kundenportal.bausteine.team.noneChosen'));
      return;
    }
    busy = true;
    try {
      const order = questions.map((q) => q.id).filter((id) => chosen.includes(id));
      const saved = await saveRelease(assetId, mode === 'all' ? null : order);
      release = saved.release;
      forgetReleaseState(assetId);
      open = false;
      toast.success(saved.mailed ? t('kundenportal.bausteine.team.releasedMailed', { count: saved.mailed }) : t('kundenportal.bausteine.team.released'));
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      busy = false;
    }
  }

  async function end() {
    const ok = await confirmAction({
      title: t('kundenportal.bausteine.team.endTitle'),
      description: t('kundenportal.bausteine.team.endText'),
      confirmLabel: t('kundenportal.bausteine.team.end'),
      destructive: true
    });
    if (!ok) return;
    try {
      await endRelease(assetId);
      forgetReleaseState(assetId);
      release = null;
      open = false;
      toast.success(t('kundenportal.bausteine.team.ended'));
    } catch (e) {
      toast.error((e as Error).message);
    }
  }

  const day = (iso: string | null) => (iso ? new Date(iso).toLocaleDateString(language.locale) : '');
  function sectionLabel(section: Section, index: number): string {
    return section.label.trim() || (sections.length === 1 ? t('kundenportal.bausteine.team.unnamed') : t('kundenportal.bausteine.section.unnamed', { n: index + 1 }));
  }
</script>

{#if loaded}
  <div class="flex basis-full flex-wrap items-center gap-x-2 gap-y-1 pt-1">
    {#if release}
      <span class="flex min-w-0 items-center gap-1.5">
        <span class="size-2 shrink-0 rounded-full {release.state === 'waiting' ? 'bg-warning' : 'bg-success'}" aria-hidden="true"></span>
        {release.state === 'waiting' ? t('kundenportal.bausteine.team.waiting') : t('kundenportal.bausteine.team.sent', { date: day(release.sent_at) })}
      </span>
      <Button variant="ghost" size="sm" class="h-7 px-2" onclick={start}>
        {release.state === 'sent' ? t('kundenportal.bausteine.team.again') : t('kundenportal.bausteine.team.change')}
      </Button>
    {:else if questions.length}
      <Button variant="outline" size="sm" onclick={start}><Share2 />{t('kundenportal.bausteine.team.release')}</Button>
      <InfoHint text={t('kundenportal.bausteine.team.hint')} />
    {/if}
  </div>
{/if}

<Dialog.Root bind:open>
  <Dialog.Content class="max-h-[92dvh] overflow-y-auto sm:max-w-lg">
    <Dialog.Header>
      <Dialog.Title class="flex items-center gap-1">{t('kundenportal.bausteine.team.dialogTitle')}<InfoHint text={t('kundenportal.bausteine.team.hint')} /></Dialog.Title>
    </Dialog.Header>
    <div class="space-y-4">
      <RadioGroup value={mode} onValueChange={(value) => (mode = value === 'some' ? 'some' : 'all')} class="gap-2">
        <div class="flex items-center gap-2">
          <RadioGroupItem value="all" id="kp-bs-all" />
          <Label for="kp-bs-all">{t('kundenportal.bausteine.team.all')}</Label>
          <InfoHint text={t('kundenportal.bausteine.team.allHint')} />
        </div>
        <div class="flex items-center gap-2">
          <RadioGroupItem value="some" id="kp-bs-some" />
          <Label for="kp-bs-some">{t('kundenportal.bausteine.team.some')}</Label>
        </div>
      </RadioGroup>
      {#if mode === 'some'}
        <div class="space-y-3 rounded-md border bg-muted/40 p-3">
          {#each sections as section, index (section.id)}
            {@const own = questionsIn(questions, section.id)}
            {#if own.length}
              <div class="space-y-1.5">
                <label class="flex items-center gap-2 text-sm font-medium">
                  <Checkbox
                    checked={own.every((q) => chosen.includes(q.id))}
                    indeterminate={own.some((q) => chosen.includes(q.id)) && !own.every((q) => chosen.includes(q.id))}
                    onCheckedChange={(on) => toggle(own.map((q) => q.id), on === true)}
                  />
                  <span class="min-w-0 truncate">{sectionLabel(section, index)}</span>
                </label>
                {#each own as question (question.id)}
                  <label class="flex items-center gap-2 pl-6 text-sm">
                    <Checkbox checked={chosen.includes(question.id)} onCheckedChange={(on) => toggle([question.id], on === true)} />
                    <span class="min-w-0 truncate">{question.label}</span>
                  </label>
                {/each}
              </div>
            {/if}
          {/each}
        </div>
      {/if}
    </div>
    <Dialog.Footer class="gap-2">
      {#if release}
        <Button variant="ghost" class="text-destructive sm:mr-auto" onclick={end} disabled={busy}>{t('kundenportal.bausteine.team.end')}</Button>
      {/if}
      <Button onclick={confirm} disabled={busy}>{t('kundenportal.bausteine.team.confirm')}</Button>
    </Dialog.Footer>
  </Dialog.Content>
</Dialog.Root>
