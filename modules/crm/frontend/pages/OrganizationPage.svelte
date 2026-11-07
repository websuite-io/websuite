<script lang="ts">
  import { formatNumber } from '#core/design/numbers.ts';
  import RecordNumber from '#core/design/RecordNumber.svelte';
  import { safeHref } from '#core/design/safeHref.ts';
  import { onMount } from 'svelte';
  import { page } from '$app/state';
  import { goto } from '$app/navigation';
  import { requireUser } from '#core/auth/auth.ts';
  import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
  import PageShell from '#core/shell/PageShell.svelte';
  import Contributions from '#core/shell/Contributions.svelte';
  import CustomFields from '#core/design/custom-fields/CustomFields.svelte';
  import Backlinks from '#core/design/custom-fields/Backlinks.svelte';
  import ChangeHistory from '#core/design/ChangeHistory.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { toast } from 'svelte-sonner';
  import { t, language } from '#core/i18n/i18n.svelte.ts';
  import { ArrowLeft, Globe, Mail, Pencil, Plus, Trash2 } from '@lucide/svelte';
  import Chronicle from '../components/Chronicle.svelte';
  import ActivityComposer from '../components/ActivityComposer.svelte';
  import PhoneLink from '../components/PhoneLink.svelte';
  import RecordSheet from '../components/RecordSheet.svelte';
  import CompanyStates from '../components/CompanyStates.svelte';
  import DuplicateHint from '../components/DuplicateHint.svelte';
  import UnconfirmedDot from '../components/UnconfirmedDot.svelte';
  import OrganizationFollowUps from '../components/OrganizationFollowUps.svelte';
  import { resolveOrganization } from '../lib/cleanData';
  import { companies } from '#core/shell/companies.svelte.ts';
  import { loadCustomerFile, type CustomerFile } from '../lib/companyStates';
  import { create, loadOrganization, loadTeam, remove, update } from '../lib/api';
  import { personName } from '../lib/chronicle';
  import { CONTACT_FIELDS, ORGANIZATION_FIELDS, historyLabels, payload } from '../lib/forms';
  import { contactPhone } from '../lib/phone';
  import { LEAD_STATUSES } from '../lib/status';
  import type { Activity, Contact, Organization, TeamMember } from '../types';

  /**
   * Eine Organisation: oben der Vertrieb - Status, Ansprechpartner, zuständig, Quelle, zuletzt
   * kontaktiert -, darunter Stammdaten, Kontakte und die ganze Chronik. Seit CRM 0.9 gibt es keine
   * Leads mehr dahinter; andere Module zeigen ihr Teil über `crm.organization` (die Herkunft aus den
   * Kampagnen) und `crm.organization.actions` (Anrufen, Frappe CRM).
   *
   * Mehrere Unternehmen (CRM 0.8): der Kopf zeigt den Stand des Unternehmens, in dem man arbeitet -
   * unter „Alle“ den des Haupt-Unternehmens; bei gemeinsamer Kundenkartei steht darunter der Status
   * je Unternehmen (`CompanyStates`).
   */

  let id = $derived(page.params.id ?? '');
  let organization = $state<Organization | null>(null);
  let contacts = $state<Contact[]>([]);
  let activities = $state<Activity[]>([]);
  let team = $state<Map<number, TeamMember>>(new Map());
  let loading = $state(true);
  /** Zählt jedes Laden - der Baustein „Änderungen“ lädt dann neu. */
  let loads = $state(0);

  let editing = $state(false);
  let addingContact = $state(false);
  let source = $state('');

  let customerFile = $state<CustomerFile>('shared');

  onMount(async () => {
    if (!(await requireUser())) return;
    team = await loadTeam().catch(() => new Map());
    customerFile = await loadCustomerFile();
  });

  $effect(() => companies.ensure());
  /** Unter „Alle“ bei gemeinsamer Kartei: wessen Status der Kopf zeigt (das Haupt-Unternehmen). */
  let statusLabel = $derived(
    companies.all && customerFile === 'shared' && companies.home
      ? t('crm.states.statusFor', { company: companies.byId(companies.home)?.name ?? '' })
      : t('crm.field.status')
  );

  $effect(() => {
    if (id) void load(id);
  });

  async function load(orgId: string) {
    loading = true;
    const result = await loadOrganization(orgId).catch((e) => {
      toast.error(t('crm.common.notLoaded', { error: (e as Error).message }));
      return null;
    });
    if (!result) {
      // Zusammengeführt (CRM 0.8): die alte Kennung führt zur Organisation, in der sie aufging.
      const moved = await resolveOrganization(orgId);
      if (moved && moved !== orgId) {
        goto(`/crm/organisation/${moved}`, { replaceState: true });
        return;
      }
      loading = false;
      organization = null;
      return;
    }
    loading = false;
    loads += 1;
    ({ organization, contacts, activities } = result);
    source = organization.source;
  }

  let contact = $derived(contacts.find((c) => c.id === organization?.contact_id) ?? null);

  /** Ein Feld des Vertriebs ändern - die Chronik schreibt der Server, darum neu laden. */
  async function change(patch: Record<string, unknown>) {
    try {
      await update('crm_organizations', id, patch);
      await load(id);
    } catch (e) {
      toast.error(t('crm.common.notChanged', { error: (e as Error).message }));
    }
  }

  function saveSource() {
    if (organization && source.trim() !== organization.source) void change({ source: source.trim() });
  }

  async function saveOrganization(values: Record<string, unknown>) {
    await update('crm_organizations', id, payload(ORGANIZATION_FIELDS, values));
    await load(id);
  }

  async function saveContact(values: Record<string, unknown>) {
    await create('crm_contacts', { ...payload(CONTACT_FIELDS, values), organization_id: id });
    await load(id);
  }

  async function deleteOrganization() {
    if (
      !(await confirmAction({
        title: t('crm.organization.delete.title'),
        description: t('crm.organization.delete.description', { name: organization?.name ?? '' }),
        confirmLabel: t('common.delete'),
        destructive: true
      }))
    )
      return;
    await remove('crm_organizations', id);
    toast.success(t('crm.organization.deleted'));
    goto('/crm');
  }

  const contactName = (c: Contact) => [c.first_name, c.last_name].filter(Boolean).join(' ') || formatNumber(c.display_id);

  function date(iso: string | null) {
    return iso ? new Date(iso).toLocaleString(language.locale, { dateStyle: 'medium', timeStyle: 'short' }) : t('crm.lead.never');
  }

  const selectClass = 'h-9 w-full rounded-md border border-input bg-background px-2 text-sm';
