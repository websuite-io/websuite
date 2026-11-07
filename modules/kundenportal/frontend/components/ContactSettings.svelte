<!--
  „Ansprechpartner im Portal“ (Kunden-Portal 0.5) - ein Abschnitt in CRM → Einstellungen →
  Kunden-Portal, nur für Admins: die Vorgabe für alle Kunden, der Schalter für die Karte und daneben
  die Vorschau. Je Organisation abweichend: an der Organisation im CRM (`OrganizationContact.svelte`).
  Je Unternehmen (Core 1.3.5, Stufe 4): das gewählte; unter „Alle“ wählt man es hier (`CompanyField`).
-->
<script lang="ts">
  import { toast } from 'svelte-sonner';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { Switch } from '#core/design/ui/switch/index.ts';
  import SettingsSection from '#core/platform/SettingsSection.svelte';
  import CompanyField from '#core/shell/CompanyField.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { loadDefaultContact, saveDefaultContact } from '../lib/api';
  import { contactValues, draftCard, emptyContact } from '../lib/contact';
  import type { ContactTeamChoice, ContactValues } from '../types';
  import ContactCard from './ContactCard.svelte';
  import ContactFields from './ContactFields.svelte';

  let values = $state<ContactValues>(emptyContact());
  let active = $state(false);
  let team = $state<ContactTeamChoice[]>([]);
  /** Was gespeichert ist - daran misst sich „geändert“. */
  let saved = $state('');
  let loaded = $state(false);
  let busy = $state(false);
  /** Unter „Alle“: wessen Vorgabe - sonst leer, dann gilt das gewählte Unternehmen. */
  let companyId = $state('');

  const snapshot = () => JSON.stringify({ ...$state.snapshot(values), active });
  const dirty = $derived(loaded && JSON.stringify({ ...values, active }) !== saved);
  const photo = $derived(team.find((member) => member.id === values.photo_user_id)?.photo ?? null);
  const preview = $derived(draftCard(values, photo));

  function take(result: Awaited<ReturnType<typeof loadDefaultContact>>) {
    values = contactValues(result.contact);
    active = result.contact.active;
    team = result.team;
    saved = snapshot();
  }

  $effect(() => {
    const id = companyId;
    loadDefaultContact(id)
      .then((result) => {
        take(result);
        loaded = true;
      })
      .catch((e) => toast.error((e as Error).message));
  });

  async function save(event: SubmitEvent) {
    event.preventDefault();
    busy = true;
    try {
      take(await saveDefaultContact({ ...$state.snapshot(values), active }, companyId));
      toast.success(t('kundenportal.contact.saved'));
    } catch (e) {
      toast.error(t('kundenportal.contact.saveFailed'), { description: (e as Error).message });
    } finally {
      busy = false;
    }
  }

  function discard() {
    const old = JSON.parse(saved) as ContactValues & { active: boolean };
    values = contactValues(old);
    active = old.active;
  }
</script>

<SettingsSection title={t('kundenportal.contact.settingsTitle')} description={t('kundenportal.contact.settingsHint')} {dirty} ondiscard={discard}>
  {#if !loaded}
    <Skeleton class="h-48 w-full" />
  {:else}
    <form class="space-y-4" onsubmit={save}>
      <CompanyField bind:value={companyId} id="kp-contact-company" />
      <div class="flex items-center gap-2">
        <Switch id="kp-contact-active" bind:checked={active} />
        <Label for="kp-contact-active">{t('kundenportal.contact.active')}</Label>
      </div>
      <div class="grid gap-4 lg:grid-cols-[minmax(0,1fr)_16rem]">
        <ContactFields bind:values {team} idPrefix="kp-contact" />
        <div class="space-y-1.5">
          <p class="text-xs text-muted-foreground">{t('kundenportal.contact.preview')}</p>
          {#if preview.name}
            <div class={active ? '' : 'opacity-50'}><ContactCard contact={preview} /></div>
          {:else}
            <div class="rounded-md border border-dashed p-3 text-sm text-muted-foreground">{t('kundenportal.contact.previewEmpty')}</div>
          {/if}
        </div>
      </div>
      <Button type="submit" disabled={busy || !dirty}>{t('kundenportal.contact.save')}</Button>
    </form>
  {/if}
</SettingsSection>
