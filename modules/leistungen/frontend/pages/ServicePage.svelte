<script lang="ts">
  import { onMount } from 'svelte';
  import { page } from '$app/state';
  import { goto } from '$app/navigation';
  import { toast } from 'svelte-sonner';
  import { ArrowLeft, Building2, Package, Pencil, Trash2 } from '@lucide/svelte';
  import { requireUser } from '#core/auth/auth.ts';
  import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
  import Contributions from '#core/shell/Contributions.svelte';
  import PageShell from '#core/shell/PageShell.svelte';
  import Hint from '#core/design/Hint.svelte';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { Switch } from '#core/design/ui/switch/index.ts';
  import CustomFields from '#core/design/custom-fields/CustomFields.svelte';
  import Backlinks from '#core/design/custom-fields/Backlinks.svelte';
  import { t, language } from '#core/i18n/i18n.svelte.ts';
  import ServiceSheet from '../components/ServiceSheet.svelte';
  import StatusBadge from '../components/StatusBadge.svelte';
  import { deleteService, loadService, loadTeam, updateService } from '../lib/api';
  import { billingLabelKey, formatMoney, installmentsLabel, paymentLabelKey, personName } from '../lib/billing';
  import type { Service, TeamMember } from '../types';

  /**
   * Eine Leistung (`/leistungen/leistung/<id>`, auch `row_href` der Tabelle): links der Vertrag,
   * rechts was andere Module beitragen - das Projekt (Platz `leistungen.service.project`) und die
   * Rechnungen (`leistungen.service.invoices`), beide mit `mode: 'card'` nur zum Lesen -, die
   * Zusatzfelder und wer über ein Verweis-Feld hierher zeigt. Bearbeitet wird im ServiceSheet.
   */

  let id = $derived(page.params.id ?? '');
  let service = $state<Service | null>(null);
  let team = $state<Map<number, TeamMember>>(new Map());
  let loading = $state(true);
  let editing = $state(false);

  onMount(async () => {
    if (!(await requireUser())) return;
    team = await loadTeam().catch(() => new Map());
  });

  $effect(() => {
    if (id) void load(id);
  });

  async function load(serviceId: string) {
    const found = await loadService(serviceId).catch((e) => {
      toast.error(t('leistungen.page.notLoaded', { error: (e as Error).message }));
      return null;
    });
    if (serviceId !== id) return;
    service = found;
    loading = false;
  }

  async function setPortal(visible: boolean) {
    if (!service) return;
    try {
      service = { ...service, ...(await updateService(service.id, { portal_visible: visible })) };
      toast.success(t('leistungen.saved'));
    } catch (e) {
      toast.error((e as Error).message);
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
      await goto('/leistungen');
    } catch (e) {
      toast.error((e as Error).message);
    }
  }

  const date = (iso: string | null) => (iso ? new Date(`${iso.slice(0, 10)}T12:00:00`).toLocaleDateString(language.locale) : '–');
  const notice = (months: number | null) =>
    months == null ? '–' : months === 1 ? t('leistungen.page.noticeOne') : t('leistungen.page.noticeMany', { count: months });
  let contact = $derived(service ? personName({ first_name: service.contact_first_name, last_name: service.contact_last_name }) : '');
  let seller = $derived(service?.sold_by_id != null ? personName(team.get(service.sold_by_id)) : '');
</script>

