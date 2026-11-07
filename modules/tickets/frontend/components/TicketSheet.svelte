<script lang="ts">
  import RecordNumber from '#core/design/RecordNumber.svelte';
  import * as Sheet from '#core/design/ui/sheet/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { Textarea } from '#core/design/ui/textarea/index.ts';
  import Contributions from '#core/shell/Contributions.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import CustomFields from '#core/design/custom-fields/CustomFields.svelte';
  import { customPayload, customValues } from '#core/api/customFields.ts';
  import CompanyField from '#core/shell/CompanyField.svelte';
  import { searchOrganizations, type OrganizationChoice } from '../lib/api';
  import { PRIORITIES, memberName } from '../lib/status';
  import type { TeamMember, Ticket } from '../types';

  /**
   * Anlegen und Bearbeiten eines Tickets in einem Sheet. Kommt der Aufruf von der Seite einer
   * Organisation, steht sie fest (`organizationId`); sonst sucht man sie beim Anlegen hier.
   *
   * Beim Anlegen wählt ein Beitrag das Projekt (Platz `tickets.ticket.project`, die Erweiterung
   * `projekte.tickets`) über `project.project_id`; ohne Wahl kommt das Ticket ins Projekt
   * „Support“ der Organisation. Die Tickets kennen nur den Platz, nicht die Projekte.
   *
   * Unten die Zusatzfelder (Core 1.3.4, `tickets_tickets`) - geschickt wird nur, was sich geändert hat.
   *
   * Unter „Alle“ (mehrere Unternehmen, Core 1.3.5) wählt man beim Anlegen das Unternehmen; sonst gilt das gewählte.
   */
  interface Props {
    open: boolean;
    title: string;
    team: Map<number, TeamMember>;
    values?: Partial<Ticket>;
    organizationId?: string;
    onsave: (values: Partial<Ticket>) => Promise<void>;
  }

  let { open = $bindable(), title, team, values = {}, organizationId = '', onsave }: Props = $props();

  let draft = $state({ title: '', description: '', priority: 'normal', assigned_to: '', organization_id: '', organization_name: '', company_id: '' });
  /** Das Projekt eines neuen Tickets - der Beitrag am Platz `tickets.ticket.project` ändert es. */
  let project = $state<{ project_id: string }>({ project_id: '' });
  /** Die Zusatzfelder (`x_…`) - der Entwurf, den `<CustomFields editable>` füllt. */
  let custom = $state<Record<string, unknown>>({});
  const isNew = $derived(!values.id);
  let query = $state('');
  let found = $state<OrganizationChoice[]>([]);
  let saving = $state(false);
  let error = $state('');

  $effect(() => {
    if (open) {
      draft = {
        title: values.title ?? '',
        description: values.description ?? '',
        priority: values.priority ?? 'normal',
        assigned_to: values.assigned_to_id != null ? String(values.assigned_to_id) : '',
        organization_id: organizationId || values.organization_id || '',
        organization_name: values.organization_name ?? '',
        company_id: ''
      };
      project = { project_id: '' };
      custom = customValues(values);
      query = '';
      found = [];
      error = '';
    }
  });

  /** Organisation suchen, sobald zwei Zeichen da sind. */
  $effect(() => {
    const text = query.trim();
    if (text.length < 2) {
      found = [];
      return;
    }
    const timer = setTimeout(() => {
      searchOrganizations(text)
        .then((rows) => {
          if (text === query.trim()) found = rows;
        })
        .catch(() => (found = []));
    }, 200);
    return () => clearTimeout(timer);
  });

  function pickOrganization(org: OrganizationChoice | null) {
    draft.organization_id = org?.id ?? '';
    draft.organization_name = org?.name ?? '';
    // Projekte gehören zur Organisation - mit einer anderen beginnt die Wahl neu.
    project.project_id = '';
  }

  async function submit(event: SubmitEvent) {
    event.preventDefault();
    if (!draft.title.trim()) return;
    saving = true;
    error = '';
    try {
      await onsave({
        title: draft.title.trim(),
        description: draft.description.trim(),
        priority: draft.priority,
        assigned_to_id: draft.assigned_to ? Number(draft.assigned_to) : null,
        ...(isNew
          ? {
              organization_id: draft.organization_id || null,
              project_id: project.project_id || null,
              ...(draft.company_id ? { company_id: draft.company_id } : {})
            }
          : {}),
        ...(customPayload(custom, values) as Partial<Ticket>)
      });
      open = false;
    } catch (e) {
      error = (e as Error).message;
    } finally {
      saving = false;
    }
  }
