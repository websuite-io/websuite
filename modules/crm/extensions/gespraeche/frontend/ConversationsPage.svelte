<script lang="ts">
  import { Search } from '@lucide/svelte';
  import { toast } from 'svelte-sonner';
  import { onMount } from 'svelte';
  import { page } from '$app/state';
  import { requireUser } from '#core/auth/auth.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import PageShell from '#core/shell/PageShell.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { loadTeam, type TeamMember } from '#modules/crm/public/index.ts';
  import ConversationList from './ConversationList.svelte';
  import { loadConversations, loadOptions, type Conversation, type Kind } from './api';
  import { rangeStart } from './logic';

  /**
   * Alle Gespräche, die das Konto sieht: Filter nach Art, Zeitraum und Teammitglied, Suche in
   * Notizen und Transkripten (der Treffer steht unter dem Gespräch). `?organisation=` grenzt auf eine
   * Organisation ein (von „Alle anzeigen“ an der Organisation).
   */
  const PAGE = 50;
  let kinds = $state<Kind[]>([]);
  let team = $state<TeamMember[]>([]);
  let items = $state<Conversation[]>([]);
  let total = $state(0);
  let loading = $state(true);

  let kind = $state('');
  let days = $state<number | null>(null);
  let person = $state('');
  let q = $state('');
  let limit = $state(PAGE);
  const organization = $derived(page.url.searchParams.get('organisation') ?? '');

  onMount(async () => {
    if (!(await requireUser())) return;
    kinds = (await loadOptions().catch(() => null))?.kinds ?? [];
    team = [...(await loadTeam().catch(() => new Map<number, TeamMember>())).values()];
  });

  let timer: ReturnType<typeof setTimeout> | undefined;
  $effect(() => {
    const filter = { organization_id: organization, kind, from: rangeStart(days), participant: person, q: q.trim(), limit };
    clearTimeout(timer);
    timer = setTimeout(() => void load(filter), q ? 250 : 0);
    return () => clearTimeout(timer);
  });

  async function load(filter: Parameters<typeof loadConversations>[0]) {
    loading = true;
    try {
      ({ items, total } = await loadConversations(filter));
    } catch (e) {
      toast.error(t('crm.gespraeche.notLoaded', { error: (e as Error).message }));
    } finally {
      loading = false;
    }
  }

  const personName = (m: TeamMember) => [m.first_name, m.last_name].filter(Boolean).join(' ') || m.username;
  const selectClass = 'h-9 rounded-md border border-input bg-background px-2 text-sm';
  const RANGES = [7, 30, 90, 365];
</script>

<PageShell>
  <div class="space-y-8">
    <h1 class="text-2xl font-bold tracking-tight">{t('crm.gespraeche.all')}</h1>

    <div class="space-y-4 rounded-lg border bg-card p-4 sm:p-5">
      <div class="flex flex-col gap-2 sm:flex-row sm:flex-wrap sm:items-center">
        <div class="relative sm:min-w-64 sm:flex-1">
          <Search size={14} class="pointer-events-none absolute top-1/2 left-2.5 -translate-y-1/2 text-muted-foreground" />
          <Input class="pl-8" placeholder={t('crm.gespraeche.search')} aria-label={t('crm.gespraeche.search')} bind:value={q} />
        </div>
        <select class={selectClass} bind:value={kind} aria-label={t('crm.gespraeche.field.kind')}>
          <option value="">{t('crm.gespraeche.filter.allKinds')}</option>
          {#each kinds as k (k.key)}<option value={k.key}>{k.label}</option>{/each}
        </select>
        <select class={selectClass} bind:value={days} aria-label={t('crm.gespraeche.filter.range')}>
          <option value={null}>{t('crm.gespraeche.filter.anyTime')}</option>
          {#each RANGES as d (d)}<option value={d}>{t('crm.gespraeche.filter.days', { count: d })}</option>{/each}
        </select>
        <select class={selectClass} bind:value={person} aria-label={t('crm.gespraeche.filter.person')}>
          <option value="">{t('crm.gespraeche.filter.everyone')}</option>
          {#each team as m (m.id)}<option value={String(m.id)}>{personName(m)}</option>{/each}
        </select>
      </div>

      {#if loading && !items.length}
        <Skeleton class="h-24 w-full" />
      {:else if !items.length}
        <p class="text-sm text-muted-foreground">{t(q || kind || days || person ? 'crm.gespraeche.noneFound' : 'crm.gespraeche.noneYet')}</p>
      {:else}
        <p class="text-xs text-muted-foreground">{t('crm.gespraeche.count', { count: total })}</p>
        <ConversationList {items} showOrganization={!organization} query={q.trim()} />
        {#if total > items.length && limit < 200}
          <Button variant="outline" onclick={() => (limit += PAGE)}>{t('crm.gespraeche.more')}</Button>
        {/if}
      {/if}
    </div>
  </div>
</PageShell>
