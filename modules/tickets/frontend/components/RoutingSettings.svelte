<script lang="ts">
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { Plus, Trash2 } from '@lucide/svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { Switch } from '#core/design/ui/switch/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import InfoHint from '#core/design/InfoHint.svelte';
  import SettingsSection from '#core/platform/SettingsSection.svelte';
  import CompanyScope from '#core/shell/CompanyScope.svelte';
  import { companies } from '#core/shell/companies.svelte.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { loadRoutingSettings, loadTeam, saveRouting, useSharedRouting, type Routing } from '../lib/api';
  import { categoryKey } from '../lib/routing';
  import { memberName } from '../lib/status';
  import type { TeamMember } from '../types';

  /**
   * Kategorien, Warteschlangen und Regeln (Ticket 0.6): je Kategorie eine Zeile mit Warteschlange und
   * Zuständigem, die ein neues Ticket dieser Kategorie bekommt. Warteschlangen sind Gruppen
   * (Einstellungen → Gruppen). Für alle oder je Unternehmen (Stufe 6).
   *
   * Ticket 0.7: ohne Zuständigen aus der Regel der Betreuer der Organisation im CRM und reihum je
   * Warteschlange (wer am längsten keines bekam, ohne Abwesende).
   */
  interface Row {
    key: string;
    label: string;
    queue: string;
    assign_to: string;
  }

  let rows = $state<Row[]>([]);
  let queuesText = $state('');
  let team = $state<Map<number, TeamMember>>(new Map());
  let loaded = $state(false);
  let busy = $state(false);
  let company = $state('');
  let own = $state(false);
  let ownCompanies = $state<string[]>([]);
  let sharedAllowed = $state(true);
  let organizationOwner = $state(false);
  let roundRobin = $state<string[]>([]);

  function show(routing: Routing & { own?: boolean; own_companies?: string[]; shared_allowed?: boolean }) {
    own = !!routing.own;
    if (routing.own_companies) ownCompanies = routing.own_companies;
    if (routing.shared_allowed !== undefined) sharedAllowed = routing.shared_allowed;
    queuesText = routing.queues.join(', ');
    organizationOwner = !!routing.assign?.organization_owner;
    roundRobin = [...(routing.assign?.round_robin ?? [])];
    rows = routing.categories.map((c) => {
      const rule = routing.rules.find((r) => r.category === c.key);
      return { key: c.key, label: c.label, queue: rule?.queue ?? '', assign_to: rule?.assign_to ? String(rule.assign_to) : '' };
    });
  }

  async function load() {
    try {
      show(await loadRoutingSettings(company));
      loaded = true;
    } catch (e) {
      toast.error((e as Error).message);
    }
  }

  onMount(() => {
    companies.ensure();
    void load();
    void loadTeam().then((m) => (team = m)).catch(() => {});
  });

  let queues = $derived(queuesText.split(',').map((q) => q.trim()).filter(Boolean));

  function add() {
    rows = [...rows, { key: '', label: '', queue: '', assign_to: '' }];
  }

  async function save() {
    busy = true;
    try {
      const taken = new Set<string>();
      const categories = rows
        .filter((r) => r.label.trim())
        .map((r) => {
          const key = r.key || categoryKey(r.label, taken);
          taken.add(key);
          r.key = key;
          return { key, label: r.label.trim() };
        });
      const rules = rows
        .filter((r) => r.key && (r.queue || r.assign_to))
        .map((r) => ({ category: r.key, queue: r.queue, assign_to: r.assign_to ? Number(r.assign_to) : null }));
      const assign = { organization_owner: organizationOwner, round_robin: roundRobin.filter((q) => queues.includes(q)) };
      show(await saveRouting(company, { categories, queues, rules, assign }));
      if (company && !ownCompanies.includes(company)) ownCompanies = [...ownCompanies, company];
      toast.success(t('tickets.saved'));
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      busy = false;
    }
  }

  async function backToShared() {
    busy = true;
    try {
      show(await useSharedRouting(company));
      ownCompanies = ownCompanies.filter((id) => id !== company);
      toast.success(t('tickets.routing.usingShared'));
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      busy = false;
    }
  }

  function setRoundRobin(queue: string, on: boolean) {
    roundRobin = on ? [...new Set([...roundRobin, queue])] : roundRobin.filter((q) => q !== queue);
  }

  const selectClass = 'h-9 w-full min-w-0 rounded-md border border-input bg-background px-2 text-sm';
