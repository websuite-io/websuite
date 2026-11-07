<script lang="ts">
  import { onMount } from 'svelte';
  import { Plus } from '@lucide/svelte';
  import { currentUser } from '#core/auth/auth.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { loadConnections, type ConnectionsOverview } from '#core/api/connections.ts';
  import ConnectionDialog from './ConnectionDialog.svelte';
  import ConnectionStatus from './ConnectionStatus.svelte';

  /**
   * In den Einstellungen einer App: eine Verbindung einer Art wählen - oder an
   * Ort und Stelle anlegen. Sie liegt dann im Core und steht auch unter
   * Einstellungen → Verbindungen. Die App speichert nur die `id`.
   */
  let {
    kind,
    value = $bindable(''),
    label = '',
    onchange
  }: {
    kind: string;
    value?: string;
    /** Schon übersetzt; ohne Angabe „Verbindung wählen“ - nötig, wenn zwei auf einer Seite stehen. */
    label?: string;
    onchange?: (id: string) => void;
  } = $props();

  let data = $state<ConnectionsOverview | null>(null);
  let creating = $state(false);

  onMount(async () => {
    data = await loadConnections().catch(() => null);
  });

  let options = $derived((data?.connections ?? []).filter((c) => c.kind === kind));
  let kindInfo = $derived(data?.kinds.filter((k) => k.kind === kind) ?? []);
  let chosen = $derived(options.find((c) => c.id === value));

  function choose(id: string) {
    value = id;
    onchange?.(id);
  }
</script>

<div class="space-y-1.5">
  <label class="text-sm font-medium" for="connection-{kind}">{label || t('connections.choose')}</label>
  <div class="flex flex-wrap items-center gap-2">
    <select
      id="connection-{kind}"
      class="h-9 min-w-56 flex-1 rounded-md border border-input bg-background px-3 text-sm"
      {value}
      disabled={!$currentUser?.is_staff}
      onchange={(e) => choose(e.currentTarget.value)}
    >
      <option value="">{t('connections.none')}</option>
      {#each options as option (option.id)}<option value={option.id}>{option.label}{option.url ? ` · ${option.url}` : ''}</option>{/each}
    </select>
    {#if chosen}<ConnectionStatus connection={chosen} />{/if}
    {#if $currentUser?.is_staff && kindInfo.length}
      <Button variant="outline" onclick={() => (creating = true)}><Plus size={16} class="mr-1" />{t('connections.new')}</Button>
    {/if}
  </div>
  {#if !$currentUser?.is_staff}<p class="text-xs text-muted-foreground">{t('connections.adminOnly')}</p>{/if}
</div>

<ConnectionDialog
  bind:open={creating}
  kinds={kindInfo}
  {kind}
  onsaved={(overview, id) => {
    data = overview;
    if (id) choose(id);
  }}
/>
