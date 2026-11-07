<script lang="ts">
  import * as Sheet from '#core/design/ui/sheet/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import InfoHint from '#core/design/InfoHint.svelte';
  import CompanyField from '#core/shell/CompanyField.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import type { FormHook } from '../types';

  /**
   * Ein Formular anlegen oder bearbeiten: Name, Quelle, Geheimnis aus OpnForm und - nur wenn
   * die Felder anders heissen als üblich - welches Feld welche Rolle hat. Unter „Alle“ (mehrere
   * Unternehmen, Core 1.3.5) beim Anlegen das Unternehmen, in dem seine Leads landen.
   */
  interface Props {
    open: boolean;
    title: string;
    roles: string[];
    values?: Partial<FormHook>;
    onsave: (values: Partial<FormHook> & { secret?: string; company_id?: string }) => Promise<void>;
  }

  let { open = $bindable(), title, roles, values = {}, onsave }: Props = $props();

  let draft = $state({ name: '', lead_source: '', secret: '', mapping: {} as Record<string, string>, company_id: '' });
  let saving = $state(false);
  let error = $state('');

  $effect(() => {
    if (open) {
      draft = { name: values.name ?? '', lead_source: values.lead_source ?? '', secret: '', mapping: { ...(values.mapping ?? {}) }, company_id: '' };
      error = '';
    }
  });

  async function submit(event: SubmitEvent) {
    event.preventDefault();
    if (!draft.name.trim()) return;
    saving = true;
    error = '';
    try {
      await onsave({
        name: draft.name.trim(),
        lead_source: draft.lead_source.trim(),
        // Leer gelassen: das gespeicherte Geheimnis bleibt.
        ...(draft.secret.trim() ? { secret: draft.secret.trim() } : {}),
        mapping: Object.fromEntries(Object.entries(draft.mapping).filter(([, v]) => v.trim())),
        ...(!values.id && draft.company_id ? { company_id: draft.company_id } : {})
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
      {#if !values.id}<CompanyField id="form-company" bind:value={draft.company_id} />{/if}
      <div class="space-y-1.5">
        <Label for="form-name">{t('kampagnen.form.name')}</Label>
        <Input id="form-name" bind:value={draft.name} required />
      </div>
      <div class="space-y-1.5">
        <Label for="form-source" class="flex items-center gap-1">{t('kampagnen.form.source')}<InfoHint text={t('kampagnen.form.sourceHint')} /></Label>
        <Input id="form-source" bind:value={draft.lead_source} placeholder={draft.name} />
      </div>
      <div class="space-y-1.5">
        <Label for="form-secret" class="flex items-center gap-1">{t('kampagnen.form.secret')}<InfoHint text={t('kampagnen.form.secretHint')} /></Label>
        <Input
          id="form-secret"
          type="password"
          autocomplete="off"
          bind:value={draft.secret}
          placeholder={values.has_secret ? t('kampagnen.form.secretStored') : ''}
        />
      </div>
      <div class="space-y-3 rounded-md border bg-muted/40 p-3">
        <p class="flex items-center gap-1 text-sm font-medium">{t('kampagnen.form.mapping')}<InfoHint text={t('kampagnen.form.mappingHint')} /></p>
        {#each roles as role (role)}
          <div class="space-y-1.5">
            <Label for="map-{role}">{t(`kampagnen.role.${role}`)}</Label>
            <Input id="map-{role}" bind:value={draft.mapping[role]} placeholder={t('kampagnen.form.mappingAuto')} />
          </div>
        {/each}
      </div>
      {#if error}<p class="text-sm text-destructive">{error}</p>{/if}
      <div class="flex gap-2">
        <Button type="submit" disabled={saving || !draft.name.trim()}>{t('common.save')}</Button>
        <Button type="button" variant="ghost" onclick={() => (open = false)}>{t('common.cancel')}</Button>
      </div>
    </form>
  </Sheet.Content>
</Sheet.Root>
