<script lang="ts">
  import * as Attachment from '#core/design/ui/attachment/index.ts';
  import { Checkbox } from '#core/design/ui/checkbox/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import { t, language } from '#core/i18n/i18n.svelte.ts';
  import { CalendarClock, Mail, Pencil, Phone, SquareCheck, Trash2 } from '@lucide/svelte';
  import { bucketOf } from '../lib/cleanData';
  import { personName } from '../lib/chronicle';
  import type { FollowUp, TeamMember } from '../types';

  /** Eine Wiedervorlage als Zeile (`ui/attachment`): erledigen, Fälligkeit, Organisation, bearbeiten. */
  let {
    item,
    team = new Map(),
    showOrganization = false,
    ontoggle,
    onedit,
    ondelete
  }: {
    item: FollowUp;
    team?: Map<number, TeamMember>;
    showOrganization?: boolean;
    ontoggle: (item: FollowUp, done: boolean) => void;
    onedit?: (item: FollowUp) => void;
    ondelete?: (item: FollowUp) => void;
  } = $props();

  let bucket = $derived(bucketOf(item));
  const ICONS = { call: Phone, email: Mail, task: SquareCheck };
  let Icon = $derived(ICONS[item.kind] ?? CalendarClock);

  function when(iso: string) {
    return new Date(iso).toLocaleString(language.locale, { dateStyle: 'medium', timeStyle: 'short' });
  }

  let detail = $derived(
    [
      showOrganization ? item.organization_name : '',
      [item.contact_first_name, item.contact_last_name].filter(Boolean).join(' '),
      item.assigned_to_id != null ? personName(team.get(item.assigned_to_id), t) : ''
    ]
      .filter(Boolean)
      .join(' · ')
  );
</script>

<Attachment.Root size="sm" class="w-full min-w-0">
  <div class="flex items-center pl-1">
    <Checkbox checked={!!item.done_at} onCheckedChange={(v) => ontoggle(item, !!v)} aria-label={t('crm.followups.done')} />
  </div>
  <Attachment.Media><Icon /></Attachment.Media>
  <Attachment.Content class="min-w-0 flex-1">
    <Attachment.Title class={item.done_at ? 'text-muted-foreground line-through' : ''}>
      {#if showOrganization}<a href="/crm/organisation/{item.organization_id}" class="hover:underline">{item.title}</a>{:else}{item.title}{/if}
    </Attachment.Title>
    <Attachment.Description>
      <span class={bucket === 'overdue' ? 'font-medium text-destructive' : ''}>
        {bucket === 'overdue' ? t('crm.followups.overdueSince', { when: when(item.due_at) }) : when(item.due_at)}
      </span>{#if detail}{' · '}{detail}{/if}
    </Attachment.Description>
  </Attachment.Content>
  {#if onedit || ondelete}
    <Attachment.Actions>
      {#if onedit}
        <Hint text={t('crm.common.edit')}>
          <Attachment.Action onclick={() => onedit?.(item)} aria-label={t('crm.common.edit')}><Pencil /></Attachment.Action>
        </Hint>
      {/if}
      {#if ondelete}
        <Hint text={t('common.delete')}>
          <Attachment.Action onclick={() => ondelete?.(item)} aria-label={t('common.delete')}><Trash2 /></Attachment.Action>
        </Hint>
      {/if}
    </Attachment.Actions>
  {/if}
</Attachment.Root>