</script>

<PageShell>
  {#if loading && !organization}
    <div class="space-y-3"><Skeleton class="h-8 w-64" /><Skeleton class="h-40 w-full" /></div>
  {:else if !organization}
    <p class="text-muted-foreground">{t('crm.organization.notFound')} <a href="/crm" class="underline">{t('crm.common.toList')}</a></p>
  {:else}
    <div class="space-y-8">
      <div class="space-y-3">
        <a href="/crm" class="inline-flex items-center gap-1 text-sm text-muted-foreground hover:underline">
          <ArrowLeft size={14} />{t('crm.organizations.title')}
        </a>
        <div class="flex flex-wrap items-start justify-between gap-3">
          <div class="space-y-1">
            <h1 class="text-2xl font-bold tracking-tight">{organization.name}</h1>
            <p class="text-sm text-muted-foreground">
              <RecordNumber value={organization.display_id} />{organization.kind ? ` · ${organization.kind}` : ''}{organization.industry ? ` · ${organization.industry}` : ''}
            </p>
          </div>
          <div class="flex flex-wrap items-center gap-2">
            <PhoneLink phone={contactPhone(organization)} big />
            {#if contact?.email || organization.email}
              <Hint text={t('crm.field.email')}>
                <Button variant="ghost" size="icon" href="mailto:{contact?.email || organization.email}" aria-label={t('crm.field.email')}><Mail size={16} /></Button>
              </Hint>
            {/if}
            <!-- Platz für Erweiterungen an der Organisation (Anrufen, Frappe CRM). -->
            <Contributions name="crm.organization.actions" props={{ organizationId: id }} />
            <!-- Verlauf je Feld (Core 1.3.8): wer was wann geändert hat. -->
            <ChangeHistory table="crm_organizations" {id} name={organization.name} labels={historyLabels(ORGANIZATION_FIELDS)} version={loads} />
            <Hint text={t('crm.common.edit')}>
              <Button variant="ghost" size="icon" onclick={() => (editing = true)} aria-label={t('crm.common.edit')}><Pencil size={16} /></Button>
            </Hint>
            <Hint text={t('common.delete')}>
              <Button variant="ghost" size="icon" onclick={deleteOrganization} aria-label={t('common.delete')}><Trash2 size={16} /></Button>
            </Hint>
          </div>
        </div>
      </div>

      <!-- Der Vertrieb: was vorher am Lead stand. -->
      <div class="grid gap-4 rounded-lg border bg-card p-4 sm:grid-cols-2 sm:p-5 lg:grid-cols-5">
        <div class="space-y-1.5">
          <Label for="org-status">{statusLabel}</Label>
          <select id="org-status" class={selectClass} value={organization.status} onchange={(e) => change({ status: e.currentTarget.value })}>
            <!-- Gemeinsame Kartei: in diesem Unternehmen noch ohne Status. -->
            {#if !organization.status}<option value="">{t('crm.status.none')}</option>{/if}
            {#each LEAD_STATUSES as status (status.value)}<option value={status.value}>{t(status.labelKey)}</option>{/each}
          </select>
        </div>
        <div class="space-y-1.5">
          <Label for="org-contact">{t('crm.field.contactPerson')}</Label>
          <select
            id="org-contact"
            class={selectClass}
            value={organization.contact_id ?? ''}
            onchange={(e) => change({ contact_id: e.currentTarget.value || null })}
          >
            <option value="">{t('crm.form.noContact')}</option>
            {#each contacts as c (c.id)}<option value={c.id}>{contactName(c)}{c.role ? ` · ${c.role}` : ''}</option>{/each}
          </select>
        </div>
        <div class="space-y-1.5">
          <Label for="org-assigned">{t('crm.field.assignedTo')}</Label>
          <select
            id="org-assigned"
            class={selectClass}
            value={organization.assigned_to_id != null ? String(organization.assigned_to_id) : ''}
            onchange={(e) => change({ assigned_to_id: e.currentTarget.value || null })}
          >
            <option value="">{t('crm.form.nobody')}</option>
            {#each [...team.values()] as member (member.id)}<option value={String(member.id)}>{personName(member, t)}</option>{/each}
          </select>
        </div>
        <div class="space-y-1.5">
          <Label for="org-source">{t('crm.field.source')}</Label>
          <Input
            id="org-source"
            bind:value={source}
            onblur={saveSource}
            onkeydown={(e: KeyboardEvent) => e.key === 'Enter' && (e.currentTarget as HTMLInputElement).blur()}
          />
        </div>
        <div class="space-y-1.5">
          <Label>{t('crm.leads.lastContacted')}</Label>
          <p class="flex h-9 items-center text-sm">{date(organization.last_contacted_at)}</p>
        </div>
      </div>

      <!-- Mögliche Dubletten (CRM 0.8) - ohne Treffer erscheint nichts. -->
      <DuplicateHint organizationId={id} {team} onmerged={(target) => (target === id ? void load(id) : goto(`/crm/organisation/${target}`))} />

      <!-- Der Status je Unternehmen - nur unter „Alle“ bei gemeinsamer Kundenkartei (CRM 0.8). -->
      <CompanyStates organizationId={id} version={organization} onchanged={() => void load(id)} />

      <div class="grid grid-cols-[minmax(0,1fr)] gap-8 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.3fr)]">
        <div class="space-y-8">
          <div class="space-y-4 rounded-lg border bg-card p-4 sm:p-5">
            <h2 class="text-sm font-medium">{t('crm.organization.details')}</h2>
            <div class="space-y-1 text-sm">
              {#if organization.street || organization.city}
                <p>{organization.street}<br />{organization.postal_code} {organization.city}{organization.country ? `, ${organization.country}` : ''}</p>
              {/if}
              {#if organization.website}
                <p><a class="inline-flex items-center gap-1 text-primary hover:underline" href={safeHref(organization.website)} target="_blank" rel="noopener noreferrer"><Globe size={14} />{organization.website}</a></p>
              {/if}
              {#if organization.email}
                <p><a class="text-primary hover:underline" href="mailto:{organization.email}">{organization.email}</a></p>
              {/if}
              <PhoneLink phone={organization} />
              {#if organization.notes}<p class="whitespace-pre-line pt-2 text-muted-foreground">{organization.notes}</p>{/if}
            </div>
          </div>

          <!-- Wiedervorlagen (CRM 0.8) - erledigt steht in der Chronik, darum danach neu laden. -->
          <OrganizationFollowUps organizationId={id} {contacts} {team} onchanged={() => void load(id)} />

          <!-- Zusatzfelder (Core 1.3.4): „Weitere Angaben“ - ohne Felder erscheint nichts. -->
          <CustomFields table="crm_organizations" row={organization} onedit={() => (editing = true)} />
          <!-- Wer über ein Verweis-Zusatzfeld hierher zeigt - ohne Verweise erscheint nichts. -->
          <Backlinks table="crm_organizations" id={organization.id} />

          <div class="space-y-4 rounded-lg border bg-card p-4 sm:p-5">
            <div class="flex items-center justify-between gap-2">
              <h2 class="text-sm font-medium">{t('crm.organization.contacts', { count: contacts.length })}</h2>
              <Hint text={t('crm.contact.create')}>
                <Button size="icon" variant="ghost" onclick={() => (addingContact = true)} aria-label={t('crm.contact.create')}><Plus size={16} /></Button>
              </Hint>
            </div>
            {#if contacts.length === 0}
              <p class="text-sm text-muted-foreground">{t('crm.organization.noContacts')}</p>
            {:else}
              <ul class="divide-y text-sm">
                {#each contacts as c (c.id)}
                  <li class="flex flex-wrap items-center justify-between gap-2 py-2">
                    <div>
                      <span class="flex items-center gap-2">
                        <a href="/crm/kontakt/{c.id}" class="font-medium hover:underline">{contactName(c)}</a>
                        {#if c.email && c.email_unconfirmed}<UnconfirmedDot />{/if}
                      </span>
                      <div class="text-xs text-muted-foreground">
                        {c.role || formatNumber(c.display_id)}{c.id === organization.contact_id ? ` · ${t('crm.field.contactPerson')}` : ''}
                      </div>
                    </div>
                    <PhoneLink phone={c} />
                  </li>
                {/each}
              </ul>
            {/if}
          </div>
          <!-- Was andere Module zur Organisation beitragen, etwa die Tickets - das CRM kennt sie nicht. -->
          <Contributions name="crm.organization" props={{ organizationId: id }} />
        </div>

        <div class="h-fit space-y-4 rounded-lg border bg-card p-4 sm:p-5">
          <h2 class="text-sm font-medium">{t('crm.chronicle.title')}</h2>
          <ActivityComposer
            organizationId={id}
            contactId={organization.contact_id}
            onsaved={(a) => (activities = [a, ...activities])}
          />
          <Chronicle {activities} people={team} {loading} />
        </div>
      </div>
    </div>
  {/if}
</PageShell>

{#if organization}
  <RecordSheet bind:open={editing} title={t('crm.organization.edit')} fields={ORGANIZATION_FIELDS} values={{ ...organization }} onsave={saveOrganization} custom="crm_organizations" />
  <RecordSheet bind:open={addingContact} title={t('crm.contact.create')} fields={CONTACT_FIELDS} values={{}} onsave={saveContact} custom="crm_contacts" />
{/if}
