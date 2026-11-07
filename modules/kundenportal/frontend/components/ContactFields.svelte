<!--
  Die Felder eines Ansprechpartners im Portal (0.5) - für die Vorgabe (Einstellungen des CRM) und
  je Organisation (Sheet an der Organisation). Geprüft wird am Server (`backend/contact.py`); das
  Foto ist das Profilbild eines Kontos des Teams.
-->
<script lang="ts">
  import InfoHint from '#core/design/InfoHint.svelte';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import * as Select from '#core/design/ui/select/index.ts';
  import { Textarea } from '#core/design/ui/textarea/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import type { ContactTeamChoice, ContactValues } from '../types';

  let { values = $bindable(), team, idPrefix }: { values: ContactValues; team: ContactTeamChoice[]; idPrefix: string } = $props();

  const NONE = 'none';
  const photoValue = $derived(values.photo_user_id === null ? NONE : String(values.photo_user_id));
  const photoLabel = $derived(team.find((member) => member.id === values.photo_user_id)?.name ?? t('kundenportal.contact.photoNone'));
</script>

<div class="grid gap-4 sm:grid-cols-2">
  <div class="space-y-1.5">
    <Label for="{idPrefix}-name">{t('kundenportal.contact.name')}</Label>
    <Input id="{idPrefix}-name" bind:value={values.name} maxlength={150} autocomplete="off" />
  </div>
  <div class="space-y-1.5">
    <Label for="{idPrefix}-role">{t('kundenportal.contact.role')}</Label>
    <Input id="{idPrefix}-role" bind:value={values.role} maxlength={150} autocomplete="off" />
  </div>
  <div class="space-y-1.5">
    <div class="flex items-center gap-1.5">
      <Label for="{idPrefix}-phone">{t('kundenportal.contact.phone')}</Label>
      <InfoHint text={t('kundenportal.contact.phoneHint')} />
    </div>
    <Input id="{idPrefix}-phone" type="tel" bind:value={values.phone} maxlength={40} placeholder="+49 30 1234567" autocomplete="off" />
  </div>
  <div class="space-y-1.5">
    <div class="flex items-center gap-1.5">
      <Label for="{idPrefix}-whatsapp">{t('kundenportal.contact.whatsappNumber')}</Label>
      <InfoHint text={t('kundenportal.contact.whatsappNumberHint')} />
    </div>
    <Input id="{idPrefix}-whatsapp" type="tel" bind:value={values.whatsapp} maxlength={40} placeholder={values.phone || '+49 151 12345678'} autocomplete="off" />
  </div>
  <div class="space-y-1.5">
    <Label for="{idPrefix}-email">{t('kundenportal.contact.email')}</Label>
    <Input id="{idPrefix}-email" type="email" bind:value={values.email} maxlength={254} autocomplete="off" />
  </div>
  <div class="space-y-1.5">
    <div class="flex items-center gap-1.5">
      <Label for="{idPrefix}-photo">{t('kundenportal.contact.photo')}</Label>
      <InfoHint text={t('kundenportal.contact.photoHint')} />
    </div>
    <Select.Root
      type="single"
      value={photoValue}
      onValueChange={(value) => (values.photo_user_id = !value || value === NONE ? null : Number(value))}
    >
      <Select.Trigger id="{idPrefix}-photo" class="w-full">{photoLabel}</Select.Trigger>
      <Select.Content>
        <Select.Item value={NONE}>{t('kundenportal.contact.photoNone')}</Select.Item>
        {#each team as member (member.id)}
          <Select.Item value={String(member.id)}>{member.name}{member.photo ? '' : ` · ${t('kundenportal.contact.photoMissing')}`}</Select.Item>
        {/each}
      </Select.Content>
    </Select.Root>
  </div>
  <div class="space-y-1.5 sm:col-span-2">
    <div class="flex items-center gap-1.5">
      <Label for="{idPrefix}-text">{t('kundenportal.contact.whatsappText')}</Label>
      <InfoHint text={t('kundenportal.contact.whatsappTextHint')} />
    </div>
    <Textarea id="{idPrefix}-text" bind:value={values.whatsapp_text} maxlength={500} rows={2} />
  </div>
</div>
