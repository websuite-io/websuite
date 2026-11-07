<script lang="ts">
  import RecordNumber from '#core/design/RecordNumber.svelte';
  import * as Sheet from '#core/design/ui/sheet/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { Switch } from '#core/design/ui/switch/index.ts';
  import { Textarea } from '#core/design/ui/textarea/index.ts';
  import InfoHint from '#core/design/InfoHint.svelte';
  import Contributions from '#core/shell/Contributions.svelte';
  import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
  import { t, language } from '#core/i18n/i18n.svelte.ts';
  import CustomFields from '#core/design/custom-fields/CustomFields.svelte';
  import { customPayload, customValues } from '#core/api/customFields.ts';
  import CompanyField from '#core/shell/CompanyField.svelte';
  import { toast } from 'svelte-sonner';
  import { createService, deleteService, loadContacts, loadProducts, loadTeam, searchOrganizations, updateService } from '../lib/api';
  import { BILLINGS, PAYMENT_STATUSES, STATUSES, formatMoney, installmentAmount, personName, withProductDefaults } from '../lib/billing';
  import type { Contact, OrganizationChoice, Product, Service, TeamMember } from '../types';

  /**
   * Eine Leistung anlegen, ändern oder löschen. Mit `service` wird geändert, sonst angelegt.
   * Kommt der Aufruf von der Seite einer Organisation, steht sie fest (`organization`).
   * Ein gewähltes Produkt füllt Bezeichnung, Preis und Zahlungsart, solange dort nichts steht.
   * Die Rechnungen zur Leistung wählt ein Beitrag (Platz `leistungen.service.invoices`, etwa die
   * Buchhaltung); er bekommt `organizationId`, `companyId` (nur Rechnungen dieses Unternehmens) und `values` und schreibt in `values.numbers`, das Speichern schickt sie mit. Ohne Beitrag
   * steht dort nichts, und die Nummern bleiben, wie sie sind.
   * Das Projekt der Leistung wählt ebenso ein Beitrag (Platz `leistungen.service.project`, das Modul
   * Projekte) über `values.project_id`; ohne Beitrag bleibt es, wie es ist. Beide Plätze erscheinen
   * erst mit einer Organisation, und eine andere Organisation leert beide.
   * Unten die Zusatzfelder (Core 1.3.4, `leistungen_services`) - geschickt wird nur, was sich geändert hat.
   * Unter „Alle“ (mehrere Unternehmen, Core 1.3.5) wählt man beim Anlegen das Unternehmen; sonst gilt das gewählte.
   */
  interface Props {
    open: boolean;
    service?: Service | null;
    organization?: { id: string; name: string } | null;
    onsaved?: (service: Service) => void;
    ondeleted?: (id: string) => void;
  }

  let { open = $bindable(), service = null, organization = null, onsaved, ondeleted }: Props = $props();

  const empty = () => ({
    organization_id: '', organization_name: '', contact_id: '', product_id: '', title: '', price: '',
    billing: 'one_time', installments: '', sold_on: '', sold_by: '', start_date: '', end_date: '',
    notice_months: '', status: 'active', payment_status: '', external_ref: '', portal_visible: true, notes: '', company_id: ''
  });

  let draft = $state(empty());
  /** Die Rechnungen zur Leistung - der Beitrag am Platz `leistungen.service.invoices` ändert sie. */
  let invoices = $state<{ numbers: string[] }>({ numbers: [] });
  /** Das Projekt der Leistung - der Beitrag am Platz `leistungen.service.project` ändert es. */
  let project = $state<{ project_id: string }>({ project_id: '' });
  /** Die Zusatzfelder (`x_…`) - der Entwurf, den `<CustomFields editable>` füllt. */
  let custom = $state<Record<string, unknown>>({});
  /** Hat jemand die Zahlungsart selbst gewählt? Dann überschreibt ein Produkt sie nicht. */
  let billingTouched = $state(false);
  let products = $state<Product[]>([]);
  let team = $state<Map<number, TeamMember>>(new Map());
  let contacts = $state<Contact[]>([]);
  let query = $state('');
  let found = $state<OrganizationChoice[]>([]);
  let saving = $state(false);

  $effect(() => {
    if (!open) return;
    const s = service;
    draft = s
      ? {
          organization_id: s.organization_id, organization_name: s.organization_name, contact_id: s.contact_id ?? '',
          product_id: s.product_id ?? '', title: s.title, price: s.price_net ?? '', billing: s.billing,
          installments: s.installments != null ? String(s.installments) : '', sold_on: s.sold_on ?? '',
          sold_by: s.sold_by_id != null ? String(s.sold_by_id) : '', start_date: s.start_date ?? '', end_date: s.end_date ?? '',
          notice_months: s.notice_months != null ? String(s.notice_months) : '', status: s.status,
          payment_status: s.payment_status, external_ref: s.external_ref, portal_visible: s.portal_visible, notes: s.notes,
          company_id: ''
        }
      : { ...empty(), organization_id: organization?.id ?? '', organization_name: organization?.name ?? '' };
    invoices = { numbers: [...(s?.invoice_numbers ?? [])] };
    project = { project_id: s?.project_id ?? '' };
    custom = customValues(s);
    billingTouched = !!s;
    query = '';
    found = [];
    loadProducts()
      .then((rows) => (products = rows))
      .catch(() => (products = []));
    loadTeam()
      .then((m) => (team = m))
      .catch(() => {});
  });

  /** Die Kontakte der gewählten Organisation. */
  $effect(() => {
    const id = draft.organization_id;
    if (!open || !id) {
      contacts = [];
      return;
    }
    loadContacts(id)
      .then((rows) => {
        if (id === draft.organization_id) contacts = rows;
      })
      .catch(() => (contacts = []));
  });

  /** Organisation suchen, sobald zwei Zeichen da sind. */
  $effect(() => {
    const text = query.trim();
    if (text.length < 2) {
      found = [];
      return;
    }
    const timer = setTimeout(() => {
      searchOrganizations(text)
        .then((rows) => {
          if (text === query.trim()) found = rows;
        })
        .catch(() => (found = []));
    }, 200);
    return () => clearTimeout(timer);
  });

  /** Aktive Produkte - und das schon gewählte, auch wenn es inzwischen inaktiv ist. */
  let choices = $derived(products.filter((p) => p.active || p.id === draft.product_id));
  let rate = $derived(draft.billing === 'installments' ? installmentAmount(draft.price, number(draft.installments)) : null);

  function pickOrganization(org: OrganizationChoice | null) {
    draft.organization_id = org?.id ?? '';
    draft.organization_name = org?.name ?? '';
    draft.contact_id = '';
    // Rechnungen gehören zur Organisation - mit einer anderen beginnt die Auswahl leer.
    invoices.numbers = [];
    // Projekte ebenso.
    project.project_id = '';
  }

  function pickProduct(id: string) {
    draft.product_id = id;
    draft = withProductDefaults(draft, products.find((p) => p.id === id), billingTouched);
  }

  /** Ein Zahlenfeld - `bind:value` an `type="number"` liefert eine Zahl, leer `null`. */
  function number(value: unknown): number | null {
    const text = String(value ?? '').trim();
    return text && Number.isFinite(Number(text)) ? Math.trunc(Number(text)) : null;
  }

  async function submit(event: SubmitEvent) {
    event.preventDefault();
    if (!draft.title.trim() || !draft.organization_id) return;
    saving = true;
    const row: Partial<Service> = {
      organization_id: draft.organization_id,
      contact_id: draft.contact_id || null,
      product_id: draft.product_id || null,
      title: draft.title.trim(),
      price_net: draft.price.trim() ? draft.price.trim().replace(',', '.') : null,
      billing: draft.billing,
      installments: draft.billing === 'installments' ? number(draft.installments) : null,
      sold_on: draft.sold_on || null,
      sold_by_id: draft.sold_by ? Number(draft.sold_by) : null,
      start_date: draft.start_date || null,
      end_date: draft.end_date || null,
      notice_months: number(draft.notice_months),
      status: draft.status,
      payment_status: draft.payment_status,
      external_ref: draft.external_ref.trim(),
      portal_visible: draft.portal_visible,
      invoice_numbers: [...invoices.numbers],
      project_id: project.project_id || null,
      notes: draft.notes.trim(),
      ...(!service && draft.company_id ? { company_id: draft.company_id } : {}),
      ...(customPayload(custom, (service ?? {}) as Record<string, unknown>) as Partial<Service>)
    };
    try {
      const saved = service ? await updateService(service.id, row) : await createService(row);
      toast.success(t(service ? 'leistungen.saved' : 'leistungen.created'));
      onsaved?.(saved);
      open = false;
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      saving = false;
    }
  }

  async function remove() {
    if (!service) return;
    const ok = await confirmAction({
      title: t('leistungen.delete.title'),
      description: t('leistungen.delete.description', { title: service.title }),
      confirmLabel: t('common.delete'),
      destructive: true
    });
    if (!ok) return;
    try {
      await deleteService(service.id);
      toast.success(t('leistungen.deleted'));
      ondeleted?.(service.id);
      open = false;
    } catch (e) {
      toast.error((e as Error).message);
    }
  }

  const selectClass = 'h-9 w-full rounded-md border border-input bg-background px-3 text-sm';