</script>

<Sheet.Root bind:open>
  <Sheet.Content side="right" class="w-full overflow-y-auto sm:max-w-md">
    <Sheet.Header>
      <Sheet.Title>{title}</Sheet.Title>
    </Sheet.Header>
    <form class="space-y-4 px-4 pb-6" onsubmit={submit}>
      {#if isNew}<CompanyField id="ticket-company" bind:value={draft.company_id} />{/if}
      <div class="space-y-1.5">
        <Label for="ticket-title">{t('tickets.field.title')}</Label>
        <Input id="ticket-title" bind:value={draft.title} required />
      </div>
      {#if isNew && !organizationId}
        <div class="space-y-1.5">
          <Label for="ticket-org">{t('tickets.field.organization')}</Label>
          {#if draft.organization_id}
            <div class="flex items-center justify-between gap-2 rounded-md border bg-muted/40 px-3 py-1.5 text-sm">
              <span class="truncate">{draft.organization_name}</span>
              <Button type="button" variant="ghost" size="sm" onclick={() => pickOrganization(null)}>{t('tickets.field.change')}</Button>
            </div>
          {:else}
            <Input id="ticket-org" bind:value={query} placeholder={t('tickets.field.organizationSearch')} autocomplete="off" />
            {#if found.length}
              <ul class="divide-y rounded-md border text-sm">
                {#each found as org (org.id)}
                  <li>
                    <button type="button" class="flex w-full justify-between gap-2 px-3 py-1.5 text-left hover:bg-muted/50" onclick={() => pickOrganization(org)}>
                      <span class="truncate">{org.name}</span><RecordNumber value={org.display_id} copy={false} />
                    </button>
                  </li>
                {/each}
              </ul>
            {/if}
          {/if}
        </div>
      {/if}
      <!-- Das Projekt eines neuen Tickets, etwa aus den Projekten - es schreibt in `project.project_id`. -->
      {#if isNew && draft.organization_id}
        {#key `${open}:${draft.organization_id}`}
          <Contributions name="tickets.ticket.project" props={{ organizationId: draft.organization_id, values: project }} />
        {/key}
      {/if}
      <div class="space-y-1.5">
        <Label for="ticket-description">{t('tickets.field.description')}</Label>
        <Textarea id="ticket-description" rows={6} bind:value={draft.description} />
      </div>
      <div class="grid gap-4 sm:grid-cols-2">
        <div class="space-y-1.5">
          <Label for="ticket-priority">{t('tickets.field.priority')}</Label>
          <select id="ticket-priority" class="h-9 w-full rounded-md border border-input bg-background px-3 text-sm" bind:value={draft.priority}>
            {#each PRIORITIES as p (p.value)}<option value={p.value}>{t(p.labelKey)}</option>{/each}
          </select>
        </div>
        <div class="space-y-1.5">
          <Label for="ticket-assigned">{t('tickets.field.assignedTo')}</Label>
          <select id="ticket-assigned" class="h-9 w-full rounded-md border border-input bg-background px-3 text-sm" bind:value={draft.assigned_to}>
            <option value="">{t('tickets.nobody')}</option>
            {#each [...team.values()] as member (member.id)}<option value={String(member.id)}>{memberName(member)}</option>{/each}
          </select>
        </div>
      </div>
      <CustomFields table="tickets_tickets" editable bind:values={custom} context={{ ...values, ...draft }} />
      {#if error}<p class="text-sm text-destructive">{error}</p>{/if}
      <div class="flex gap-2">
        <Button type="submit" disabled={saving || !draft.title.trim()}>{t('common.save')}</Button>
        <Button type="button" variant="ghost" onclick={() => (open = false)}>{t('common.cancel')}</Button>
      </div>
    </form>
  </Sheet.Content>
</Sheet.Root>
