<script lang="ts">
  import { onMount } from 'svelte';
  import { requireUser } from '#core/auth/auth.ts';
  import PageShell from '#core/shell/PageShell.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import * as InputGroup from '#core/design/ui/input-group/index.ts';
  import { ToggleGroup, type ToggleOption } from '#core/design/ui/toggle-group/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { Plus, Search } from '@lucide/svelte';
  import NewRequestSheet from '../components/NewRequestSheet.svelte';
  import TicketList from '../components/TicketList.svelte';
  import UnreadBadge from '../components/UnreadBadge.svelte';
  import * as Select from '#core/design/ui/select/index.ts';
  import { loadTicketPage } from '../lib/api';
  import { canWrite } from '../lib/access.svelte';
  import type { PortalProjectFilter, PortalTicket } from '../types';

  /** Alle Anliegen der eigenen Organisation, offene zuerst - die Übersicht zeigt nur die ersten. */

  let tickets = $state<PortalTicket[]>([]);
  let loading = $state(true);
  let failed = $state('');
  let creating = $state(false);
  /** Nur lesen (Kundenansicht des Teams oder Zugang „nur lesen“, 0.5) - kein neues Anliegen. */
  const preview = $derived(!canWrite());
  const unread = $derived(tickets.filter((ticket) => ticket.unread).length);

  /** Suche und Stand (Kunden-Portal 1.0) - gesucht wird am Server, auch im öffentlichen Verlauf. */
  let query = $state('');
  let stand = $state<'' | 'open' | 'done'>('');
  /** Projekt (0.6) - zur Wahl nur, was der Zugang sieht; mit nur einem Projekt kein Filter. */
  const ALL = '*';
  let project = $state(ALL);
  let projects = $state<PortalProjectFilter[]>([]);
  const projectLabel = $derived(
    project === ALL ? t('kundenportal.search.allProjects') : (projects.find((p) => p.id === project)?.name ?? t('kundenportal.search.allProjects'))
  );
  /** Gesucht oder gefiltert - dann sagt die leere Liste „nichts gefunden“ statt „noch keine Anliegen“. */
  const filtered = $derived(Boolean(query.trim() || stand || project !== ALL));
  const states: ToggleOption<'' | 'open' | 'done'>[] = [
    { value: '', label: t('kundenportal.search.all') },
    { value: 'open', label: t('kundenportal.search.open') },
    { value: 'done', label: t('kundenportal.search.done') }
  ];
  let ready = false;
  let timer: ReturnType<typeof setTimeout> | undefined;
  let request = 0;

  async function load() {
    const mine = ++request;
    try {
      const found = await loadTicketPage(query, stand, project === ALL ? '' : project);
      if (mine === request) {
        tickets = found.tickets;
        projects = found.projects;
        failed = '';
      }
    } catch (e) {
      if (mine === request) failed = (e as Error).message;
    } finally {
      if (mine === request) loading = false;
    }
  }

  onMount(async () => {
    if (!(await requireUser())) return;
    await load();
    ready = true;
  });

  $effect(() => {
    void query;
    void stand;
    void project;
    if (!ready) return;
    clearTimeout(timer);
    timer = setTimeout(load, 250);
  });
</script>

<PageShell>
  <div class="space-y-8">
    <div class="flex flex-wrap items-center justify-between gap-3">
      <h1 class="flex items-center gap-2 text-2xl font-bold tracking-tight">{t('kundenportal.portal.requests')} <UnreadBadge count={unread} /></h1>
      {#if !preview}<Button onclick={() => (creating = true)}><Plus size={16} class="mr-1" />{t('kundenportal.portal.new')}</Button>{/if}
    </div>
    <div class="flex flex-col gap-2 sm:flex-row sm:items-center">
      <InputGroup.Root class="sm:max-w-sm">
        <InputGroup.Addon><Search aria-hidden="true" /></InputGroup.Addon>
        <InputGroup.Input
          type="search"
          bind:value={query}
          placeholder={t('kundenportal.search.placeholder')}
          aria-label={t('kundenportal.search.label')}
          enterkeyhint="search"
        />
      </InputGroup.Root>
      <ToggleGroup label={t('kundenportal.search.state')} options={states} value={stand} onchange={(value) => (stand = value)} />
      {#if projects.length > 1}
        <Select.Root type="single" value={project} onValueChange={(value) => (project = value || ALL)}>
          <Select.Trigger class="w-full sm:w-56" aria-label={t('kundenportal.search.project')}>{projectLabel}</Select.Trigger>
          <Select.Content>
            <Select.Item value={ALL}>{t('kundenportal.search.allProjects')}</Select.Item>
            {#each projects as choice (choice.id)}
              <Select.Item value={choice.id}>{choice.name}</Select.Item>
            {/each}
          </Select.Content>
        </Select.Root>
      {/if}
    </div>
    {#if loading}
      <div class="space-y-2"><Skeleton class="h-16 w-full" /><Skeleton class="h-16 w-full" /></div>
    {:else if failed}
      <p class="text-sm text-destructive">{t('kundenportal.portal.notLoaded', { error: failed })}</p>
    {:else if filtered && tickets.length === 0}
      <div class="rounded-lg border border-dashed bg-card p-4 text-sm text-muted-foreground sm:p-5" role="status">{t('kundenportal.search.none')}</div>
    {:else}
      <TicketList {tickets} />
    {/if}
  </div>
</PageShell>

{#if !preview}<NewRequestSheet bind:open={creating} />{/if}
