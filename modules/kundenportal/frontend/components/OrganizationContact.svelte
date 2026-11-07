<!--
  „Ansprechpartner im Portal“ an der Organisation im CRM (Kunden-Portal 0.5): wen der Kunde dieser
  Organisation im Portal sieht - die Vorgabe oder einen eigenen. Sehen kann es, wer das CRM sieht;
  ändern, wer im CRM schreiben darf (`can_edit`, geprüft am Server). Je Unternehmen (Core 1.3.5,
  Stufe 4): das gewählte; unter „Alle“ wählt man es hier (`CompanyField`).
-->
<script lang="ts">
  import { toast } from 'svelte-sonner';
  import Hint from '#core/design/Hint.svelte';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import * as Sheet from '#core/design/ui/sheet/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { Pencil } from '@lucide/svelte';
  import CompanyField from '#core/shell/CompanyField.svelte';
  import { deleteOrganizationContact, loadOrganizationContact, saveOrganizationContact, type OrganizationContactState } from '../lib/api';
  import { contactValues, draftCard, emptyContact } from '../lib/contact';
  import type { ContactValues } from '../types';
  import ContactCard from './ContactCard.svelte';
  import ContactFields from './ContactFields.svelte';

  let { organizationId }: { organizationId: string } = $props();

  let current = $state<OrganizationContactState | null>(null);
  let open = $state(false);
  let values = $state<ContactValues>(emptyContact());
  let busy = $state(false);
  /** Unter „Alle“: wessen Ansprechpartner - sonst leer, dann gilt das gewählte Unternehmen. */
  let companyId = $state('');

  $effect(() => {
    const id = organizationId;
    loadOrganizationContact(id, companyId)
      .then((result) => (current = result))
      .catch(() => (current = null));
  });

  const photo = $derived(current?.team.find((member) => member.id === values.photo_user_id)?.photo ?? null);
  const preview = $derived(draftCard(values, photo));

  function edit() {
    values = current?.own ? contactValues(current.own) : emptyContact();
    open = true;
  }

  async function save(event: SubmitEvent) {
    event.preventDefault();
    busy = true;
    try {
      current = await saveOrganizationContact(organizationId, $state.snapshot(values), current?.company_id ?? companyId);
      open = false;
      toast.success(t('kundenportal.contact.saved'));
    } catch (e) {
      toast.error(t('kundenportal.contact.saveFailed'), { description: (e as Error).message });
    } finally {
      busy = false;
    }
  }

  async function useDefault() {
    busy = true;
    try {
      current = await deleteOrganizationContact(organizationId, current?.company_id ?? companyId);
      open = false;
      toast.success(t('kundenportal.contact.reset'));
    } catch (e) {
      toast.error(t('kundenportal.contact.saveFailed'), { description: (e as Error).message });
    } finally {
      busy = false;
    }
  }
</script>

{#if current}
  <div class="space-y-4 rounded-lg border bg-card p-4 sm:p-5">
    <div class="flex items-center justify-between gap-2">
      <h3 class="flex items-center gap-1.5 text-sm font-medium">
        {t('kundenportal.contact.organizationTitle')}<InfoHint text={t('kundenportal.contact.organizationHint')} />
      </h3>
      {#if current.can_edit}
        <Hint text={t('kundenportal.contact.edit')}>
          <Button size="icon" variant="ghost" onclick={edit} aria-label={t('kundenportal.contact.edit')}><Pencil size={16} /></Button>
        </Hint>
      {/if}
    </div>
    <CompanyField bind:value={companyId} id="kp-org-contact-company" />
    {#if !current.active}
      <p class="text-sm text-muted-foreground">{t('kundenportal.contact.off')}</p>
    {:else if current.shown}
      <div class="space-y-1.5">
        <ContactCard contact={current.shown} title={false} />
        <p class="text-xs text-muted-foreground">{current.shown.own ? t('kundenportal.contact.ownLabel') : t('kundenportal.contact.defaultLabel')}</p>
      </div>
    {:else}
      <p class="text-sm text-muted-foreground">{t('kundenportal.contact.none')}</p>
    {/if}
  </div>

  <Sheet.Root bind:open>
    <Sheet.Content side="right" class="w-full overflow-y-auto sm:max-w-lg">
      <Sheet.Header>
        <Sheet.Title class="flex items-center gap-1">{t('kundenportal.contact.organizationTitle')}<InfoHint text={t('kundenportal.contact.organizationHint')} /></Sheet.Title>
      </Sheet.Header>
      <form class="space-y-4 px-4 pb-6" onsubmit={save}>
        <ContactFields bind:values team={current.team} idPrefix="kp-org-contact" />
        {#if preview.name}
          <div class="space-y-1.5">
            <p class="text-xs text-muted-foreground">{t('kundenportal.contact.preview')}</p>
            <ContactCard contact={preview} />
          </div>
        {/if}
        <div class="flex flex-wrap gap-2">
          <Button type="submit" disabled={busy || !values.name.trim()}>{t('kundenportal.contact.save')}</Button>
          {#if current.own}
            <Button type="button" variant="outline" disabled={busy} onclick={useDefault}>{t('kundenportal.contact.useDefault')}</Button>
          {/if}
          <Button type="button" variant="ghost" onclick={() => (open = false)}>{t('common.cancel')}</Button>
        </div>
      </form>
    </Sheet.Content>
  </Sheet.Root>
{/if}
