<!--
  „Neues Anliegen“ - von der Übersicht und von der Seite „Anliegen“ aus. Felder von Erweiterungen
  (etwa die Wahl des Projekts) kommen über den Platz `kundenportal.portal.newRequest`.
-->
<script lang="ts">
  import { formatNumber } from '#core/design/numbers.ts';
  import { goto } from '$app/navigation';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import * as Sheet from '#core/design/ui/sheet/index.ts';
  import { Textarea } from '#core/design/ui/textarea/index.ts';
  import FilePicker from '#core/design/FilePicker.svelte';
  import Contributions from '#core/shell/Contributions.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { toast } from 'svelte-sonner';
  import { createTicket, uploadAttachments } from '../lib/api';

  /** `prefill`: Betreff und Beschreibung beim Öffnen (etwa aus dem Chat der KI) - sonst leer. */
  let { open = $bindable(false), prefill = null }: { open?: boolean; prefill?: { title: string; description: string } | null } =
    $props();

  let draft = $state({ title: '', description: '' });
  /** Was Felder von Erweiterungen beitragen (`project_id` …) - geht mit dem Anliegen an den Server. */
  let extra = $state<Record<string, string>>({});
  let files = $state<File[]>([]);
  let saving = $state(false);
  let error = $state('');

  // Jedes Öffnen beginnt leer - oder mit dem, was mitkommt.
  $effect(() => {
    if (!open) return;
    draft = { title: prefill?.title ?? '', description: prefill?.description ?? '' };
    extra = {};
    files = [];
    error = '';
  });

  async function submit(event: SubmitEvent) {
    event.preventDefault();
    saving = true;
    error = '';
    try {
      const ticket = await createTicket(draft.title, draft.description, extra);
      if (files.length) {
        // Das Anliegen steht schon - scheitert eine Datei, sagt der Toast es, und es geht trotzdem weiter.
        await uploadAttachments(ticket.id, files).catch((e) => toast.error((e as Error).message));
        files = [];
      }
      open = false;
      toast.success(t('kundenportal.portal.created', { number: formatNumber(ticket.number) }));
      goto(`/kundenportal/ticket/${ticket.id}`);
    } catch (e) {
      error = (e as Error).message;
    } finally {
      saving = false;
    }
  }
</script>

<Sheet.Root bind:open>
  <Sheet.Content side="right" class="w-full overflow-y-auto sm:max-w-md">
    <Sheet.Header><Sheet.Title>{t('kundenportal.portal.new')}</Sheet.Title></Sheet.Header>
    <form class="space-y-4 px-4 pb-6" onsubmit={submit}>
      <div class="space-y-1.5">
        <Label for="portal-title">{t('kundenportal.portal.subject')}</Label>
        <Input id="portal-title" bind:value={draft.title} required />
      </div>
      <!-- Felder von Erweiterungen, etwa die Wahl des Projekts - sie schreiben in `extra`. -->
      {#key open}<Contributions name="kundenportal.portal.newRequest" props={{ values: extra }} />{/key}
      <div class="space-y-1.5">
        <Label for="portal-description">{t('kundenportal.portal.message')}</Label>
        <Textarea id="portal-description" rows={8} bind:value={draft.description} />
        <FilePicker bind:files disabled={saving} ontoolarge={(message) => toast.error(message)} />
      </div>
      {#if error}<p class="text-sm text-destructive">{error}</p>{/if}
      <div class="flex gap-2">
        <Button type="submit" disabled={saving || !draft.title.trim()}>{t('kundenportal.portal.send')}</Button>
        <Button type="button" variant="ghost" onclick={() => (open = false)}>{t('common.cancel')}</Button>
      </div>
    </form>
  </Sheet.Content>
</Sheet.Root>
