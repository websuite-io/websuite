<!--
  Die gebuchten Rechnungen der eigenen Organisation (Erweiterung `kundenportal.rechnungen`). Rechnungen
  gehören zu einer Leistung; eine eigene Seite mit allen gibt es nur, wenn ein Admin sie einschaltet
  (Einstellung `own_page`). Vier Arten, je nach Platz:

  - Übersicht (`kundenportal.portal.top`, mit `limit`): nur offene und überfällige, mit dem offenen
    Betrag neben der Überschrift; ist nichts offen, erscheint nichts
  - Seite einer Leistung (`kundenportal.leistung`, mit `numbers`): genau ihre Rechnungen, in jedem Stand
  - Seite „Leistungen“ (`kundenportal.leistungen.unassigned`, mit `exclude`): alle, die zu keiner
    Leistung gehören - damit keine verschwindet
  - eigene Seite „Rechnungen“ (`PortalInvoicesPage`, mit `all`): alle, in jedem Stand, ohne eigene
    Überschrift (die hat die Seite); ohne Rechnung ein leerer Kasten

  Sonst erscheint ohne passende Rechnung nichts. Ein Klick öffnet das PDF in einem neuen Tab; der Knopf lädt es herunter.
-->
<script lang="ts">
  import { onMount } from 'svelte';
  import Hint from '#core/design/Hint.svelte';
  import { Badge } from '#core/design/ui/badge/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { PortalSection } from '#modules/kundenportal/public/index.ts';
  import { language, t } from '#core/i18n/i18n.svelte.ts';
  import { Download, FileText } from '@lucide/svelte';
  import { invoiceStatus, loadInvoices, money, pdfUrl, type PortalInvoice } from './invoices';
  import { isOpen, selectInvoices } from './select';

  let { limit, numbers, exclude, all = false }: { limit?: number; numbers?: string[]; exclude?: string[]; all?: boolean } = $props();

  let invoices = $state<PortalInvoice[]>([]);
  let loaded = $state(false);
  /** Die Übersicht: nur offene, mit dem offenen Betrag. */
  const overview = $derived(!all && numbers === undefined && exclude === undefined);

  onMount(async () => {
    invoices = await loadInvoices().catch(() => []);
    loaded = true;
  });

  const open = $derived(invoices.filter(isOpen));
  const shown = $derived(selectInvoices(invoices, { all, numbers, exclude, limit }));
  const title = $derived(t(exclude !== undefined ? 'kundenportal.rechnungen.others' : 'kundenportal.rechnungen.title'));

  function date(iso: string | null): string {
    return iso ? new Date(iso).toLocaleDateString(language.locale) : '–';
  }
</script>

{#snippet openAmount()}
      {#if open.length}
        <Hint text={t('kundenportal.rechnungen.openHint', { count: open.length })}>
          <span class="text-sm whitespace-nowrap text-muted-foreground">
            {t('kundenportal.rechnungen.open', {
              amount: money(String(open.reduce((sum, i) => sum + Number(i.outstanding_amount), 0)), open[0].currency, language.locale)
            })}
          </span>
        </Hint>
      {/if}
{/snippet}

{#snippet list()}
    <ul class="divide-y overflow-hidden rounded-lg border bg-card">
      {#each shown as invoice (invoice.number)}
        {@const status = invoiceStatus(invoice.status)}
        <li class="flex items-center gap-3 p-4 transition-colors hover:bg-muted/40">
          <a href={pdfUrl(invoice)} target="_blank" rel="noopener" class="flex min-w-0 flex-1 items-center gap-3">
            <FileText size={16} class="hidden shrink-0 text-muted-foreground sm:block" />
            <div class="min-w-0 flex-1">
              <div class="truncate font-medium">{invoice.number}</div>
              <div class="mt-1 flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
                <!-- Am Handy Betrag und Stand hier, damit die Nummer die ganze Breite hat. -->
                <span class="font-medium text-foreground tabular-nums sm:hidden">{money(invoice.grand_total, invoice.currency, language.locale)}</span>
                <span class="sm:hidden"><Badge variant={status.variant}>{t(status.key)}</Badge></span>
                {t('kundenportal.rechnungen.dated', { date: date(invoice.posting_date) })}
                {#if Number(invoice.outstanding_amount) > 0 && invoice.due_date}
                  · {t('kundenportal.rechnungen.due', { date: date(invoice.due_date) })}
                {/if}
              </div>
            </div>
            <span class="hidden shrink-0 text-right tabular-nums sm:block">
              <span class="block font-medium">{money(invoice.grand_total, invoice.currency, language.locale)}</span>
              {#if Number(invoice.outstanding_amount) > 0 && invoice.outstanding_amount !== invoice.grand_total}
                <span class="block text-xs text-muted-foreground">
                  {t('kundenportal.rechnungen.outstanding', { amount: money(invoice.outstanding_amount, invoice.currency, language.locale) })}
                </span>
              {/if}
            </span>
            <span class="hidden sm:inline-flex"><Badge variant={status.variant}>{t(status.key)}</Badge></span>
          </a>
          <Hint text={t('kundenportal.rechnungen.download')}>
            <Button variant="ghost" size="icon" href={pdfUrl(invoice, true)} aria-label={t('kundenportal.rechnungen.download')}>
              <Download size={16} />
            </Button>
          </Hint>
        </li>
      {/each}
    </ul>
{/snippet}

{#if all}
  {#if shown.length}
    {@render list()}
  {:else if loaded}
    <div class="rounded-lg border border-dashed bg-card p-4 text-sm text-muted-foreground sm:p-5">{t('kundenportal.rechnungen.empty')}</div>
  {/if}
{:else if shown.length}
  <PortalSection {title} aside={overview ? openAmount : undefined}>
    {@render list()}
  </PortalSection>
{/if}
