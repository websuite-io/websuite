<script lang="ts">
  import { onMount } from 'svelte';
  import { requireUser } from '#core/auth/auth.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { toast } from 'svelte-sonner';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { Search } from '@lucide/svelte';
  import { contactPhone, loadPage, OPEN_STATUSES, PhoneLink, StatusBadge, type Organization } from '#modules/crm/public/index.ts';

  /**
   * Die Liste fürs Handy: schmal, mit Suche und einem großen Knopf zum Wählen. Nur
   * Organisationen, bei denen noch telefoniert wird (offene Status, „Leads“) - am längsten
   * nicht angerufen zuerst. Seit CRM 0.7 die Organisationen statt der Leads.
   *
   * Am echten Handy prüfbar erst mit dem Server (Core 1.1): ohne HTTPS ist die
   * App von dort nicht erreichbar. Der `tel:`-Link selbst braucht kein HTTPS.
   */

  let rows = $state<Organization[]>([]);
  let loading = $state(true);
  let q = $state('');

  onMount(async () => {
    if (!(await requireUser())) return;
    await load();
  });

  async function load() {
    loading = true;
    try {
      // Offene Status, am längsten nicht angerufen zuerst - nie angerufene ganz vorn.
      const config = {
        filters: [{ kind: 'choice' as const, key: 'status', label: '', column: 'status', options: OPEN_STATUSES.map((value) => ({ value, label: value })) }],
        sortable: ['last_contacted_at'],
        defaultSort: { column: 'last_contacted_at', ascending: true },
        pageSize: 50
      };
      const state = { q, filters: { status: [...OPEN_STATUSES] }, sort: config.defaultSort, page: 0 };
      rows = (await loadPage<Organization>('crm_organizations', state, config)).rows;
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      loading = false;
    }
  }

  let timer: ReturnType<typeof setTimeout>;
  function onSearch() {
    clearTimeout(timer);
    timer = setTimeout(load, 300);
  }

  function ago(iso: string | null) {
    if (!iso) return t('crm.handy.neverCalled');
    const days = Math.floor((Date.now() - new Date(iso).getTime()) / 86_400_000);
    if (days === 0) return t('crm.handy.calledToday');
    return t(days === 1 ? 'crm.handy.calledAgo.one' : 'crm.handy.calledAgo.other', { days });
  }
</script>

<div class="safe-area-x safe-area-bottom mx-auto w-full max-w-md space-y-3 px-3 py-4">
  <h1 class="text-xl font-semibold">{t('crm.handy.title')}</h1>
  <div class="relative">
    <Search size={18} class="pointer-events-none absolute left-3 top-3 text-muted-foreground" />
    <Input class="h-11 pl-10 text-base" placeholder={t('crm.handy.search')} bind:value={q} oninput={onSearch} />
  </div>
  {#if loading && rows.length === 0}
    {#each [1, 2, 3] as i (i)}<Skeleton class="h-28 w-full" />{/each}
  {:else if rows.length === 0}
    <p class="py-8 text-center text-muted-foreground">{t('crm.handy.empty')}</p>
  {:else}
    <ul class="space-y-3">
      {#each rows as org (org.id)}
        <li class="space-y-2 rounded-xl border bg-card p-4">
          <div class="flex items-start justify-between gap-2">
            <div class="min-w-0">
              <a href="/crm/organisation/{org.id}" class="text-base font-semibold">{org.name}</a>
              <p class="text-sm">{[org.contact_first_name, org.contact_last_name].filter(Boolean).join(' ')}</p>
            </div>
            <StatusBadge status={org.status} />
          </div>
          <p class="text-xs text-muted-foreground">{[org.city, ago(org.last_contacted_at)].filter(Boolean).join(' · ')}</p>
          <PhoneLink phone={contactPhone(org)} big />
        </li>
      {/each}
    </ul>
  {/if}
</div>
