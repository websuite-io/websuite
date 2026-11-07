<script lang="ts">
  import RecordNumber from '#core/design/RecordNumber.svelte';
  import { onMount } from 'svelte';
  import { page } from '$app/state';
  import { goto } from '$app/navigation';
  import { requireUser } from '#core/auth/auth.ts';
  import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
  import PageShell from '#core/shell/PageShell.svelte';
  import CustomFields from '#core/design/custom-fields/CustomFields.svelte';
  import Backlinks from '#core/design/custom-fields/Backlinks.svelte';
  import ChangeHistory from '#core/design/ChangeHistory.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { toast } from 'svelte-sonner';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import Hint from '#core/design/Hint.svelte';
  import { ArrowLeft, MailCheck, Mail, Pencil, Trash2 } from '@lucide/svelte';
  import Chronicle from '../components/Chronicle.svelte';
  import ActivityComposer from '../components/ActivityComposer.svelte';
  import PhoneLink from '../components/PhoneLink.svelte';
  import StatusBadge from '../components/StatusBadge.svelte';
  import UnconfirmedDot from '../components/UnconfirmedDot.svelte';
  import RecordSheet from '../components/RecordSheet.svelte';
  import { loadContact, loadTeam, remove, update } from '../lib/api';
  import { CONTACT_FIELDS, historyLabels, payload } from '../lib/forms';
  import { personName } from '../lib/chronicle';
  import type { Activity, Contact, Organization, TeamMember } from '../types';

  let id = $derived(page.params.id ?? '');
  let contact = $state<Contact | null>(null);
  let organization = $state<Organization | null>(null);
  let activities = $state<Activity[]>([]);
  let team = $state<Map<number, TeamMember>>(new Map());
  let loading = $state(true);
  let editing = $state(false);
  /** Zählt jedes Laden - der Baustein „Änderungen“ lädt dann neu. */
  let loads = $state(0);

  onMount(async () => {
    if (!(await requireUser())) return;
    team = await loadTeam().catch(() => new Map());
  });

  $effect(() => {
    if (id) void load(id);
  });

  async function load(contactId: string) {
    loading = true;
    const result = await loadContact(contactId).catch(() => null);
    loading = false;
    if (!result) {
      contact = null;
      return;
    }
    loads += 1;
    ({ contact, organization, activities } = result);
  }

  async function save(values: Record<string, unknown>) {
    await update('crm_contacts', id, payload(CONTACT_FIELDS, values));
    await load(id);
  }

  /** Das Team bestätigt eine Adresse aus dem Portal - danach ordnet sie Mails und Formulare zu. */
  async function confirmEmail() {
    await update('crm_contacts', id, { email_unconfirmed: false });
    toast.success(t('crm.contact.emailConfirmed'));
    await load(id);
  }

  async function deleteContact() {
    if (
      !(await confirmAction({
        title: t('crm.contact.delete.title'),
        description: t('crm.contact.delete.description'),
        confirmLabel: t('common.delete'),
        destructive: true
      }))
    )
      return;
    const orgId = contact?.organization_id;
    await remove('crm_contacts', id);
    toast.success(t('crm.contact.deleted'));
    goto(orgId ? `/crm/organisation/${orgId}` : '/crm');
  }

  let name = $derived(contact ? [contact.first_name, contact.last_name].filter(Boolean).join(' ') : '');
</script>

<PageShell>
  {#if loading && !contact}
    <div class="space-y-3"><Skeleton class="h-8 w-64" /><Skeleton class="h-40 w-full" /></div>
  {:else if !contact}
    <p class="text-muted-foreground">{t('crm.contact.notFound')}</p>
  {:else}
    <div class="space-y-8">
      <div class="flex flex-wrap items-start justify-between gap-3">
        <div>
          <a href="/crm/organisation/{contact.organization_id}" class="inline-flex items-center gap-1 text-sm text-muted-foreground hover:underline">
            <ArrowLeft size={14} />{contact.organization_name}
          </a>
          <h1 class="text-2xl font-bold tracking-tight">{name}</h1>
          <p class="text-sm text-muted-foreground"><RecordNumber value={contact.display_id} />{contact.role ? ` · ${contact.role}` : ''}</p>
        </div>
        <div class="flex flex-wrap gap-2">
          <PhoneLink phone={contact} />
          {#if contact.email}
            <Button size="sm" variant="outline" href="mailto:{contact.email}"><Mail size={14} class="mr-1" />{contact.email}</Button>
            {#if contact.email_unconfirmed}
              <span class="flex items-center"><UnconfirmedDot /></span>
              <Hint text={t('crm.contact.confirmEmail')}>
                <Button size="sm" variant="ghost" onclick={confirmEmail} aria-label={t('crm.contact.confirmEmail')}><MailCheck size={14} /></Button>
              </Hint>
            {/if}
          {/if}
          <!-- Verlauf je Feld (Core 1.3.8): wer die Telefonnummer geändert hat. -->
          <ChangeHistory table="crm_contacts" {id} {name} labels={historyLabels(CONTACT_FIELDS)} version={loads} />
          <Button size="sm" variant="outline" onclick={() => (editing = true)}><Pencil size={14} class="mr-1" />{t('crm.common.edit')}</Button>
          <Button size="sm" variant="ghost" onclick={deleteContact} aria-label={t('common.delete')}><Trash2 size={14} /></Button>
        </div>
      </div>

      <div class="grid grid-cols-[minmax(0,1fr)] gap-8 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.3fr)]">
        <div class="h-fit space-y-8">
        <!-- Der Status gehört seit CRM 0.7 der Organisation; hier steht er, damit man ihn sieht. -->
        <div class="space-y-4 rounded-lg border bg-card p-4 sm:p-5">
          <h2 class="text-sm font-medium">{t('crm.field.organization')}</h2>
          {#if organization}
            <div class="flex flex-wrap items-center justify-between gap-2 text-sm">
              <a href="/crm/organisation/{organization.id}" class="font-medium hover:underline">{organization.name}</a>
              <StatusBadge status={organization.status} />
            </div>
            <p class="text-sm text-muted-foreground">
              {organization.contact_id === contact.id ? t('crm.contact.isContactPerson') : t('crm.contact.notContactPerson')}
              · {t('crm.lead.assigned', { name: organization.assigned_to_id != null ? personName(team.get(organization.assigned_to_id), t) : t('crm.person.nobody') })}
            </p>
          {/if}
          {#if contact.notes}<p class="whitespace-pre-line text-sm text-muted-foreground">{contact.notes}</p>{/if}
        </div>
        <!-- Zusatzfelder (Core 1.3.4): „Weitere Angaben“ - ohne Felder erscheint nichts. -->
        <CustomFields table="crm_contacts" row={contact} onedit={() => (editing = true)} />
        <!-- Wer über ein Verweis-Zusatzfeld hierher zeigt - ohne Verweise erscheint nichts. -->
        <Backlinks table="crm_contacts" id={contact.id} />
        </div>
        <div class="space-y-4 rounded-lg border bg-card p-4 sm:p-5">
          <h2 class="text-sm font-medium">{t('crm.chronicle.title')}</h2>
          <ActivityComposer
            organizationId={contact.organization_id}
            contactId={contact.id}
            onsaved={(a) => (activities = [a, ...activities])}
          />
          <Chronicle {activities} people={team} {loading} />
        </div>
      </div>
    </div>
  {/if}
</PageShell>

{#if contact}
  <RecordSheet bind:open={editing} title={t('crm.contact.edit')} fields={CONTACT_FIELDS} values={{ ...contact }} onsave={save} custom="crm_contacts" />
{/if}
