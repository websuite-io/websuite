<!--
  „Dokumente im Portal“ an der Organisation im CRM (Platz `crm.organization`, Kunden-Portal 1.0):
  sehen, wer das CRM sieht; freigeben und löschen, wer im CRM schreiben darf. Gilt im Unternehmen,
  in dem das Konto gerade arbeitet (unter „Alle“ mit Auswahl).
-->
<script lang="ts">
  import { toast } from 'svelte-sonner';
  import { Plus } from '@lucide/svelte';
  import Hint from '#core/design/Hint.svelte';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Card, CardContent, CardHeader, CardTitle } from '#core/design/ui/card/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { Switch } from '#core/design/ui/switch/index.ts';
  import * as Sheet from '#core/design/ui/sheet/index.ts';
  import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
  import CompanyField from '#core/shell/CompanyField.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import DocumentList from './DocumentList.svelte';
  import { deleteDocument, loadOrganizationDocuments, shareDocument, teamDocumentUrl, type PortalDocument } from './documents';

  let { organizationId }: { organizationId: string } = $props();

  let documents = $state<PortalDocument[] | null>(null);
  let mayEdit = $state(false);
  let open = $state(false);
  let saving = $state(false);
  let title = $state('');
  let adminsOnly = $state(false);
  let companyId = $state('');
  let file = $state<File | null>(null);

  async function reload() {
    try {
      const answer = await loadOrganizationDocuments(organizationId);
      documents = answer.documents;
      mayEdit = answer.may_edit;
    } catch {
      documents = null;
    }
  }

  $effect(() => {
    void organizationId;
    void reload();
  });

  function openShare() {
    title = '';
    adminsOnly = false;
    file = null;
    open = true;
  }

  async function submit(event: SubmitEvent) {
    event.preventDefault();
    if (!file || saving) return;
    saving = true;
    try {
      await shareDocument(organizationId, file, { title, admins_only: adminsOnly, company_id: companyId });
      toast.success(t('kundenportal.dokumente.team.shared'));
      open = false;
      await reload();
    } catch (e) {
      toast.error(t('kundenportal.dokumente.uploadFailed'), { description: (e as Error).message });
    } finally {
      saving = false;
    }
  }

  async function remove(document: PortalDocument) {
    const ok = await confirmAction({
      title: t('kundenportal.dokumente.deleteTitle', { name: document.title }),
      description: t('kundenportal.dokumente.deleteDescription'),
      confirmLabel: t('common.delete')
    });
    if (!ok) return;
    try {
      await deleteDocument(document.id);
      toast.success(t('kundenportal.dokumente.deleted'));
      await reload();
    } catch (e) {
      toast.error((e as Error).message);
    }
  }
</script>

{#if documents}
  <Card>
    <CardHeader class="flex flex-row items-center justify-between gap-2">
      <CardTitle class="flex items-center gap-1">
        {t('kundenportal.dokumente.team.title')}<InfoHint text={t('kundenportal.dokumente.team.hint')} />
      </CardTitle>
      {#if mayEdit}
        <Hint text={t('kundenportal.dokumente.team.share')}>
          <Button size="sm" variant="ghost" onclick={openShare} aria-label={t('kundenportal.dokumente.team.share')}><Plus size={14} /></Button>
        </Hint>
      {/if}
    </CardHeader>
    <CardContent>
      {#if documents.length === 0}
        <p class="text-sm text-muted-foreground">{t('kundenportal.dokumente.empty')}</p>
      {:else}
        <DocumentList {documents} url={teamDocumentUrl} team deletable={() => mayEdit} ondelete={remove} />
      {/if}
    </CardContent>
  </Card>
{/if}

<Sheet.Root bind:open>
  <Sheet.Content class="w-full sm:max-w-md">
    <Sheet.Header>
      <Sheet.Title>{t('kundenportal.dokumente.team.share')}</Sheet.Title>
    </Sheet.Header>
    <form class="space-y-4 p-4" onsubmit={submit}>
      <CompanyField bind:value={companyId} id="kp-doc-company" />
      <div class="space-y-1.5">
        <Label for="kp-doc-file">{t('kundenportal.dokumente.team.file')}</Label>
        <Input id="kp-doc-file" type="file" required onchange={(event) => (file = (event.currentTarget as HTMLInputElement).files?.[0] ?? null)} />
      </div>
      <div class="space-y-1.5">
        <Label for="kp-doc-title">{t('kundenportal.dokumente.team.titleField')}</Label>
        <Input id="kp-doc-title" bind:value={title} maxlength={200} placeholder={file?.name ?? ''} />
      </div>
      <div class="flex items-center gap-2">
        <Switch id="kp-doc-admins" bind:checked={adminsOnly} />
        <Label for="kp-doc-admins">{t('kundenportal.dokumente.team.adminsOnly')}</Label>
        <InfoHint text={t('kundenportal.dokumente.team.adminsOnlyHint')} />
      </div>
      <div class="flex gap-2">
        <Button type="submit" disabled={saving || !file}>{t('kundenportal.dokumente.team.share')}</Button>
        <Button type="button" variant="ghost" onclick={() => (open = false)}>{t('common.cancel')}</Button>
      </div>
    </form>
  </Sheet.Content>
</Sheet.Root>