</script>

<Sheet.Root bind:open>
  <Sheet.Content side="right" class="w-full overflow-y-auto sm:max-w-md">
    <Sheet.Header>
      <Sheet.Title>{service ? t('leistungen.edit') : t('leistungen.create')}</Sheet.Title>
    </Sheet.Header>
    <form class="space-y-4 px-4 pb-6" onsubmit={submit}>
      {#if !service}<CompanyField id="service-company" bind:value={draft.company_id} />{/if}
      <div class="space-y-1.5">
        <Label for="service-org">{t('leistungen.field.organization')}</Label>
        {#if draft.organization_id}
          <div class="flex items-center justify-between gap-2 rounded-md border bg-muted/40 px-3 py-1.5 text-sm">
            <span class="truncate">{draft.organization_name}</span>
            {#if !organization}
              <Button type="button" variant="ghost" size="sm" onclick={() => pickOrganization(null)}>{t('leistungen.field.change')}</Button>
            {/if}
          </div>
        {:else}
          <Input id="service-org" bind:value={query} placeholder={t('leistungen.field.organizationSearch')} autocomplete="off" />
          {#if found.length}
            <ul class="divide-y rounded-md border text-sm">
              {#each found as org (org.id)}
                <li>
                  <button type="button" class="flex w-full justify-between gap-2 px-3 py-1.5 text-left hover:bg-muted/50" onclick={() => pickOrganization(org)}>
                    <span class="truncate">{org.name}</span><RecordNumber value={org.display_id} copy={false} />
                  </button>
                </li>
              {/each}
            </ul>
          {/if}
        {/if}
      </div>
      <div class="space-y-1.5">
        <Label for="service-contact">{t('leistungen.field.contact')}</Label>
        <select id="service-contact" class={selectClass} bind:value={draft.contact_id} disabled={!draft.organization_id}>
          <option value="">{t('leistungen.field.noContact')}</option>
          {#each contacts as contact (contact.id)}<option value={contact.id}>{personName(contact)}</option>{/each}
        </select>
      </div>
      <!-- Das Projekt der Leistung, etwa aus den Projekten - es schreibt in `project.project_id`. -->
      {#if draft.organization_id}
        {#key `${open}:${draft.organization_id}`}
          <Contributions name="leistungen.service.project" props={{ organizationId: draft.organization_id, values: project }} />
        {/key}
      {/if}
      <div class="space-y-1.5">
        <Label for="service-product">{t('leistungen.field.product')}</Label>
        <select id="service-product" class={selectClass} value={draft.product_id} onchange={(e) => pickProduct(e.currentTarget.value)}>
          <option value="">{t('leistungen.field.noProduct')}</option>
          {#each choices as product (product.id)}<option value={product.id}>{product.name}</option>{/each}
        </select>
      </div>
      <div class="space-y-1.5">
        <Label for="service-title">{t('leistungen.field.title')}</Label>
        <Input id="service-title" bind:value={draft.title} required />
      </div>
      <div class="grid gap-4 sm:grid-cols-2">
        <div class="space-y-1.5">
          <Label for="service-price">{t('leistungen.field.price')}</Label>
          <Input id="service-price" bind:value={draft.price} inputmode="decimal" autocomplete="off" />
        </div>
        <div class="space-y-1.5">
          <Label for="service-billing">{t('leistungen.field.billing')}</Label>
          <select id="service-billing" class={selectClass} bind:value={draft.billing} onchange={() => (billingTouched = true)}>
            {#each BILLINGS as b (b.value)}<option value={b.value}>{t(b.labelKey)}</option>{/each}
          </select>
        </div>
        {#if draft.billing === 'installments'}
          <div class="space-y-1.5">
            <Label for="service-installments">{t('leistungen.field.installments')}</Label>
            <Input id="service-installments" type="number" min="1" bind:value={draft.installments} />
            {#if rate !== null}
              <p class="text-xs text-muted-foreground">{t('leistungen.field.rate', { amount: formatMoney(rate, language.locale) })}</p>
            {/if}
          </div>
        {/if}
        <div class="space-y-1.5">
          <Label for="service-sold-on">{t('leistungen.field.soldOn')}</Label>
          <Input id="service-sold-on" type="date" bind:value={draft.sold_on} />
        </div>
        <div class="space-y-1.5">
          <Label for="service-sold-by">{t('leistungen.field.soldBy')}</Label>
          <select id="service-sold-by" class={selectClass} bind:value={draft.sold_by}>
            <option value="">{t('leistungen.field.nobody')}</option>
            {#each [...team.values()] as member (member.id)}<option value={String(member.id)}>{personName(member)}</option>{/each}
          </select>
        </div>
        <div class="space-y-1.5">
          <Label for="service-start">{t('leistungen.field.start')}</Label>
          <Input id="service-start" type="date" bind:value={draft.start_date} />
        </div>
        <div class="space-y-1.5">
          <Label for="service-end">{t('leistungen.field.end')}</Label>
          <Input id="service-end" type="date" bind:value={draft.end_date} />
        </div>
        <div class="space-y-1.5">
          <Label for="service-notice">{t('leistungen.field.notice')}</Label>
          <Input id="service-notice" type="number" min="0" bind:value={draft.notice_months} />
        </div>
        <div class="space-y-1.5">
          <Label for="service-status">{t('leistungen.field.status')}</Label>
          <select id="service-status" class={selectClass} bind:value={draft.status}>
            {#each STATUSES as s (s.value)}<option value={s.value}>{t(s.labelKey)}</option>{/each}
          </select>
        </div>
        <div class="space-y-1.5">
          <Label for="service-payment">{t('leistungen.field.payment')}</Label>
          <select id="service-payment" class={selectClass} bind:value={draft.payment_status}>
            <option value="">{t('leistungen.payment.none')}</option>
            {#each PAYMENT_STATUSES as p (p.value)}<option value={p.value}>{t(p.labelKey)}</option>{/each}
          </select>
        </div>
        <div class="space-y-1.5">
          <Label for="service-ref" class="flex items-center gap-1">{t('leistungen.field.externalRef')}<InfoHint text={t('leistungen.field.externalRefHint')} /></Label>
          <Input id="service-ref" bind:value={draft.external_ref} autocomplete="off" />
        </div>
      </div>
      <div class="flex items-center justify-between gap-2">
        <Label for="service-portal" class="flex items-center gap-1">{t('leistungen.field.portal')}<InfoHint text={t('leistungen.field.portalHint')} /></Label>
        <Switch id="service-portal" bind:checked={draft.portal_visible} />
      </div>
      <!-- Die Rechnungen zur Leistung, etwa aus der Buchhaltung - sie schreiben in `invoices.numbers`. -->
      {#if draft.organization_id}
        {#key `${open}:${draft.organization_id}`}
          <Contributions name="leistungen.service.invoices" props={{ organizationId: draft.organization_id, companyId: service?.company_id ?? draft.company_id, values: invoices }} />
        {/key}
      {/if}
      <div class="space-y-1.5">
        <Label for="service-notes">{t('leistungen.field.notes')}</Label>
        <Textarea id="service-notes" rows={4} bind:value={draft.notes} />
      </div>
      <CustomFields table="leistungen_services" editable bind:values={custom} context={{ ...(service ?? {}), ...draft }} />
      <div class="flex flex-wrap gap-2">
        <Button type="submit" disabled={saving || !draft.title.trim() || !draft.organization_id}>{t('common.save')}</Button>
        <Button type="button" variant="ghost" onclick={() => (open = false)}>{t('common.cancel')}</Button>
        {#if service}
          <Button type="button" variant="ghost" class="ml-auto text-destructive" onclick={remove}>{t('common.delete')}</Button>
        {/if}
      </div>
    </form>
  </Sheet.Content>
</Sheet.Root>
