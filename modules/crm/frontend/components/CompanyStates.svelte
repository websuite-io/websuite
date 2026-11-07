<script lang="ts">
  import { toast } from 'svelte-sonner';
  import InfoHint from '#core/design/InfoHint.svelte';
  import Hint from '#core/design/Hint.svelte';
  import { companyColor } from '#core/api/companies.ts';
  import { companies } from '#core/shell/companies.svelte.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { loadOrganizationStates, setOrganizationState, type OrganizationStates } from '../lib/companyStates';
  import { LEAD_STATUSES, statusLabelKey } from '../lib/status';

  /**
   * Der Status einer Organisation je Unternehmen (CRM 0.8) - nur unter „Alle“ und bei gemeinsamer
   * Kundenkartei, sonst gibt es nur einen Stand (den im Kopf der Seite). Eine Zeile je Unternehmen,
   * änderbar; Chronik und Webhook laufen am Server wie bei jeder anderen Änderung.
   */
  interface Props {
    organizationId: string;
    /** Nach einer Änderung - die Seite lädt neu (Kopf, Chronik). */
    onchanged?: () => void;
    /** Ändert sich, wenn die Seite selbst etwas geändert hat - dann hier neu lesen. */
    version?: unknown;
  }

  let { organizationId, onchanged, version }: Props = $props();

  let data = $state<OrganizationStates | null>(null);
  let saving = $state('');

  $effect(() => companies.ensure());
  $effect(() => {
    void version;
    if (organizationId && companies.all) void load(organizationId);
  });

  async function load(id: string) {
    data = await loadOrganizationStates(id).catch(() => null);
  }

  async function change(companyId: string, companyName: string, status: string) {
    saving = companyId;
    try {
      data = await setOrganizationState(organizationId, companyId, { status });
      toast.success(t('crm.states.changed', { company: companyName, status: t(statusLabelKey(status)) }));
      onchanged?.();
    } catch (e) {
      toast.error(t('crm.common.notChanged', { error: (e as Error).message }));
    } finally {
      saving = '';
    }
  }

  let shown = $derived(companies.all && data?.customer_file === 'shared' && (data?.states.length ?? 0) > 1);
</script>

{#if shown && data}
  <div class="space-y-4 rounded-lg border bg-card p-4 sm:p-5">
    <h3 class="inline-flex items-center gap-1.5 text-sm font-medium">{t('crm.states.title')}<InfoHint text={t('crm.states.hint')} /></h3>
    <ul class="divide-y text-sm">
      {#each data.states as state (state.company_id)}
        <li class="flex items-center justify-between gap-3 py-2">
          <span class="inline-flex min-w-0 items-center gap-2">
            <span class="size-2 shrink-0 rounded-full" style:background-color={companyColor(state.company_color)} aria-hidden="true"></span>
            {#if state.owner}
              <Hint text={t('crm.states.owner')}><span class="truncate font-medium">{state.company_name}</span></Hint>
            {:else}
              <span class="truncate">{state.company_name}</span>
            {/if}
          </span>
          <select
            class="h-8 w-44 shrink-0 rounded-md border border-input bg-background px-2 text-sm"
            aria-label={t('crm.states.statusFor', { company: state.company_name })}
            value={state.status}
            disabled={saving === state.company_id}
            onchange={(e) => void change(state.company_id, state.company_name, e.currentTarget.value)}
          >
            {#if !state.status}<option value="">{t('crm.status.none')}</option>{/if}
            {#each LEAD_STATUSES as status (status.value)}<option value={status.value}>{t(status.labelKey)}</option>{/each}
          </select>
        </li>
      {/each}
    </ul>
  </div>
{/if}
