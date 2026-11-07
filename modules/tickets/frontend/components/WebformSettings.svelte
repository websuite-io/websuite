<script lang="ts">
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { Copy, KeyRound, Pencil, Plus, Trash2 } from '@lucide/svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import InfoHint from '#core/design/InfoHint.svelte';
  import SettingsSection from '#core/platform/SettingsSection.svelte';
  import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
  import CompanyField from '#core/shell/CompanyField.svelte';
  import { companies } from '#core/shell/companies.svelte.ts';
  import { language, t } from '#core/i18n/i18n.svelte.ts';
  import { createForm, deleteForm, loadForms, rotateForm, updateForm, type TicketForm } from '../lib/api';
  import { PRIORITIES } from '../lib/status';

  /** Formulare der Webseite, deren Anfragen Tickets werden (Ticket 0.5) - nur Administratoren. */
  let forms = $state<TicketForm[] | null>(null);
  let name = $state('');
  let priority = $state('normal');
  /** Unter „Alle“ (Core 1.3.5): in welchem Unternehmen die Tickets des neuen Formulars landen. */
  let company = $state('');
  let editing = $state<string | null>(null);
  let editPriority = $state('normal');
  let editSecret = $state('');

  const select = 'h-9 rounded-md border border-input bg-background px-2 text-sm';

  onMount(async () => {
    forms = await loadForms().catch((e) => {
      toast.error((e as Error).message);
      return [];
    });
  });

  function replace(form: TicketForm) {
    forms = (forms ?? []).map((f) => (f.id === form.id ? form : f));
  }

  async function add() {
    if (!name.trim()) return;
    try {
      const form = await createForm(name.trim(), priority, company);
      forms = [...(forms ?? []), form];
      name = '';
      toast.success(t('tickets.webforms.added'));
    } catch (e) {
      toast.error((e as Error).message);
    }
  }

  async function copy(url: string) {
    await navigator.clipboard.writeText(url);
    toast.success(t('tickets.webforms.copied'));
  }

  async function rotate(form: TicketForm) {
    try {
      replace(await rotateForm(form.id));
      toast.success(t('tickets.webforms.rotated'));
    } catch (e) {
      toast.error((e as Error).message);
    }
  }

  function edit(form: TicketForm) {
    editing = editing === form.id ? null : form.id;
    editPriority = form.priority;
    editSecret = '';
  }

  async function save(form: TicketForm) {
    try {
      replace(await updateForm(form.id, editSecret ? { priority: editPriority, secret: editSecret } : { priority: editPriority }));
      editing = null;
      toast.success(t('tickets.webforms.saved'));
    } catch (e) {
      toast.error((e as Error).message);
    }
  }

  async function remove(form: TicketForm) {
    const ok = await confirmAction({
      title: t('tickets.webforms.deleteTitle'),
      description: t('tickets.webforms.deleteText', { name: form.name }),
      confirmLabel: t('common.delete'),
      destructive: true
    });
    if (!ok) return;
    try {
      await deleteForm(form.id);
      forms = (forms ?? []).filter((f) => f.id !== form.id);
      toast.success(t('tickets.webforms.deleted'));
    } catch (e) {
      toast.error((e as Error).message);
    }
  }

  function formState(form: TicketForm): { text: string; color: string } {
    if (form.last_error) return { text: t('tickets.webforms.state.error', { error: form.last_error }), color: 'bg-destructive' };
    if (form.last_received_at)
      return { text: t('tickets.webforms.state.ok', { date: new Date(form.last_received_at).toLocaleString(language.locale) }), color: 'bg-success' };
    return { text: t('tickets.webforms.state.never'), color: 'bg-muted-foreground/40' };
  }
</script>

