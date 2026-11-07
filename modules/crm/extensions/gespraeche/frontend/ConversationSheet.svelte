<script lang="ts">
  import { Paperclip, X } from '@lucide/svelte';
  import { toast } from 'svelte-sonner';
  import * as Sheet from '#core/design/ui/sheet/index.ts';
  import * as Attachment from '#core/design/ui/attachment/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Checkbox } from '#core/design/ui/checkbox/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { Progress } from '#core/design/ui/progress/index.ts';
  import { Textarea } from '#core/design/ui/textarea/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { db } from '#core/api/db.ts';
  import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { LEAD_STATUSES, loadTeam, type TeamMember } from '#modules/crm/public/index.ts';
  import {
    createConversation, loadOptions, loadTemplates, renderTemplate, updateConversation, uploadFiles,
    type Conversation, type Draft, type Kind, type Options, type Template
  } from './api';
  import { ACCEPT, fromLocalInput, rejected, sizeLabel, toLocalInput } from './logic';

  /**
   * Ein Gespräch anlegen oder bearbeiten - im Sheet (am Handy von unten, am Desktop daneben).
   *
   * Beim Anlegen schlägt die Art ihre Vorlage vor (die Voreinstellung der Art) und setzt sie mit
   * eingesetzten Platzhaltern in die Notizen; „Ohne Vorlage“ lässt sie leer. Hat die Art einen
   * Status (nach dem Closing „Kunde“), steht darunter ein Haken - gesetzt wird er nur mit Haken.
   * Dateien werden nach dem Speichern hochgeladen, mit Fortschritt.
   */
  interface Props {
    open: boolean;
    organizationId: string;
    /** Zum Bearbeiten - sonst wird angelegt. */
    conversation?: Conversation | null;
    onsaved: (conversation: Conversation) => void;
  }

  let { open = $bindable(), organizationId, conversation = null, onsaved }: Props = $props();

  let options = $state<Options | null>(null);
  let contacts = $state<{ id: string; first_name: string; last_name: string; role: string }[]>([]);
  let team = $state<TeamMember[]>([]);
  let orgStatus = $state('');
  let templates = $state<Template[]>([]);
  let templateId = $state('');
  /** Der Text, den die Vorlage zuletzt einsetzte - weicht `notes` davon ab, hat jemand geschrieben. */
  let applied = '';

  let draft = $state<Draft>(empty());
  let when = $state('');
  let files = $state<File[]>([]);
  let saving = $state(false);
  let progress = $state<number | null>(null);
  let input = $state<HTMLInputElement | null>(null);

  function empty(): Draft {
    return { kind: '', occurred_at: '', duration_minutes: null, location: '', link: '', notes: '', outcome: '',
             next_step: '', contact_ids: [], participant_ids: [], set_status: false };
  }

  const creating = $derived(!conversation);
  const kinds = $derived((options?.kinds ?? []).filter((k) => k.enabled || k.key === conversation?.kind));
  const kind = $derived<Kind | undefined>(options?.kinds.find((k) => k.key === draft.kind));
  const suggested = $derived(kind?.suggest_status && kind.suggest_status !== orgStatus ? kind.suggest_status : '');
  const suggestedLabel = $derived(t(LEAD_STATUSES.find((s) => s.value === suggested)?.labelKey ?? suggested));
  const personName = (m: TeamMember) => [m.first_name, m.last_name].filter(Boolean).join(' ') || m.username;

  $effect(() => {
    if (open) void prepare();
  });

  async function prepare() {
    files = [];
    progress = null;
    templateId = '';
    applied = '';
    try {
      const [found, people, rows, org] = await Promise.all([
        loadOptions(organizationId),
        loadTeam().catch(() => new Map<number, TeamMember>()),
        db.from('crm_contacts').select('*').eq('organization_id', organizationId).order('last_name'),
        db.from('crm_organizations').select('status').eq('id', organizationId).maybeSingle()
      ]);
      options = found;
      team = [...people.values()];
      contacts = (rows.data ?? []) as typeof contacts;
      orgStatus = String((org.data as { status?: string } | null)?.status ?? '');
    } catch (e) {
      toast.error((e as Error).message);
      return;
    }
    if (conversation) {
      draft = {
        kind: conversation.kind, occurred_at: conversation.occurred_at, duration_minutes: conversation.duration_minutes,
        location: conversation.location, link: conversation.link, notes: conversation.notes ?? '',
        outcome: conversation.outcome, next_step: conversation.next_step,
        contact_ids: conversation.contacts.map((c) => c.id), participant_ids: conversation.participants.map((p) => p.id),
        set_status: false
      };
      when = toLocalInput(conversation.occurred_at);
    } else {
      draft = { ...empty(), kind: kinds[0]?.key ?? '' };
      when = toLocalInput(new Date());
      await chooseKind(draft.kind);
    }
  }

  async function chooseKind(key: string) {
    draft.kind = key;
    draft.set_status = false;
    if (!creating) return;
    templates = await loadTemplates(key).catch(() => []);
    const preferred = templates.find((x) => x.kind === key && x.is_default) ?? templates.find((x) => x.kind === key);
    await chooseTemplate(preferred?.id ?? '', true);
  }

  async function chooseTemplate(id: string, quiet = false) {
    const touched = draft.notes.trim() !== '' && draft.notes !== applied;
    if (touched) {
      if (quiet) return; // Selbst Geschriebenes ersetzt kein Wechsel der Art.
      const ok = await confirmAction({
        title: t('crm.gespraeche.template.replace.title'),
        description: t('crm.gespraeche.template.replace.description'),
        confirmLabel: t('crm.gespraeche.template.replace.confirm')
      });
      if (!ok) return;
    }
    templateId = id;
    if (!id) {
      draft.notes = '';
      applied = '';
      return;
    }
    try {
      const { text } = await renderTemplate(id, { ...draft, organization_id: organizationId, occurred_at: fromLocalInput(when) });
      draft.notes = text;
      applied = text;
    } catch (e) {
      toast.error((e as Error).message);
    }
  }

  function toggle<T>(list: T[], value: T): T[] {
    return list.includes(value) ? list.filter((v) => v !== value) : [...list, value];
  }

  function picked(event: Event) {
    const chosen = Array.from((event.currentTarget as HTMLInputElement).files ?? []);
    const bad = rejected(chosen, options?.max_mb ?? 500);
    for (const { file, reason } of bad) {
      toast.error(t(`crm.gespraeche.files.rejected.${reason}`, { name: file.name, mb: options?.max_mb ?? 500 }));
    }
    files = [...files, ...chosen.filter((f) => !bad.some((b) => b.file === f))];
    if (input) input.value = '';
  }

  async function submit(event: SubmitEvent) {
    event.preventDefault();
    if (!draft.kind || saving) return;
    saving = true;
    try {
      const body: Draft = { ...draft, occurred_at: fromLocalInput(when), set_status: Boolean(suggested && draft.set_status) };
      let saved = conversation
        ? await updateConversation(conversation.id, body)
        : await createConversation({ ...body, organization_id: organizationId });
      if (files.length) {
        progress = 0;
        try {
          await uploadFiles(saved.id, files, (share) => (progress = share));
        } catch (e) {
          const message = (e as Error).message;
          toast.error(t('crm.gespraeche.files.uploadFailed', { error: message === 'network' ? t('crm.gespraeche.offline') : message }));
        }
      }
      if (saved.status_set) {
        toast.success(t('crm.gespraeche.statusSet', { status: t(LEAD_STATUSES.find((s) => s.value === saved.status_set)?.labelKey ?? saved.status_set) }));
      } else {
        toast.success(t(conversation ? 'crm.gespraeche.saved' : 'crm.gespraeche.created'));
      }
      open = false;
      onsaved(saved);
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      saving = false;
      progress = null;
    }
  }

  const selectClass = 'h-9 w-full rounded-md border border-input bg-background px-2 text-sm';
