<script lang="ts">
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { ArrowDown, ArrowUp, Pencil, Plus, Star, Trash2 } from '@lucide/svelte';
  import * as Dialog from '#core/design/ui/dialog/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { Switch } from '#core/design/ui/switch/index.ts';
  import { Textarea } from '#core/design/ui/textarea/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import InfoHint from '#core/design/InfoHint.svelte';
  import SettingsSection from '#core/platform/SettingsSection.svelte';
  import { companies } from '#core/shell/companies.svelte.ts';
  import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { LEAD_STATUSES } from '#modules/crm/public/index.ts';
  import {
    createTemplate, deleteTemplate, loadSettings, loadTemplates, saveSettings, updateTemplate,
    type Kind, type Settings, type Template
  } from './api';
  import { toneClass } from './logic';

  /**
   * Einstellungen der Gespräche (Platz `crm.settings`, nur Administratoren): die Arten (Name,
   * Farbe, Reihenfolge, an/aus, vorgeschlagener Status), wohin Dateien gehen, wie gross eine sein
   * darf - gespeichert mit einem Knopf -, und die Vorlagen je Art, die sofort gelten.
   */
  let saved = $state<Settings | null>(null);
  let kinds = $state<Kind[]>([]);
  let storage = $state<'nextcloud' | 'local'>('nextcloud');
  let maxMb = $state(500);
  let saving = $state(false);
  let templates = $state<Template[]>([]);

  let editing = $state<Partial<Template> | null>(null);
  let dialogOpen = $state(false);

  onMount(async () => {
    companies.ensure();
    try {
      reset(await loadSettings());
      templates = await loadTemplates();
    } catch (e) {
      toast.error((e as Error).message);
    }
  });

  function reset(settings: Settings) {
    saved = settings;
    kinds = settings.kinds.map((k) => ({ ...k }));
    storage = settings.storage;
    maxMb = settings.max_mb;
  }

  const dirty = $derived(
    saved !== null &&
      (JSON.stringify(kinds) !== JSON.stringify(saved.kinds) || storage !== saved.storage || maxMb !== saved.max_mb)
  );

  async function save() {
    saving = true;
    try {
      reset(await saveSettings({ kinds, storage, max_mb: Number(maxMb) }));
      toast.success(t('crm.gespraeche.settings.saved'));
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      saving = false;
    }
  }

  function move(index: number, by: -1 | 1) {
    const next = [...kinds];
    [next[index], next[index + by]] = [next[index + by], next[index]];
    kinds = next;
  }

  function addKind() {
    kinds = [...kinds, { key: '', label: t('crm.gespraeche.settings.newKind'), enabled: true, tone: 1, suggest_status: '' }];
  }

  const kindLabel = (key: string) => (key ? (kinds.find((k) => k.key === key)?.label ?? key) : t('crm.gespraeche.settings.anyKind'));
  const companyLabel = (id: string | null) => (id ? (companies.byId(id)?.name ?? '–') : t('crm.gespraeche.settings.allCompanies'));
  const grouped = $derived(
    [...(saved?.kinds ?? []).map((k) => k.key), ''].map((key) => ({ key, items: templates.filter((x) => x.kind === key) }))
      .filter((group) => group.items.length || group.key)
  );

  async function reloadTemplates() {
    templates = await loadTemplates().catch(() => templates);
  }

  function edit(template: Partial<Template>) {
    editing = { ...template };
    dialogOpen = true;
  }

  async function submitTemplate(event: SubmitEvent) {
    event.preventDefault();
    if (!editing?.name?.trim()) return;
    try {
      if (editing.id) {
        await updateTemplate(editing.id, { name: editing.name, body: editing.body, kind: editing.kind, is_default: editing.is_default });
      } else {
        await createTemplate(editing);
      }
      dialogOpen = false;
      toast.success(t('crm.gespraeche.settings.templateSaved'));
      await reloadTemplates();
    } catch (e) {
      toast.error((e as Error).message);
    }
  }

  async function run(action: () => Promise<unknown>) {
    try {
      await action();
      await reloadTemplates();
    } catch (e) {
      toast.error((e as Error).message);
    }
  }

  function moveTemplate(list: Template[], index: number, by: -1 | 1) {
    const a = list[index];
    const b = list[index + by];
    if (!a || !b) return;
    void run(async () => {
      await updateTemplate(a.id, { position: index + by });
      await updateTemplate(b.id, { position: index });
    });
  }

  async function removeTemplate(template: Template) {
    const ok = await confirmAction({
      title: t('crm.gespraeche.settings.deleteTemplate', { name: template.name }),
      description: t('crm.gespraeche.settings.deleteTemplateHint'),
      confirmLabel: t('common.delete'),
      destructive: true
    });
    if (ok) void run(() => deleteTemplate(template.id));
  }

  const selectClass = 'h-9 rounded-md border border-input bg-background px-2 text-sm';
</script>

