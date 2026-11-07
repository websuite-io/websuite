<script lang="ts">
  import { formatNumber } from '#core/design/numbers.ts';
  import * as Sheet from '#core/design/ui/sheet/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { Textarea } from '#core/design/ui/textarea/index.ts';
  import { currentUser } from '#core/auth/auth.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { toast } from 'svelte-sonner';
  import { personName } from '../lib/chronicle';
  import { dueIn, fromLocalInput, saveFollowUp, toLocalInput } from '../lib/cleanData';
  import type { Contact, FollowUp, TeamMember } from '../types';

  /** Eine Wiedervorlage anlegen oder ändern (CRM 0.8) - „am … wieder anrufen“. */
  let {
    open = $bindable(),
    organizationId,
    contacts = [],
    team = new Map(),
    followUp = null,
    onsaved
  }: {
    open: boolean;
    organizationId: string;
    contacts?: Contact[];
    team?: Map<number, TeamMember>;
    followUp?: FollowUp | null;
    onsaved?: (row: FollowUp) => void;
  } = $props();

  let title = $state('');
  let kind = $state<FollowUp['kind']>('call');
  let due = $state('');
  let assigned = $state('');
  let contactId = $state('');
  let notes = $state('');
  let saving = $state(false);

  $effect(() => {
    if (!open) return;
    title = followUp?.title ?? '';
    kind = followUp?.kind ?? 'call';
    due = followUp ? toLocalInput(followUp.due_at) : dueIn(1);
    assigned = followUp?.assigned_to_id != null ? String(followUp.assigned_to_id) : String($currentUser?.id ?? '');
    contactId = followUp?.contact_id ?? '';
    notes = followUp?.notes ?? '';
  });

  const selectClass = 'h-9 w-full rounded-md border border-input bg-background px-3 text-sm';
  const contactName = (c: Contact) => [c.first_name, c.last_name].filter(Boolean).join(' ') || formatNumber(c.display_id);

  async function submit(event: SubmitEvent) {
    event.preventDefault();
    if (!title.trim() || !due) return;
    saving = true;
    try {
      const row = await saveFollowUp(
        {
          organization_id: organizationId,
          title: title.trim(),
          kind,
          due_at: fromLocalInput(due),
          assigned_to_id: assigned ? Number(assigned) : null,
          contact_id: contactId || null,
          notes: notes.trim()
        },
        followUp?.id
      );
      toast.success(t('crm.followups.saved'));
      open = false;
      onsaved?.(row);
    } catch (e) {
      toast.error(t('crm.common.notChanged', { error: (e as Error).message }));
    } finally {
      saving = false;
    }
  }
</script>

<Sheet.Root bind:open>
  <Sheet.Content side="right" class="w-full overflow-y-auto sm:max-w-md">
    <Sheet.Header>
      <Sheet.Title>{followUp ? t('crm.followups.edit') : t('crm.followups.new')}</Sheet.Title>
    </Sheet.Header>
    <form class="space-y-4 px-4 pb-6" onsubmit={submit}>
      <div class="space-y-1.5">
        <Label for="fu-title">{t('crm.followups.field.title')}</Label>
        <Input id="fu-title" bind:value={title} maxlength={200} placeholder={t('crm.followups.field.titlePlaceholder')} required />
      </div>
      <div class="grid grid-cols-2 gap-4">
        <div class="space-y-1.5">
          <Label for="fu-kind">{t('crm.followups.field.kind')}</Label>
          <select id="fu-kind" class={selectClass} bind:value={kind}>
            <option value="call">{t('crm.followups.kind.call')}</option>
            <option value="email">{t('crm.followups.kind.email')}</option>
            <option value="task">{t('crm.followups.kind.task')}</option>
          </select>
        </div>
        <div class="space-y-1.5">
          <Label for="fu-assigned">{t('crm.field.assignedTo')}</Label>
          <select id="fu-assigned" class={selectClass} bind:value={assigned}>
            <option value="">{t('crm.form.nobody')}</option>
            {#each [...team.values()] as member (member.id)}<option value={String(member.id)}>{personName(member, t)}</option>{/each}
          </select>
        </div>
      </div>
      <div class="space-y-1.5">
        <Label for="fu-due">{t('crm.followups.field.due')}</Label>
        <Input id="fu-due" type="datetime-local" bind:value={due} required />
        <div class="flex flex-wrap gap-2">
          {#each [[1, 'tomorrow'], [3, 'threeDays'], [7, 'week'], [14, 'twoWeeks']] as const as [days, key] (key)}
            <Button type="button" size="sm" variant="outline" onclick={() => (due = dueIn(days))}>{t(`crm.followups.in.${key}`)}</Button>
          {/each}
        </div>
      </div>
      {#if contacts.length}
        <div class="space-y-1.5">
          <Label for="fu-contact">{t('crm.field.contact')}</Label>
          <select id="fu-contact" class={selectClass} bind:value={contactId}>
            <option value="">{t('crm.form.noContact')}</option>
            {#each contacts as c (c.id)}<option value={c.id}>{contactName(c)}</option>{/each}
          </select>
        </div>
      {/if}
      <div class="space-y-1.5">
        <Label for="fu-notes">{t('crm.field.notes')}</Label>
        <Textarea id="fu-notes" rows={3} bind:value={notes} />
      </div>
      <div class="flex gap-2">
        <Button type="submit" disabled={saving || !title.trim() || !due}>{saving ? t('crm.common.saving') : t('common.save')}</Button>
        <Button type="button" variant="ghost" onclick={() => (open = false)}>{t('common.cancel')}</Button>
      </div>
    </form>
  </Sheet.Content>
</Sheet.Root>