</script>

<Sheet.Root bind:open>
  <Sheet.Content side="right" class="w-full overflow-y-auto sm:max-w-lg">
    <Sheet.Header>
      <Sheet.Title>{t(creating ? 'crm.gespraeche.create' : 'crm.gespraeche.edit')}</Sheet.Title>
    </Sheet.Header>
    <form class="space-y-4 px-4 pb-6" onsubmit={submit}>
      <div class="grid gap-4 sm:grid-cols-2">
        <div class="space-y-1.5">
          <Label for="g-kind">{t('crm.gespraeche.field.kind')}</Label>
          <select id="g-kind" class={selectClass} value={draft.kind} onchange={(e) => void chooseKind(e.currentTarget.value)}>
            {#each kinds as k (k.key)}<option value={k.key}>{k.label}</option>{/each}
          </select>
        </div>
        {#if creating}
          <div class="space-y-1.5">
            <Label for="g-template" class="flex h-3.5 items-center gap-1">{t('crm.gespraeche.field.template')}<InfoHint text={t('crm.gespraeche.template.hint')} /></Label>
            <select id="g-template" class={selectClass} value={templateId} onchange={(e) => void chooseTemplate(e.currentTarget.value)}>
              <option value="">{t('crm.gespraeche.template.none')}</option>
              {#each templates as x (x.id)}<option value={x.id}>{x.name}</option>{/each}
            </select>
          </div>
        {/if}
        <div class="space-y-1.5">
          <Label for="g-when">{t('crm.gespraeche.field.when')}</Label>
          <Input id="g-when" type="datetime-local" bind:value={when} required />
        </div>
        <div class="space-y-1.5">
          <Label for="g-duration">{t('crm.gespraeche.field.duration')}</Label>
          <Input id="g-duration" type="number" min="0" max="1440" inputmode="numeric" bind:value={draft.duration_minutes} />
        </div>
        <div class="space-y-1.5">
          <Label for="g-location">{t('crm.gespraeche.field.location')}</Label>
          <Input id="g-location" bind:value={draft.location} />
        </div>
        <div class="space-y-1.5">
          <Label for="g-link">{t('crm.gespraeche.field.link')}</Label>
          <Input id="g-link" type="url" placeholder="https://" bind:value={draft.link} />
        </div>
      </div>

      {#if contacts.length}
        <fieldset class="space-y-1.5">
          <legend class="text-sm font-medium">{t('crm.gespraeche.field.contacts')}</legend>
          <div class="flex flex-wrap gap-x-4 gap-y-2">
            {#each contacts as c (c.id)}
              <label class="flex items-center gap-2 text-sm">
                <Checkbox checked={draft.contact_ids.includes(c.id)} onCheckedChange={() => (draft.contact_ids = toggle(draft.contact_ids, c.id))} />
                {[c.first_name, c.last_name].filter(Boolean).join(' ') || '–'}
              </label>
            {/each}
          </div>
        </fieldset>
      {/if}
      {#if team.length}
        <fieldset class="space-y-1.5">
          <legend class="text-sm font-medium">{t('crm.gespraeche.field.participants')}</legend>
          <div class="flex flex-wrap gap-x-4 gap-y-2">
            {#each team as m (m.id)}
              <label class="flex items-center gap-2 text-sm">
                <Checkbox checked={draft.participant_ids.includes(m.id)} onCheckedChange={() => (draft.participant_ids = toggle(draft.participant_ids, m.id))} />
                {personName(m)}
              </label>
            {/each}
          </div>
        </fieldset>
      {/if}

      <div class="space-y-1.5">
        <Label for="g-notes">{t('crm.gespraeche.field.notes')}</Label>
        <Textarea id="g-notes" rows={12} class="font-mono text-sm" bind:value={draft.notes} />
      </div>
      <div class="grid gap-4 sm:grid-cols-2">
        <div class="space-y-1.5">
          <Label for="g-outcome">{t('crm.gespraeche.field.outcome')}</Label>
          <Input id="g-outcome" bind:value={draft.outcome} />
        </div>
        <div class="space-y-1.5">
          <Label for="g-next">{t('crm.gespraeche.field.nextStep')}</Label>
          <Input id="g-next" bind:value={draft.next_step} />
        </div>
      </div>

      {#if suggested}
        <label class="flex items-center gap-2 rounded-md border bg-muted/40 p-3 text-sm">
          <Checkbox bind:checked={draft.set_status as boolean} />
          {t('crm.gespraeche.suggestStatus', { status: suggestedLabel })}
        </label>
      {/if}

      <div class="space-y-2">
        <div class="flex items-center gap-2">
          <input bind:this={input} type="file" multiple accept={ACCEPT} class="hidden" onchange={picked} />
          <Button type="button" variant="outline" size="sm" onclick={() => input?.click()} disabled={saving}>
            <Paperclip size={16} class="mr-1" />{t('crm.gespraeche.files.add')}
          </Button>
          <InfoHint text={t('crm.gespraeche.files.hint', {
            mb: options?.max_mb ?? 500,
            where: options?.target?.storage === 'nextcloud' ? t('crm.gespraeche.files.toNextcloud', { path: options.target.path }) : t('crm.gespraeche.files.toServer')
          })} />
        </div>
        {#if files.length}
          <div class="flex flex-wrap gap-2">
            {#each files as file, i (file.name + i)}
              <Attachment.Root size="sm" class="max-w-full">
                <Attachment.Content>
                  <Attachment.Title class="max-w-48 truncate">{file.name}</Attachment.Title>
                  <Attachment.Description>{sizeLabel(file.size)}</Attachment.Description>
                </Attachment.Content>
                <Attachment.Actions>
                  <Hint text={t('crm.gespraeche.files.removePicked')}>
                    <Attachment.Action onclick={() => (files = files.filter((_, j) => j !== i))} aria-label={t('crm.gespraeche.files.removePicked')} disabled={saving}><X /></Attachment.Action>
                  </Hint>
                </Attachment.Actions>
              </Attachment.Root>
            {/each}
          </div>
        {/if}
        {#if progress !== null}
          <div class="space-y-1.5">
            <Progress value={Math.round(progress * 100)} max={100} />
            <p class="text-xs text-muted-foreground">{progress < 1 ? t('crm.gespraeche.files.uploading', { percent: Math.round(progress * 100) }) : t('crm.gespraeche.files.processing')}</p>
          </div>
        {/if}
      </div>

      <div class="flex gap-2">
        <Button type="submit" disabled={saving || !draft.kind}>{saving ? t('crm.common.saving') : t('common.save')}</Button>
        <Button type="button" variant="ghost" onclick={() => (open = false)} disabled={saving}>{t('common.cancel')}</Button>
      </div>
    </form>
  </Sheet.Content>
</Sheet.Root>