<SettingsSection title={t('tickets.webforms.title')} description={t('tickets.webforms.description')}>
  {#if !forms}
    <Skeleton class="h-24 w-full" />
  {:else}
    <div class="space-y-4">
      {#if forms.length}
        <ul class="divide-y rounded-md border">
          {#each forms as form (form.id)}
            {@const s = formState(form)}
            <li class="space-y-3 p-3">
              <div class="flex flex-wrap items-center gap-3">
                <Hint text={s.text}><span class="inline-block size-2 shrink-0 rounded-full {s.color}" role="img" aria-label={s.text}></span></Hint>
                <div class="min-w-48 flex-1">
                  <p class="text-sm font-medium">
                    {form.name}
                    {#if companies.all && form.company_name}<span class="ml-1 text-xs font-normal text-muted-foreground">· {form.company_name}</span>{/if}
                    <span class="ml-1 text-xs font-normal text-muted-foreground tabular-nums">{t('tickets.webforms.count', { count: form.received_count })}</span>
                  </p>
                  <p class="truncate font-mono text-xs text-muted-foreground">{form.webhook_url}</p>
                </div>
                <div class="flex">
                  <Hint text={t('tickets.webforms.copy')}>
                    <Button variant="ghost" size="icon-sm" aria-label={t('tickets.webforms.copy')} onclick={() => copy(form.webhook_url)}><Copy /></Button>
                  </Hint>
                  <Hint text={t('tickets.webforms.rotate')}>
                    <Button variant="ghost" size="icon-sm" aria-label={t('tickets.webforms.rotate')} onclick={() => rotate(form)}><KeyRound /></Button>
                  </Hint>
                  <Hint text={t('tickets.webforms.edit')}>
                    <Button variant="ghost" size="icon-sm" aria-label={t('tickets.webforms.edit')} aria-expanded={editing === form.id} onclick={() => edit(form)}><Pencil /></Button>
                  </Hint>
                  <Hint text={t('common.delete')}>
                    <Button variant="ghost" size="icon-sm" aria-label={t('common.delete')} onclick={() => remove(form)}><Trash2 /></Button>
                  </Hint>
                </div>
              </div>
              {#if editing === form.id}
                <div class="flex flex-wrap items-end gap-2 rounded-md border bg-muted/40 p-3">
                  <div class="space-y-1.5">
                    <Label for="wf-prio-{form.id}">{t('tickets.field.priority')}</Label>
                    <select id="wf-prio-{form.id}" class={select} bind:value={editPriority}>
                      {#each PRIORITIES as p (p.value)}<option value={p.value}>{t(p.labelKey)}</option>{/each}
                    </select>
                  </div>
                  <div class="min-w-48 flex-1 space-y-1.5">
                    <div class="flex items-center gap-1.5">
                      <Label for="wf-secret-{form.id}">{t('tickets.webforms.secret')}</Label>
                      <InfoHint text={t('tickets.webforms.secretHint')} />
                    </div>
                    <Input id="wf-secret-{form.id}" type="password" autocomplete="off" class="h-9" bind:value={editSecret}
                      placeholder={form.has_secret ? t('tickets.webforms.secretSet') : ''} />
                  </div>
                  <Button variant="outline" onclick={() => save(form)}>{t('tickets.webforms.save')}</Button>
                </div>
              {/if}
            </li>
          {/each}
        </ul>
      {:else}
        <p class="text-sm text-muted-foreground">{t('tickets.webforms.empty')}</p>
      {/if}
      <div class="flex flex-wrap items-end gap-2">
        {#if companies.all}<div class="min-w-48"><CompanyField id="wf-company" bind:value={company} /></div>{/if}
        <div class="min-w-48 flex-1 space-y-1.5">
          <Label for="wf-name">{t('tickets.webforms.name')}</Label>
          <Input id="wf-name" class="h-9" bind:value={name} onkeydown={(e) => e.key === 'Enter' && add()} />
        </div>
        <div class="space-y-1.5">
          <Label for="wf-prio">{t('tickets.field.priority')}</Label>
          <select id="wf-prio" class={select} bind:value={priority}>
            {#each PRIORITIES as p (p.value)}<option value={p.value}>{t(p.labelKey)}</option>{/each}
          </select>
        </div>
        <Button variant="outline" disabled={!name.trim()} onclick={add}><Plus size={16} class="mr-1" />{t('tickets.webforms.add')}</Button>
      </div>
    </div>
  {/if}
</SettingsSection>
