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
  import InfoHint from '#core/design/InfoHint.svelte';
  import { loadTemplates, searchOrganizations } from '../lib/api';
  import { STATUSES, memberName, templateCounts } from '../lib/status';
  import { suggestedTemplate } from '../lib/forms';
  import type { Project, ProjectTemplate, TeamMember } from '../types';

  /**
   * Ein Projekt anlegen oder bearbeiten. Kommt der Aufruf von der Seite einer Organisation,
   * steht sie fest (`fixedOrganization`); sonst sucht man sie hier.
   *
   * Beim Anlegen wählt ein Beitrag das Produkt (Platz `projekte.project.product`, die Erweiterung
   * `projekte.leistungen`) über `product.product_id`; es steht dann in der Projektnummer. Beim
   * Bearbeiten nicht - die Nummer bleibt, wie sie vergeben wurde.
   *
   * Unten die Zusatzfelder (Core 1.3.4, `projekte_projects`) - geschickt wird nur, was sich geändert hat.
   *
   * Unter „Alle“ (mehrere Unternehmen, Core 1.3.5) wählt man beim Anlegen das Unternehmen; sonst gilt das gewählte.
   *
   * Beim Anlegen wählt man eine Vorlage (Projekt 0.8) - `onsave` bekommt sie als zweiten Wert, der Aufrufer
   * legt das Projekt an und wendet sie an (`applyTemplate`). Seit 0.9 ist die Vorlage zum gewählten Produkt
   * vorgeschlagen (`suggestedTemplate`), solange man selbst keine gewählt hat.
   */
  interface Props {
    open: boolean;
    title: string;
    team: Map<number, TeamMember>;
    values?: Partial<Project>;
    fixedOrganization?: boolean;
    onsave: (values: Partial<Project>, templateId?: string) => Promise<void>;
  }

  let { open = $bindable(), title, team, values = {}, fixedOrganization = false, onsave }: Props = $props();

  let draft = $state({
    name: '', description: '', status: 'planned', start_date: '', due_date: '', owner: '',
    organization_id: '', organization_name: '', company_id: ''
  });
  /** Das Produkt eines neuen Projekts - der Beitrag am Platz `projekte.project.product` ändert es. */
  let product = $state<{ product_id: string }>({ product_id: '' });
  /** Die Zusatzfelder (`x_…`) - der Entwurf, den `<CustomFields editable>` füllt. */
  let custom = $state<Record<string, unknown>>({});
  const isNew = $derived(!values.id);
  let query = $state('');
  let found = $state<{ id: string; name: string; display_id: string }[]>([]);
  let saving = $state(false);
  let error = $state('');
  let templates = $state<ProjectTemplate[]>([]);
  let templateId = $state('');
  /** Hat man selbst eine Vorlage gewählt? Dann schlägt das Produkt keine mehr vor. */
  let templateChosen = $state(false);
  /** Vorlagen des gewählten Unternehmens (unter „Alle“ erst, wenn eines gewählt ist). */
  let choices = $derived(templates.filter((x) => !draft.company_id || !x.company_id || x.company_id === draft.company_id));

  $effect(() => {
    if (open) {
      draft = {
        name: values.name ?? '',
        description: values.description ?? '',
        status: values.status ?? 'planned',
        start_date: values.start_date ?? '',
        due_date: values.due_date ?? '',
        owner: values.owner_id != null ? String(values.owner_id) : '',
        organization_id: values.organization_id ?? '',
        organization_name: values.organization_name ?? '',
        company_id: ''
      };
      product = { product_id: values.product_id ?? '' };
      custom = customValues(values);
      query = '';
      found = [];
      error = '';
      templateId = '';
      templateChosen = false;
      if (!values.id) loadTemplates().then((rows) => (templates = rows)).catch(() => (templates = []));
    }
  });

  /** Vorschlag je Produkt (0.9): die Vorlage, die zum gewählten Produkt gehört. */
  $effect(() => {
    const suggestion = suggestedTemplate(choices, product.product_id);
    if (isNew && !templateChosen) templateId = suggestion;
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

  async function submit(event: SubmitEvent) {
    event.preventDefault();
    if (!draft.name.trim()) return;
    saving = true;
    error = '';
    try {
      await onsave({
        name: draft.name.trim(),
        description: draft.description.trim(),
        status: draft.status,
        start_date: draft.start_date || null,
        due_date: draft.due_date || null,
        owner_id: draft.owner ? Number(draft.owner) : null,
        ...(fixedOrganization ? {} : { organization_id: draft.organization_id || null }),
        ...(isNew ? { product_id: product.product_id || null, ...(draft.company_id ? { company_id: draft.company_id } : {}) } : {}),
        ...(customPayload(custom, values) as Partial<Project>)
      }, isNew && choices.some((x) => x.id === templateId) ? templateId : undefined);
      open = false;
    } catch (e) {
      error = (e as Error).message;
    } finally {
      saving = false;
    }
  }

  const selectClass = 'h-9 w-full rounded-md border border-input bg-background px-3 text-sm';
</script>

<Sheet.Root bind:open>
  <Sheet.Content side="right" class="w-full overflow-y-auto sm:max-w-md">
    <Sheet.Header>
      <Sheet.Title>{title}</Sheet.Title>
    </Sheet.Header>
    <form class="space-y-4 px-4 pb-6" onsubmit={submit}>
      {#if isNew}<CompanyField id="project-company" bind:value={draft.company_id} />{/if}
      <div class="space-y-1.5">
        <Label for="project-name">{t('projekte.field.name')}</Label>
        <Input id="project-name" bind:value={draft.name} required />
      </div>
      {#if isNew && choices.length}
        <div class="space-y-1.5">
          <Label for="project-template" class="flex items-center gap-1">{t('projekte.templates.choose')}<InfoHint text={t('projekte.templates.chooseHint')} /></Label>
          <select id="project-template" class={selectClass} bind:value={templateId} onchange={() => (templateChosen = true)}>
            <option value="">{t('projekte.templates.empty')}</option>
            {#each choices as template (template.id)}
              {@const counts = templateCounts(template)}
              <option value={template.id}>{template.name} ({t('projekte.templates.counts', { milestones: counts.milestones, tasks: counts.tasks })})</option>
            {/each}
          </select>
        </div>
      {/if}
      {#if !fixedOrganization}
        <div class="space-y-1.5">
          <Label for="project-org">{t('projekte.field.organization')}</Label>
          {#if draft.organization_id}
            <div class="flex items-center justify-between gap-2 rounded-md border bg-muted/40 px-3 py-1.5 text-sm">
              <span class="truncate">{draft.organization_name}</span>
              <Button type="button" variant="ghost" size="sm" onclick={() => ((draft.organization_id = ''), (draft.organization_name = ''))}>
                {t('projekte.field.change')}
              </Button>
            </div>
          {:else}
            <Input id="project-org" bind:value={query} placeholder={t('projekte.field.organizationSearch')} autocomplete="off" />
            {#if found.length}
              <ul class="divide-y rounded-md border text-sm">
                {#each found as org (org.id)}
                  <li>
                    <button
                      type="button"
                      class="flex w-full justify-between gap-2 px-3 py-1.5 text-left hover:bg-muted/50"
                      onclick={() => ((draft.organization_id = org.id), (draft.organization_name = org.name))}
                    >
                      <span class="truncate">{org.name}</span><RecordNumber value={org.display_id} copy={false} />
                    </button>
                  </li>
                {/each}
              </ul>
            {/if}
          {/if}
        </div>
      {/if}
      {#if isNew}
        {#key open}
          <Contributions name="projekte.project.product" props={{ values: product }} />
        {/key}
      {/if}
      <div class="grid gap-4 sm:grid-cols-2">
        <div class="space-y-1.5">
          <Label for="project-status">{t('projekte.field.status')}</Label>
          <select id="project-status" class={selectClass} bind:value={draft.status}>
            {#each STATUSES as s (s.value)}<option value={s.value}>{t(s.labelKey)}</option>{/each}
          </select>
        </div>
        <div class="space-y-1.5">
          <Label for="project-owner">{t('projekte.field.owner')}</Label>
          <select id="project-owner" class={selectClass} bind:value={draft.owner}>
            <option value="">{t('projekte.nobody')}</option>
            {#each [...team.values()] as member (member.id)}<option value={String(member.id)}>{memberName(member)}</option>{/each}
          </select>
        </div>
        <div class="space-y-1.5">
          <Label for="project-start">{t('projekte.field.start')}</Label>
          <Input id="project-start" type="date" bind:value={draft.start_date} />
        </div>
        <div class="space-y-1.5">
          <Label for="project-due">{t('projekte.field.due')}</Label>
          <Input id="project-due" type="date" bind:value={draft.due_date} />
        </div>
      </div>
      <div class="space-y-1.5">
        <Label for="project-description">{t('projekte.field.description')}</Label>
        <Textarea id="project-description" rows={5} bind:value={draft.description} />
      </div>
      <CustomFields table="projekte_projects" editable bind:values={custom} context={{ ...values, ...draft }} />
      {#if error}<p class="text-sm text-destructive">{error}</p>{/if}
      <div class="flex gap-2">
        <Button type="submit" disabled={saving || !draft.name.trim()}>{t('common.save')}</Button>
        <Button type="button" variant="ghost" onclick={() => (open = false)}>{t('common.cancel')}</Button>
      </div>
    </form>
  </Sheet.Content>
</Sheet.Root>
