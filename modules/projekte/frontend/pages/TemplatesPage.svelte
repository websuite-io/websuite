<script lang="ts">
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { Pencil, Plus, Trash2 } from '@lucide/svelte';
  import { requireUser } from '#core/auth/auth.ts';
  import PageShell from '#core/shell/PageShell.svelte';
  import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
  import Hint from '#core/design/Hint.svelte';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { Textarea } from '#core/design/ui/textarea/index.ts';
  import * as Sheet from '#core/design/ui/sheet/index.ts';
  import CompanyField from '#core/shell/CompanyField.svelte';
  import Contributions from '#core/shell/Contributions.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { createTemplate, deleteTemplate, loadTemplates, updateTemplate } from '../lib/api';
  import { templateCounts } from '../lib/status';
  import { copyItems, emptyMilestone, templatePayload } from '../lib/forms';
  import TemplateItemsEditor from '../components/TemplateItemsEditor.svelte';
  import type { ProjectTemplate, TemplateItem } from '../types';

  /**
   * Vorlagen für Projekte (Projekt 0.8, Einträge seit 0.9): Meilensteine mit Aufgaben, die ein neues
   * Projekt mitbringt. Eine Vorlage entsteht aus einem Projekt („Als Vorlage speichern“) oder hier neu;
   * im Bearbeiten legt man Meilensteine und Aufgaben an, ändert, sortiert und löscht sie
   * (`TemplateItemsEditor`, Logik in `lib/forms.ts`). Mit der Erweiterung `projekte.leistungen` gehört eine
   * Vorlage zu einem Produkt (Platz `projekte.template.product`) - beim Anlegen eines Projekts mit diesem
   * Produkt ist sie vorgeschlagen.
   */
  let items = $state<ProjectTemplate[]>([]);
  let loading = $state(true);
  let editing = $state(false);
  let saving = $state(false);
  let current = $state<ProjectTemplate | null>(null);
  let draft = $state<{ name: string; description: string; company_id: string; items: TemplateItem[] }>({
    name: '', description: '', company_id: '', items: []
  });
  /** Das Produkt der Vorlage - der Beitrag am Platz `projekte.template.product` ändert es. */
  let product = $state<{ product_id: string }>({ product_id: '' });

  onMount(async () => {
    if (!(await requireUser())) return;
    await load();
  });

  async function load() {
    try {
      items = await loadTemplates();
    } catch (e) {
      toast.error(t('projekte.notLoaded', { error: (e as Error).message }));
    } finally {
      loading = false;
    }
  }

  function edit(template: ProjectTemplate | null) {
    current = template;
    draft = {
      name: template?.name ?? '',
      description: template?.description ?? '',
      company_id: '',
      items: template ? copyItems(template.items) : [emptyMilestone()]
    };
    product = { product_id: template?.product_id ?? '' };
    editing = true;
  }

  async function save(event: SubmitEvent) {
    event.preventDefault();
    if (!draft.name.trim()) return;
    saving = true;
    const row = {
      name: draft.name.trim(),
      description: draft.description.trim(),
      items: templatePayload(draft.items),
      product_id: product.product_id || null
    };
    try {
      if (current) await updateTemplate(current.id, row);
      else await createTemplate({ ...row, ...(draft.company_id ? { company_id: draft.company_id } : {}) });
      toast.success(t('projekte.templates.updated'));
      editing = false;
      await load();
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      saving = false;
    }
  }

  async function remove(template: ProjectTemplate) {
    const ok = await confirmAction({
      title: t('projekte.templates.deleteTitle'),
      description: t('projekte.templates.deleteDescription', { name: template.name }),
      confirmLabel: t('common.delete'),
      destructive: true
    });
    if (!ok) return;
    try {
      await deleteTemplate(template.id);
      toast.success(t('projekte.templates.deleted'));
      await load();
    } catch (e) {
      toast.error((e as Error).message);
    }
  }
</script>

<PageShell>
  <div class="space-y-8">
    <div class="flex flex-wrap items-center justify-between gap-2">
      <h1 class="flex items-center gap-1 text-2xl font-bold tracking-tight">{t('projekte.templates.title')}<InfoHint text={t('projekte.templates.hint')} /></h1>
      <Button onclick={() => edit(null)}><Plus />{t('projekte.templates.create')}</Button>
    </div>
    {#if loading}
      <div class="space-y-2"><Skeleton class="h-14 w-full" /><Skeleton class="h-14 w-full" /></div>
    {:else if !items.length}
      <div class="rounded-lg border border-dashed bg-card p-4 text-sm text-muted-foreground sm:p-5">{t('projekte.templates.none')}</div>
    {:else}
      <ul class="divide-y rounded-lg border bg-card">
        {#each items as template (template.id)}
          {@const counts = templateCounts(template)}
          <li class="flex items-center gap-3 px-4 py-3 text-sm">
            <button type="button" class="min-w-0 flex-1 text-left" onclick={() => edit(template)}>
              <p class="truncate font-medium">{template.name}</p>
              <p class="truncate text-xs text-muted-foreground">
                {t('projekte.templates.counts', { milestones: counts.milestones, tasks: counts.tasks })}{#if template.company_name}{' · '}{template.company_name}{/if}
              </p>
            </button>
            <Hint text={t('projekte.templates.edit')}>
              <Button variant="ghost" size="icon" aria-label={t('projekte.templates.edit')} onclick={() => edit(template)}><Pencil size={16} /></Button>
            </Hint>
            <Hint text={t('common.delete')}>
              <Button variant="ghost" size="icon" aria-label={t('common.delete')} onclick={() => remove(template)}><Trash2 size={16} /></Button>
            </Hint>
          </li>
        {/each}
      </ul>
    {/if}
  </div>
</PageShell>

<Sheet.Root bind:open={editing}>
  <Sheet.Content side="right" class="w-full overflow-y-auto sm:max-w-xl">
    <Sheet.Header><Sheet.Title>{current ? t('projekte.templates.edit') : t('projekte.templates.create')}</Sheet.Title></Sheet.Header>
    <form class="space-y-4 px-4 pb-6" onsubmit={save}>
      {#if !current}<CompanyField id="template-company" bind:value={draft.company_id} />{/if}
      <div class="space-y-1.5">
        <Label for="template-name">{t('projekte.field.name')}</Label>
        <Input id="template-name" bind:value={draft.name} required />
      </div>
      <div class="space-y-1.5">
        <Label for="template-description">{t('projekte.field.description')}</Label>
        <Textarea id="template-description" rows={3} bind:value={draft.description} />
      </div>
      {#key editing}
        <Contributions name="projekte.template.product" props={{ values: product, kind: 'template' }} />
      {/key}
      <TemplateItemsEditor bind:items={draft.items} companyId={current?.company_id ?? draft.company_id} />
      <div class="flex gap-2">
        <Button type="submit" disabled={saving || !draft.name.trim()}>{t('common.save')}</Button>
        <Button type="button" variant="ghost" onclick={() => (editing = false)}>{t('common.cancel')}</Button>
      </div>
    </form>
  </Sheet.Content>
</Sheet.Root>
