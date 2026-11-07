<script lang="ts">
  import { onMount } from 'svelte';
  import { get } from 'svelte/store';
  import { toast } from 'svelte-sonner';
  import { currentUser, requireUser } from '#core/auth/auth.ts';
  import PageShell from '#core/shell/PageShell.svelte';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { ToggleGroup } from '#core/design/ui/toggle-group/index.ts';
  import { CheckCheck, User, Users } from '@lucide/svelte';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import FollowUpItem from '../components/FollowUpItem.svelte';
  import FollowUpSheet from '../components/FollowUpSheet.svelte';
  import { loadTeam } from '../lib/api';
  import { bucketOf, loadFollowUps, setFollowUpDone, type FollowUpBucket } from '../lib/cleanData';
  import type { FollowUp, TeamMember } from '../types';

  /**
   * „Meine Wiedervorlagen“ (CRM 0.8): überfällig, heute, später - nach der Zeitzone des Browsers.
   * Umschalten auf alle des Teams und auf zuletzt erledigte. Angelegt wird an der Organisation.
   */
  let items = $state<FollowUp[]>([]);
  let team = $state<Map<number, TeamMember>>(new Map());
  let loading = $state(true);
  let scope = $state<'mine' | 'all' | 'done'>('mine');
  let editing = $state(false);
  let current = $state<FollowUp | null>(null);

  onMount(async () => {
    if (!(await requireUser())) return;
    team = await loadTeam().catch(() => new Map());
    await load();
  });

  async function load() {
    loading = true;
    try {
      const me = Number(get(currentUser)?.id);
      if (scope === 'done') {
        const rows = await loadFollowUps({ assignedTo: me, limit: 500 });
        items = rows.filter((r) => r.done_at).sort((a, b) => (b.done_at ?? '').localeCompare(a.done_at ?? '')).slice(0, 50);
      } else {
        items = await loadFollowUps({ open: true, ...(scope === 'mine' ? { assignedTo: me } : {}) });
      }
    } catch (e) {
      toast.error(t('crm.common.notLoaded', { error: (e as Error).message }));
    } finally {
      loading = false;
    }
  }

  const BUCKETS: FollowUpBucket[] = ['overdue', 'today', 'later', 'done'];
  let groups = $derived(
    BUCKETS.map((bucket) => ({ bucket, items: items.filter((item) => bucketOf(item) === bucket) })).filter((g) => g.items.length)
  );

  async function toggle(item: FollowUp, done: boolean) {
    try {
      await setFollowUpDone(item.id, done);
      toast.success(t(done ? 'crm.followups.markedDone' : 'crm.followups.reopened'));
      await load();
    } catch (e) {
      toast.error(t('crm.common.notChanged', { error: (e as Error).message }));
    }
  }
</script>

<PageShell>
  <div class="space-y-8">
    <div class="flex flex-wrap items-end justify-between gap-2">
      <div class="space-y-1">
        <h1 class="flex items-center gap-1 text-2xl font-bold tracking-tight">{t('crm.followups.page')}<InfoHint text={t('crm.followups.hint')} /></h1>
        {#if !loading}<p class="text-sm text-muted-foreground">{t('crm.followups.count', { count: items.length })}</p>{/if}
      </div>
      <ToggleGroup
        label={t('crm.followups.page')}
        value={scope}
        onchange={(v) => { scope = v; void load(); }}
        options={[
          { value: 'mine', label: t('crm.followups.scope.mine'), icon: User },
          { value: 'all', label: t('crm.followups.scope.all'), icon: Users },
          { value: 'done', label: t('crm.followups.scope.done'), icon: CheckCheck }
        ]}
      />
    </div>

    {#if loading}
      <div class="space-y-2"><Skeleton class="h-14 w-full" /><Skeleton class="h-14 w-full" /></div>
    {:else if !groups.length}
      <div class="rounded-lg border border-dashed bg-card p-4 text-sm text-muted-foreground sm:p-5">{t('crm.followups.none')}</div>
    {:else}
      {#each groups as group (group.bucket)}
        <section class="space-y-4">
          <h2 class="text-lg font-semibold tracking-tight {group.bucket === 'overdue' ? 'text-destructive' : ''}">
            {t(`crm.followups.bucket.${group.bucket}`)} <span class="text-sm font-normal text-muted-foreground tabular-nums">{group.items.length}</span>
          </h2>
          <div class="space-y-2">
            {#each group.items as item (item.id)}
              <FollowUpItem {item} {team} showOrganization ontoggle={toggle} onedit={(i) => { current = i; editing = true; }} />
            {/each}
          </div>
        </section>
      {/each}
    {/if}
  </div>
</PageShell>

{#if current}
  <FollowUpSheet bind:open={editing} organizationId={current.organization_id} {team} followUp={current} onsaved={() => void load()} />
{/if}
