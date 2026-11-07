<script lang="ts">
  import { onMount } from 'svelte';
  import { page } from '$app/state';
  import { goto } from '$app/navigation';
  import { requireUser } from '#core/auth/auth.ts';
  import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
  import PageShell from '#core/shell/PageShell.svelte';
  import Hint from '#core/design/Hint.svelte';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { t, language } from '#core/i18n/i18n.svelte.ts';
  import { companies } from '#core/shell/companies.svelte.ts';
  import { toast } from 'svelte-sonner';
  import { Copy, KeyRound, Pencil, Plus, Trash2 } from '@lucide/svelte';
  import FormSheet from '../components/FormSheet.svelte';
  import { createForm, deleteForm, loadForms, rotateToken, updateForm } from '../lib/api';
  import type { FormHook, FormsOverview } from '../types';

  /**
   * Die OpnForm-Formulare, die Leads schicken - je eines mit eigener Webhook-Adresse. Nur
   * für Administratoren: wer die Adresse kennt, kann Leads einliefern. `?formular=<id>` öffnet ein
   * Formular zum Bearbeiten (Treffer der Suche über alle Module).
   */

  let data = $state<FormsOverview | null>(null);
  let error = $state('');
  let editing = $state<FormHook | null>(null);
  let sheetOpen = $state(false);

  onMount(async () => {
    if (!(await requireUser())) return;
    await reload();
  });

  /** `?formular=<id>`: das Formular öffnen, sobald die Liste da ist - und den Parameter aus der Adresse nehmen. */
  let linked = $derived(page.url.searchParams.get('formular') ?? '');
  $effect(() => {
    const id = linked;
    if (!id || !data) return;
    const form = data.forms.find((f) => f.id === id);
    if (form) open(form);
    const url = new URL(page.url.href);
    url.searchParams.delete('formular');
    void goto(`${url.pathname}${url.search}`, { replaceState: true });
  });

  async function reload() {
    try {
      data = await loadForms();
    } catch (e) {
      error = (e as Error).message;
    }
  }

  function open(form: FormHook | null) {
    editing = form;
    sheetOpen = true;
  }

  async function save(values: Partial<FormHook> & { secret?: string }) {
    if (editing) await updateForm(editing.id, values);
    else await createForm(values);
    toast.success(t('kampagnen.form.saved'));
    await reload();
  }

  async function copy(url: string) {
    try {
      await navigator.clipboard.writeText(url);
      toast.success(t('kampagnen.form.copied'));
    } catch {
      toast.error(t('kampagnen.form.copyFailed'));
    }
  }

  async function rotate(form: FormHook) {
    const ok = await confirmAction({
      title: t('kampagnen.form.rotate.title'),
      description: t('kampagnen.form.rotate.description', { name: form.name }),
      confirmLabel: t('kampagnen.form.rotate.confirm'),
      destructive: true
    });
    if (!ok) return;
    await rotateToken(form.id);
    toast.success(t('kampagnen.form.rotated'));
    await reload();
  }

  async function remove(form: FormHook) {
    const ok = await confirmAction({
      title: t('kampagnen.form.delete.title'),
      description: t('kampagnen.form.delete.description', { name: form.name }),
      confirmLabel: t('common.delete'),
      destructive: true
    });
    if (!ok) return;
    await deleteForm(form.id);
    toast.success(t('kampagnen.form.deleted'));
    await reload();
  }

  const status = (form: FormHook) =>
    form.last_error
      ? { color: 'bg-destructive', text: form.last_error }
      : form.last_received_at
        ? { color: 'bg-success', text: t('kampagnen.form.lastReceived', { time: new Date(form.last_received_at).toLocaleString(language.locale) }) }
        : { color: 'bg-muted-foreground/40', text: t('kampagnen.form.nothingYet') };
</script>

<PageShell>
  <div class="space-y-8">
    <div class="flex flex-wrap items-center justify-between gap-3">
      <h1 class="flex items-center gap-1 text-2xl font-bold tracking-tight">{t('kampagnen.forms.title')}<InfoHint text={t('kampagnen.forms.setupHint')} /></h1>
      <Button onclick={() => open(null)}><Plus size={16} class="mr-1" />{t('kampagnen.forms.create')}</Button>
    </div>

    {#if error}
      <p class="text-sm text-destructive">{t('kampagnen.notLoaded', { error })}</p>
    {:else if !data}
      <Skeleton class="h-32 w-full" />
    {:else if !data.forms.length}
      <div class="rounded-lg border border-dashed bg-card p-4 text-sm text-muted-foreground sm:p-5">{t('kampagnen.forms.empty')}</div>
    {:else}
      <ul class="divide-y rounded-lg border bg-card">
        {#each data.forms as form (form.id)}
          {@const state = status(form)}
          <li class="flex flex-wrap items-center gap-3 px-4 py-3">
            <Hint text={state.text}>
              <span class="inline-block size-2.5 shrink-0 rounded-full {state.color}" role="img" aria-label={state.text}></span>
            </Hint>
            <div class="min-w-0 flex-1">
              <p class="font-medium">{form.name}{#if companies.all && form.company_name}<span class="ml-1 text-xs font-normal text-muted-foreground">· {form.company_name}</span>{/if}</p>
              <p class="truncate font-mono text-xs text-muted-foreground">{form.webhook_url}</p>
            </div>
            <span class="text-sm text-muted-foreground tabular-nums">{t('kampagnen.form.count', { count: form.received_count })}</span>
            <div class="flex gap-2">
              <Hint text={t('kampagnen.form.copy')}>
                <Button variant="ghost" size="icon-sm" aria-label={t('kampagnen.form.copy')} onclick={() => copy(form.webhook_url)}><Copy /></Button>
              </Hint>
              <Hint text={t('kampagnen.form.rotate.title')}>
                <Button variant="ghost" size="icon-sm" aria-label={t('kampagnen.form.rotate.title')} onclick={() => rotate(form)}><KeyRound /></Button>
              </Hint>
              <Hint text={t('kampagnen.form.edit')}>
                <Button variant="ghost" size="icon-sm" aria-label={t('kampagnen.form.edit')} onclick={() => open(form)}><Pencil /></Button>
              </Hint>
              <Hint text={t('common.delete')}>
                <Button variant="ghost" size="icon-sm" aria-label={t('common.delete')} onclick={() => remove(form)}><Trash2 /></Button>
              </Hint>
            </div>
          </li>
        {/each}
      </ul>
    {/if}
  </div>
</PageShell>

<FormSheet
  bind:open={sheetOpen}
  title={editing ? t('kampagnen.form.edit') : t('kampagnen.forms.create')}
  roles={data?.roles ?? []}
  values={editing ?? {}}
  onsave={save}
/>