{#if !saved}
  <Skeleton class="h-48 w-full" />
{:else}
  <div class="space-y-8">
    <SettingsSection title={t('crm.gespraeche.settings.kinds')} description={t('crm.gespraeche.settings.kindsHint')} {dirty} ondiscard={() => saved && reset(saved)}>
      <ul class="divide-y rounded-md border">
        {#each kinds as kind, i (i)}
          <li class="flex flex-wrap items-center gap-2 p-2">
            <span class="size-3 shrink-0 rounded-full {toneClass(kind.tone)}" aria-hidden="true"></span>
            <Input class="h-8 min-w-36 flex-1" bind:value={kind.label} aria-label={t('crm.gespraeche.settings.kindName')} />
            <select class="{selectClass} h-8" bind:value={kind.tone} aria-label={t('crm.gespraeche.settings.tone')}>
              {#each [1, 2, 3, 4, 5] as tone (tone)}<option value={tone}>{t('crm.gespraeche.settings.toneN', { n: tone })}</option>{/each}
            </select>
            <select class="{selectClass} h-8 max-w-48" bind:value={kind.suggest_status} aria-label={t('crm.gespraeche.settings.suggest')}>
              <option value="">{t('crm.gespraeche.settings.noSuggest')}</option>
              {#each LEAD_STATUSES as status (status.value)}<option value={status.value}>{t('crm.gespraeche.settings.suggestTo', { status: t(status.labelKey) })}</option>{/each}
            </select>
            <Hint text={t(kind.enabled ? 'crm.gespraeche.settings.on' : 'crm.gespraeche.settings.off')}>
              <Switch bind:checked={kind.enabled} aria-label={t('crm.gespraeche.settings.on')} />
            </Hint>
            <Hint text={t('crm.gespraeche.settings.up')}>
              <Button variant="ghost" size="icon" disabled={i === 0} onclick={() => move(i, -1)} aria-label={t('crm.gespraeche.settings.up')}><ArrowUp size={16} /></Button>
            </Hint>
            <Hint text={t('crm.gespraeche.settings.down')}>
              <Button variant="ghost" size="icon" disabled={i === kinds.length - 1} onclick={() => move(i, 1)} aria-label={t('crm.gespraeche.settings.down')}><ArrowDown size={16} /></Button>
            </Hint>
            {#if !kind.key}
              <Hint text={t('common.delete')}>
                <Button variant="ghost" size="icon" onclick={() => (kinds = kinds.filter((_, j) => j !== i))} aria-label={t('common.delete')}><Trash2 size={16} /></Button>
              </Hint>
            {/if}
          </li>
        {/each}
      </ul>
      <Button variant="outline" onclick={addKind}><Plus size={16} class="mr-1" />{t('crm.gespraeche.settings.addKind')}</Button>
    </SettingsSection>

    <SettingsSection title={t('crm.gespraeche.settings.files')} description={t('crm.gespraeche.settings.filesHint')} {dirty} ondiscard={() => saved && reset(saved)}>
      <div class="grid gap-4 sm:grid-cols-2">
        <div class="space-y-1.5">
          <Label for="g-storage" class="flex h-3.5 items-center gap-1">{t('crm.gespraeche.settings.storage')}<InfoHint text={t('crm.gespraeche.settings.storageHint')} /></Label>
          <select id="g-storage" class="{selectClass} w-full" bind:value={storage}>
            <option value="nextcloud">{t('crm.gespraeche.settings.storageNextcloud')}</option>
            <option value="local">{t('crm.gespraeche.settings.storageLocal')}</option>
          </select>
        </div>
        <div class="space-y-1.5">
          <Label for="g-max" class="flex h-3.5 items-center gap-1">{t('crm.gespraeche.settings.maxMb')}<InfoHint text={t('crm.gespraeche.settings.maxMbHint', { max: saved.hard_max_mb })} /></Label>
          <Input id="g-max" type="number" min="1" max={saved.hard_max_mb} inputmode="numeric" bind:value={maxMb} />
        </div>
      </div>
      <div class="flex gap-2">
        <Button onclick={save} disabled={!dirty || saving}>{saving ? t('crm.common.saving') : t('common.save')}</Button>
      </div>
    </SettingsSection>

    <SettingsSection title={t('crm.gespraeche.settings.templates')} description={t('crm.gespraeche.settings.templatesHint')} card={false}>
      <div class="space-y-4 rounded-lg border bg-card p-4 sm:p-5">
        {#each grouped as group (group.key)}
          <div class="space-y-1.5">
            <h3 class="text-sm font-medium">{kindLabel(group.key)}</h3>
            {#if group.items.length}
              <ul class="divide-y rounded-md border">
                {#each group.items as template, i (template.id)}
                  <li class="flex flex-wrap items-center gap-2 p-2 text-sm">
                    <span class="min-w-0 flex-1 truncate">{template.name}</span>
                    {#if companies.several}<span class="text-xs text-muted-foreground">{companyLabel(template.company_id)}</span>{/if}
                    <Hint text={t(template.is_default ? 'crm.gespraeche.settings.isDefault' : 'crm.gespraeche.settings.makeDefault')}>
                      <Button variant="ghost" size="icon" onclick={() => run(() => updateTemplate(template.id, { is_default: !template.is_default }))}
                        aria-label={t(template.is_default ? 'crm.gespraeche.settings.isDefault' : 'crm.gespraeche.settings.makeDefault')}>
                        <Star size={16} class={template.is_default ? 'fill-current text-warning' : ''} />
                      </Button>
                    </Hint>
                    <Hint text={t('crm.gespraeche.settings.up')}>
                      <Button variant="ghost" size="icon" disabled={i === 0} onclick={() => moveTemplate(group.items, i, -1)} aria-label={t('crm.gespraeche.settings.up')}><ArrowUp size={16} /></Button>
                    </Hint>
                    <Hint text={t('crm.gespraeche.settings.down')}>
                      <Button variant="ghost" size="icon" disabled={i === group.items.length - 1} onclick={() => moveTemplate(group.items, i, 1)} aria-label={t('crm.gespraeche.settings.down')}><ArrowDown size={16} /></Button>
                    </Hint>
                    <Hint text={t('crm.common.edit')}>
                      <Button variant="ghost" size="icon" onclick={() => edit(template)} aria-label={t('crm.common.edit')}><Pencil size={16} /></Button>
                    </Hint>
                    <Hint text={t('common.delete')}>
                      <Button variant="ghost" size="icon" onclick={() => removeTemplate(template)} aria-label={t('common.delete')}><Trash2 size={16} /></Button>
                    </Hint>
                  </li>
                {/each}
              </ul>
            {:else}
              <p class="rounded-md border border-dashed bg-card p-3 text-sm text-muted-foreground">{t('crm.gespraeche.settings.noTemplates')}</p>
            {/if}
          </div>
        {/each}
        <Button variant="outline" onclick={() => edit({ name: '', body: '', kind: saved?.kinds[0]?.key ?? '', is_default: false, company_id: null })}>
          <Plus size={16} class="mr-1" />{t('crm.gespraeche.settings.addTemplate')}
        </Button>
      </div>
    </SettingsSection>
  </div>
{/if}

<Dialog.Root bind:open={dialogOpen}>
  <Dialog.Content class="max-h-[92dvh] overflow-y-auto sm:max-w-2xl">
    <Dialog.Header>
      <Dialog.Title>{t(editing?.id ? 'crm.gespraeche.settings.editTemplate' : 'crm.gespraeche.settings.addTemplate')}</Dialog.Title>
    </Dialog.Header>
    {#if editing}
      <form id="g-template-form" class="space-y-4" onsubmit={submitTemplate}>
        <div class="grid gap-4 sm:grid-cols-2">
          <div class="space-y-1.5">
            <Label for="t-name">{t('crm.gespraeche.settings.templateName')}</Label>
            <Input id="t-name" bind:value={editing.name} required />
          </div>
          <div class="space-y-1.5">
            <Label for="t-kind">{t('crm.gespraeche.field.kind')}</Label>
            <select id="t-kind" class="{selectClass} w-full" bind:value={editing.kind}>
              {#each saved?.kinds ?? [] as k (k.key)}<option value={k.key}>{k.label}</option>{/each}
              <option value="">{t('crm.gespraeche.settings.anyKind')}</option>
            </select>
          </div>
          {#if companies.several && !editing.id}
            <div class="space-y-1.5">
              <Label for="t-company">{t('crm.gespraeche.settings.company')}</Label>
              <select id="t-company" class="{selectClass} w-full" bind:value={editing.company_id}>
                <option value={null}>{t('crm.gespraeche.settings.allCompanies')}</option>
                {#each companies.list as company (company.id)}<option value={company.id}>{company.name}</option>{/each}
              </select>
            </div>
          {/if}
          <label class="flex items-center gap-2 self-end text-sm">
            <Switch bind:checked={editing.is_default as boolean} />{t('crm.gespraeche.settings.makeDefault')}
          </label>
        </div>
        <div class="space-y-1.5">
          <Label for="t-body" class="flex h-3.5 items-center gap-1">
            {t('crm.gespraeche.settings.templateBody')}
            <InfoHint text={t('crm.gespraeche.settings.placeholders', { list: '{organisation}, {ansprechpartner}, {kontakte}, {datum}, {uhrzeit}, {art}, {ich}, {teilnehmer}' })} />
          </Label>
          <Textarea id="t-body" rows={14} class="font-mono text-sm" bind:value={editing.body} />
        </div>
      </form>
    {/if}
    <Dialog.Footer>
      <Button type="button" variant="ghost" onclick={() => (dialogOpen = false)}>{t('common.cancel')}</Button>
      <Button type="submit" form="g-template-form" disabled={!editing?.name?.trim()}>{t('common.save')}</Button>
    </Dialog.Footer>
  </Dialog.Content>
</Dialog.Root>