</script>

<SettingsSection title={t('tickets.routing.title')} description={t('tickets.routing.description')}>
  {#if !loaded}
    <Skeleton class="h-32 w-full" />
  {:else}
    <div class="space-y-4">
      <CompanyScope bind:value={company} own={ownCompanies} shared={sharedAllowed} onchange={() => void load()} />
      <div class="space-y-1.5">
        <Label for="routing-queues" class="inline-flex items-center gap-1.5">{t('tickets.routing.queues')}<InfoHint text={t('tickets.routing.queuesHint')} /></Label>
        <Input id="routing-queues" bind:value={queuesText} placeholder="support, technik" />
      </div>
      <div class="space-y-2">
        <p class="text-sm font-medium">{t('tickets.routing.categories')}</p>
        {#if !rows.length}
          <p class="text-sm text-muted-foreground">{t('tickets.routing.none')}</p>
        {/if}
        {#each rows as row, index (index)}
          <div class="grid grid-cols-[minmax(0,1fr)_auto] gap-2 rounded-md border bg-muted/40 p-3 sm:grid-cols-[minmax(0,1.2fr)_minmax(0,1fr)_minmax(0,1fr)_auto] sm:items-center">
            <Input bind:value={row.label} placeholder={t('tickets.routing.categoryName')} aria-label={t('tickets.routing.categoryName')} class="h-9" />
            <div class="sm:order-last">
              <Hint text={t('tickets.routing.remove')}>
                <Button variant="ghost" size="icon" aria-label={t('tickets.routing.remove')} onclick={() => (rows = rows.filter((_, i) => i !== index))}><Trash2 size={16} /></Button>
              </Hint>
            </div>
            <select class={selectClass} bind:value={row.queue} aria-label={t('tickets.field.queue')}>
              <option value="">{t('tickets.routing.noQueue')}</option>
              {#each queues as q (q)}<option value={q}>{q}</option>{/each}
            </select>
            <select class={selectClass} bind:value={row.assign_to} aria-label={t('tickets.field.assignedTo')}>
              <option value="">{t('tickets.routing.noPerson')}</option>
              {#each [...team.values()] as m (m.id)}<option value={String(m.id)}>{memberName(m)}</option>{/each}
            </select>
          </div>
        {/each}
        <Button variant="outline" size="sm" onclick={add}><Plus size={16} class="mr-1" />{t('tickets.routing.add')}</Button>
      </div>
      <div class="space-y-2">
        <p class="text-sm font-medium">{t('tickets.routing.assign')}</p>
        <div class="flex items-center justify-between gap-2">
          <Label for="routing-owner" class="inline-flex items-center gap-1.5 font-normal">{t('tickets.routing.owner')}<InfoHint text={t('tickets.routing.ownerHint')} /></Label>
          <Switch id="routing-owner" bind:checked={organizationOwner} />
        </div>
        {#each queues as q (q)}
          <div class="flex items-center justify-between gap-2">
            <Label for="routing-rr-{q}" class="inline-flex items-center gap-1.5 font-normal">{t('tickets.routing.roundRobin', { queue: q })}<InfoHint text={t('tickets.routing.roundRobinHint')} /></Label>
            <Switch id="routing-rr-{q}" checked={roundRobin.includes(q)} onCheckedChange={(on: boolean) => setRoundRobin(q, on)} />
          </div>
        {/each}
      </div>
      <div class="flex flex-wrap items-center gap-2">
        <Button onclick={save} disabled={busy}>{t('tickets.routing.save')}</Button>
        {#if company && own}
          <Button variant="outline" onclick={backToShared} disabled={busy}>{t('companies.scope.useShared')}</Button>
        {/if}
      </div>
    </div>
  {/if}
</SettingsSection>
