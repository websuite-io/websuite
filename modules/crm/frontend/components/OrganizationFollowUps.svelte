<script lang="ts">
  import { toast } from 'svelte-sonner';
  import { Button } from '#core/design/ui/button/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { Plus } from '@lucide/svelte';
  import FollowUpItem from './FollowUpItem.svelte';
  import FollowUpSheet from './FollowUpSheet.svelte';
  import { deleteFollowUp, loadFollowUps, setFollowUpDone } from '../lib/cleanData';
  import type { Contact, FollowUp, TeamMember } from '../types';

  /** Die offenen Wiedervorlagen einer Organisation (CRM 0.8) - erledigt steht danach in der Chronik. */
  let {
    organizationId,
    contacts = [],
    team = new Map(),
    onchanged
  }: { organizationId: string; contacts?: Contact[]; team?: Map<number, TeamMember>; onchanged?: () => void } = $props();

  let items = $state<FollowUp[]>([]);
  let editing = $state(false);
  let current = $state<FollowUp | null>(null);

  $effect(() => {
    if (organizationId) void load();
  });

  async function load() {
    try {
      items = await loadFollowUps({ organizationId, open: true });
    } catch (e) {
      toast.error(t('crm.common.notLoaded', { error: (e as Error).message }));
    }
  }

  async function toggle(item: FollowUp, done: boolean) {
    try {
      await setFollowUpDone(item.id, done);
      toast.success(t(done ? 'crm.followups.markedDone' : 'crm.followups.reopened'));
      await load();
      onchanged?.();
    } catch (e) {
      toast.error(t('crm.common.notChanged', { error: (e as Error).message }));
    }
  }

  async function remove(item: FollowUp) {
    const ok = await confirmAction({
      title: t('crm.followups.delete.title'),
      description: t('crm.followups.delete.description', { title: item.title }),
      confirmLabel: t('common.delete'),
      destructive: true
    });
    if (!ok) return;
    await deleteFollowUp(item.id).catch((e) => toast.error(t('crm.common.notChanged', { error: (e as Error).message })));
    await load();
  }

  function open(item: FollowUp | null) {
    current = item;
    editing = true;
  }
</script>

<div class="space-y-4 rounded-lg border bg-card p-4 sm:p-5">
  <div class="flex items-center justify-between gap-2">
    <h3 class="text-sm font-medium">{t('crm.followups.title')}</h3>
    <Hint text={t('crm.followups.new')}>
      <Button size="icon" variant="ghost" onclick={() => open(null)} aria-label={t('crm.followups.new')}><Plus size={16} /></Button>
    </Hint>
  </div>
  {#if items.length}
    <div class="space-y-2">
      {#each items as item (item.id)}
        <FollowUpItem {item} {team} ontoggle={toggle} onedit={(i) => open(i)} ondelete={remove} />
      {/each}
    </div>
  {:else}
    <p class="text-sm text-muted-foreground">{t('crm.followups.noneHere')}</p>
  {/if}
</div>

<FollowUpSheet bind:open={editing} {organizationId} {contacts} {team} followUp={current} onsaved={() => void load()} />
