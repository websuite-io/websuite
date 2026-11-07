<script lang="ts">
  import { goto } from '$app/navigation';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import * as Sheet from '#core/design/ui/sheet/index.ts';
  import { Textarea } from '#core/design/ui/textarea/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import CustomFields from '#core/design/custom-fields/CustomFields.svelte';
  import { customPayload } from '#core/api/customFields.ts';
  import CompanyField from '#core/shell/CompanyField.svelte';
  import { createPersonLead, type PersonLeadDraft } from '../lib/leads';
  import { loadOrganizations } from '../lib/api';
  import { personName } from '../lib/chronicle';
  import { LEAD_STATUSES } from '../lib/status';
  import type { TeamMember } from '../types';

  /**
   * Eine **Person** anlegen (CRM 0.4, seit 0.9 ohne Lead): Vorname, Nachname, Firma - so wie
   * die Zeilen in NocoDB. Die Firma wird gefunden, wenn es sie schon gibt (gleicher
   * Name), sonst angelegt; Status, Quelle und zuständig gehen an sie (`POST /api/crm/people`). Die Nummer darf man schreiben, wie man sie spricht.
   *
   * Zusatzfelder (Core 1.3.4): die des Kontakts immer, die der Organisation nur, wenn die Firma
   * neu entsteht - eine gefundene bleibt, wie sie ist. Die Pflicht prüft der Server.
   */
  let {
    open = $bindable(false),
    team,
    company = '',
    withCompany = false
  }: {
    open?: boolean;
    team: Map<number, TeamMember>;
    company?: string;
    /** „Unternehmen“ wählen (CRM 0.8, getrennte Kundenkartei; nur unter „Alle“ sichtbar). */
    withCompany?: boolean;
  } = $props();

  const empty = (): PersonLeadDraft => ({
    first_name: '', last_name: '', company: '', role: '', email: '', phone: '', linkedin_url: '',
    status: 'lead', source: '', assigned_to_id: '', notes: '', company_id: ''
  });
  let draft = $state<PersonLeadDraft>(empty());
  let contactCustom = $state<Record<string, unknown>>({});
  let organizationCustom = $state<Record<string, unknown>>({});
  let companies = $state<string[]>([]);
  let saving = $state(false);
  let error = $state('');

  $effect(() => {
    if (!open) return;
    draft = { ...empty(), company };
    contactCustom = {};
    organizationCustom = {};
    error = '';
    void loadOrganizations().then((orgs) => (companies = orgs.map((o) => o.name))).catch(() => undefined);
  });

  async function submit(event: SubmitEvent) {
    event.preventDefault();
    saving = true;
    error = '';
    try {
      const created = await createPersonLead({
        ...draft,
        company_id: draft.company_id || undefined,
        assigned_to_id: draft.assigned_to_id || null,
        custom: customPayload(contactCustom),
        organization_custom: newCompany ? customPayload(organizationCustom) : {}
      });
      open = false;
      goto(`/crm/organisation/${created.organization_id}`);
    } catch (e) {
      error = (e as Error).message;
    } finally {
      saving = false;
    }
  }

  /** Entsteht die Firma neu? Wie am Server: ohne Firma heißt sie wie die Person. */
  let newCompany = $derived.by(() => {
    const name = (draft.company.trim() || [draft.first_name.trim(), draft.last_name.trim()].filter(Boolean).join(' ')).toLowerCase();
    return !!name && !companies.some((c) => c.toLowerCase() === name);
  });

  const text = [
    ['first_name', 'crm.field.firstName'],
    ['last_name', 'crm.field.lastName'],
    ['role', 'crm.field.role'],
    ['email', 'crm.field.email'],
    ['phone', 'crm.field.phone'],
    ['linkedin_url', 'crm.field.linkedin'],
    ['source', 'crm.field.source']
  ] as const;
</script>

<Sheet.Root bind:open>
  <Sheet.Content side="right" class="w-full overflow-y-auto sm:max-w-md">
    <Sheet.Header>
      <Sheet.Title>{t('crm.organizations.createPerson')}</Sheet.Title>
    </Sheet.Header>
    <form class="space-y-4 px-4 pb-6" onsubmit={submit}>
      {#if withCompany}<CompanyField id="p-company-id" bind:value={draft.company_id as string} />{/if}
      <div class="grid grid-cols-2 gap-4">
        {#each text.slice(0, 2) as [key, label] (key)}
          <div class="space-y-1.5">
            <Label for="p-{key}">{t(label)}</Label>
            <Input id="p-{key}" bind:value={draft[key]} />
          </div>
        {/each}
      </div>
      <div class="space-y-1.5">
        <Label for="p-company">{t('crm.field.organization')}</Label>
        <Input id="p-company" list="p-companies" bind:value={draft.company} placeholder={t('crm.person.companyHint')} />
        <datalist id="p-companies">{#each companies as name (name)}<option value={name}></option>{/each}</datalist>
      </div>
      {#if newCompany}<CustomFields table="crm_organizations" editable idPrefix="p-org" bind:values={organizationCustom} context={{ status: draft.status }} />{/if}
      {#each text.slice(2) as [key, label] (key)}
        <div class="space-y-1.5">
          <Label for="p-{key}">{t(label)}</Label>
          <Input
            id="p-{key}"
            type={key === 'email' ? 'email' : key === 'linkedin_url' ? 'url' : key === 'phone' ? 'tel' : 'text'}
            placeholder={key === 'phone' ? '+49 30 1234567' : ''}
            bind:value={draft[key]}
          />
        </div>
      {/each}
      <div class="grid grid-cols-2 gap-4">
        <div class="space-y-1.5">
          <Label for="p-status">{t('crm.field.status')}</Label>
          <select id="p-status" class="h-9 w-full rounded-md border border-input bg-background px-3 text-sm" bind:value={draft.status}>
            {#each LEAD_STATUSES as status (status.value)}<option value={status.value}>{t(status.labelKey)}</option>{/each}
          </select>
        </div>
        <div class="space-y-1.5">
          <Label for="p-assigned">{t('crm.field.assignedTo')}</Label>
          <select id="p-assigned" class="h-9 w-full rounded-md border border-input bg-background px-3 text-sm" bind:value={draft.assigned_to_id}>
            <option value="">{t('crm.person.nobody')}</option>
            {#each [...team.values()] as member (member.id)}<option value={String(member.id)}>{personName(member, t)}</option>{/each}
          </select>
        </div>
      </div>
      <div class="space-y-1.5">
        <Label for="p-notes">{t('crm.field.notes')}</Label>
        <Textarea id="p-notes" rows={3} bind:value={draft.notes} />
      </div>
      <CustomFields table="crm_contacts" editable idPrefix="p-contact" bind:values={contactCustom} />
      {#if error}<p class="text-sm text-destructive">{error}</p>{/if}
      <div class="flex gap-2">
        <Button type="submit" disabled={saving || !(draft.first_name.trim() || draft.last_name.trim())}>
          {saving ? t('crm.common.saving') : t('common.save')}
        </Button>
        <Button type="button" variant="ghost" onclick={() => (open = false)}>{t('common.cancel')}</Button>
      </div>
    </form>
  </Sheet.Content>
</Sheet.Root>
