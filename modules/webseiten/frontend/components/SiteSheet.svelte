<script lang="ts">
  import * as Sheet from '#core/design/ui/sheet/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Textarea } from '#core/design/ui/textarea/index.ts';
  import ConnectionPicker from '#core/platform/connections/ConnectionPicker.svelte';
  import { Label } from '#core/design/ui/label/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import PluginInstall from './PluginInstall.svelte';
  import { loadUmamiWebsites } from '../lib/api';
  import type { Site, UmamiWebsite } from '../types';

  /**
   * Eine Seite anlegen oder bearbeiten. Die Verbindung `wordpress` (Benutzer und
   * Anwendungspasswort) liegt im Core - gewählt oder an Ort und Stelle angelegt.
   */
  interface Props {
    open: boolean;
    title: string;
    values?: Partial<Site>;
    onsave: (values: Partial<Site>) => Promise<void>;
  }

  let { open = $bindable(), title, values = {}, onsave }: Props = $props();

  let draft = $state({ name: '', url: '', connection_id: '', notes: '', umami_connection_id: '', umami_website_id: '' });
  let umamiSites = $state<UmamiWebsite[]>([]);
  let umamiError = $state('');
  let saving = $state(false);
  let error = $state('');

  $effect(() => {
    if (open) {
      draft = {
        name: values.name ?? '',
        url: values.url ?? '',
        connection_id: values.connection_id ?? '',
        notes: values.notes ?? '',
        umami_connection_id: values.umami_connection_id ?? '',
        umami_website_id: values.umami_website_id ?? ''
      };
      error = '';
    }
  });

  /** Mit der Verbindung die Websites in Umami holen - und die mit derselben Domain vorschlagen. */
  $effect(() => {
    const connection = draft.umami_connection_id;
    umamiSites = [];
    umamiError = '';
    if (!open || !connection) return;
    loadUmamiWebsites(connection, draft.url)
      .then((result) => {
        if (connection !== draft.umami_connection_id) return;
        umamiSites = result.websites;
        if (!draft.umami_website_id && result.suggested) draft.umami_website_id = result.suggested;
      })
      .catch((e) => (umamiError = (e as Error).message));
  });

  async function submit(event: SubmitEvent) {
    event.preventDefault();
    if (!draft.url.trim()) return;
    saving = true;
    error = '';
    try {
      await onsave({
        name: draft.name.trim(),
        url: draft.url.trim(),
        connection_id: draft.connection_id,
        notes: draft.notes.trim(),
        umami_connection_id: draft.umami_connection_id,
        umami_website_id: draft.umami_connection_id ? draft.umami_website_id : ''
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
      <div class="space-y-1.5">
        <Label for="site-url">{t('webseiten.field.url')}</Label>
        <Input id="site-url" bind:value={draft.url} placeholder="https://" required />
      </div>
      <div class="space-y-1.5">
        <Label for="site-name">{t('webseiten.field.name')}</Label>
        <Input id="site-name" bind:value={draft.name} placeholder={t('webseiten.field.namePlaceholder')} />
      </div>
      <!-- Wählen bringt eine eigene Beschriftung mit; ohne Verbindung nur Erreichbarkeit und Zertifikat. -->
      <!-- Antwortet unter der Adresse WordPress (oder ist eine Verbindung gewählt): das Plugin dazu. -->
      {#if open}<PluginInstall url={draft.url} connected={Boolean(draft.connection_id)} always={Boolean(draft.connection_id)} />{/if}
      <ConnectionPicker kind="wordpress" label={t('webseiten.field.connection')} bind:value={draft.connection_id} />
      <!-- Besucherzahlen: die Verbindung zu Umami und die Website darin. -->
      <ConnectionPicker kind="umami" label={t('webseiten.field.umamiConnection')} bind:value={draft.umami_connection_id} />
      {#if draft.umami_connection_id}
        <div class="space-y-1.5">
          <Label for="site-umami">{t('webseiten.field.umamiWebsite')}</Label>
          <select id="site-umami" class="h-9 w-full rounded-md border border-input bg-background px-3 text-sm" bind:value={draft.umami_website_id}>
            <option value="">{t('webseiten.field.umamiNone')}</option>
            {#each umamiSites as website (website.id)}<option value={website.id}>{website.name} · {website.domain}</option>{/each}
          </select>
          {#if umamiError}<p class="text-sm text-destructive">{umamiError}</p>{/if}
        </div>
      {/if}
      <div class="space-y-1.5">
        <Label for="site-notes">{t('webseiten.field.notes')}</Label>
        <Textarea id="site-notes" rows={3} bind:value={draft.notes} />
      </div>
      {#if error}<p class="text-sm text-destructive">{error}</p>{/if}
      <div class="flex gap-2">
        <Button type="submit" disabled={saving || !draft.url.trim()}>{t('common.save')}</Button>
        <Button type="button" variant="ghost" onclick={() => (open = false)}>{t('common.cancel')}</Button>
      </div>
    </form>
  </Sheet.Content>
</Sheet.Root>