<PageShell>
  {#if loading && !service}
    <div class="space-y-3"><Skeleton class="h-8 w-64" /><Skeleton class="h-40 w-full" /></div>
  {:else if !service}
    <p class="text-muted-foreground">
      {t('leistungen.page.notFound')} <a href="/leistungen" class="underline">{t('leistungen.page.toList')}</a>
    </p>
  {:else}
    <div class="space-y-8">
      <div class="flex flex-wrap items-start justify-between gap-3">
        <div class="min-w-0">
          <a href="/leistungen" class="inline-flex items-center gap-1 text-sm text-muted-foreground hover:underline">
            <ArrowLeft size={14} />{t('leistungen.title')}
          </a>
          <h1 class="text-2xl font-bold tracking-tight">{service.title}</h1>
          <div class="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-muted-foreground">
            <StatusBadge status={service.status} />
            <a href="/crm/organisation/{service.organization_id}" class="inline-flex items-center gap-1 hover:underline">
              <Building2 size={14} />{service.organization_name}
            </a>
            {#if service.product_name}
              <span class="inline-flex items-center gap-1"><Package size={14} />{service.product_name}</span>
            {/if}
          </div>
        </div>
        <div class="flex gap-2">
          <Hint text={t('leistungen.edit')}>
            <Button variant="ghost" size="icon" onclick={() => (editing = true)} aria-label={t('leistungen.edit')}><Pencil size={16} /></Button>
          </Hint>
          <Hint text={t('common.delete')}>
            <Button variant="ghost" size="icon" onclick={remove} aria-label={t('common.delete')}><Trash2 size={16} /></Button>
          </Hint>
        </div>
      </div>

      <div class="grid grid-cols-[minmax(0,1fr)] gap-8 lg:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)]">
        <div class="h-fit space-y-4 rounded-lg border bg-card p-4 sm:p-5">
          <h3 class="text-sm font-medium">{t('leistungen.page.contract')}</h3>
          <dl class="grid grid-cols-[minmax(0,2fr)_minmax(0,3fr)] gap-x-4 gap-y-2 text-sm">
            <dt class="text-muted-foreground">{t('leistungen.field.price')}</dt>
            <dd class="tabular-nums">{formatMoney(service.price_net, language.locale)}</dd>
            <dt class="text-muted-foreground">{t('leistungen.field.billing')}</dt>
            <dd>{t(billingLabelKey(service.billing))}</dd>
            {#if service.billing === 'installments'}
              <dt class="text-muted-foreground">{t('leistungen.page.rates')}</dt>
              <dd class="tabular-nums">{installmentsLabel(service.price_net, service.installments, language.locale) || '–'}</dd>
            {/if}
            {#if service.payment_status}
              <dt class="text-muted-foreground">{t('leistungen.field.payment')}</dt>
              <dd>{t(paymentLabelKey(service.payment_status))}</dd>
            {/if}
            <dt class="text-muted-foreground">{t('leistungen.field.start')}</dt>
            <dd>{date(service.start_date)}</dd>
            {#if service.end_date}
              <dt class="text-muted-foreground">{t('leistungen.field.end')}</dt>
              <dd>{date(service.end_date)}</dd>
            {/if}
            {#if service.notice_months != null}
              <dt class="text-muted-foreground">{t('leistungen.page.noticeLabel')}</dt>
              <dd>{notice(service.notice_months)}</dd>
            {/if}
            {#if service.contact_id && contact}
              <dt class="text-muted-foreground">{t('leistungen.field.contact')}</dt>
              <dd class="truncate"><a href="/crm/kontakt/{service.contact_id}" class="hover:underline">{contact}</a></dd>
            {/if}
            {#if service.sold_on}
              <dt class="text-muted-foreground">{t('leistungen.field.soldOn')}</dt>
              <dd>{date(service.sold_on)}</dd>
            {/if}
            {#if seller}
              <dt class="text-muted-foreground">{t('leistungen.field.soldBy')}</dt>
              <dd class="truncate">{seller}</dd>
            {/if}
            {#if service.external_ref}
              <dt class="text-muted-foreground">{t('leistungen.field.externalRef')}</dt>
              <dd class="truncate">{service.external_ref}</dd>
            {/if}
          </dl>
          <div class="flex items-center justify-between gap-2">
            <Label for="service-page-portal" class="flex items-center gap-1">{t('leistungen.page.portal')}<InfoHint text={t('leistungen.field.portalHint')} /></Label>
            <Switch id="service-page-portal" checked={service.portal_visible} onCheckedChange={setPortal} />
          </div>
          {#if service.notes}
            <div class="rounded-md border bg-muted/40 p-3 text-sm whitespace-pre-line">{service.notes}</div>
          {/if}
          <p class="text-xs text-muted-foreground">
            {t('leistungen.page.created')} {new Date(service.created_at).toLocaleString(language.locale)} ·
            {t('leistungen.field.updated')} {new Date(service.updated_at).toLocaleString(language.locale)}
          </p>
        </div>

        <div class="h-fit space-y-8">
          <!-- Was andere Module beitragen, nur zum Lesen - ohne sie (oder ohne Zuordnung) erscheint nichts. -->
          {#key `${service.id}:${service.updated_at}`}
            <Contributions name="leistungen.service.project" props={{ organizationId: service.organization_id, values: { project_id: service.project_id ?? '' }, mode: 'card' }} />
            <Contributions name="leistungen.service.invoices" props={{ organizationId: service.organization_id, companyId: service.company_id, values: { numbers: [...service.invoice_numbers] }, mode: 'card' }} />
          {/key}
          <!-- Zusatzfelder (Core 1.3.4): „Weitere Angaben“ - ohne Felder erscheint nichts. -->
          <CustomFields table="leistungen_services" row={service} onedit={() => (editing = true)} />
          <!-- Wer über ein Verweis-Zusatzfeld hierher zeigt - ohne Verweise erscheint nichts. -->
          <Backlinks table="leistungen_services" id={service.id} />
        </div>
      </div>
    </div>
  {/if}
</PageShell>

{#if service}
  <ServiceSheet
    bind:open={editing}
    {service}
    onsaved={() => load(id)}
    ondeleted={() => goto('/leistungen')}
  />
{/if}
