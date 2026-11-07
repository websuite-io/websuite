/**
 * Zahlungsart, Status und Beträge der Leistungen - die Listen müssen zu `BILLINGS`,
 * `Service.STATUSES` und `Service.PAYMENT_STATUSES` in `backend/models.py` passen. Die Namen sind
 * Schlüssel für `t()`, die Farbe des Status eine Badge-Variante.
 */

import type { BadgeVariant } from '#core/design/ui/badge/index.ts';

export const BILLINGS = [
  { value: 'one_time', labelKey: 'leistungen.billing.one_time' },
  { value: 'monthly', labelKey: 'leistungen.billing.monthly' },
  { value: 'quarterly', labelKey: 'leistungen.billing.quarterly' },
  { value: 'yearly', labelKey: 'leistungen.billing.yearly' },
  { value: 'installments', labelKey: 'leistungen.billing.installments' }
] as const;

export const STATUSES = [
  { value: 'planned', labelKey: 'leistungen.status.planned', variant: 'secondary' },
  { value: 'active', labelKey: 'leistungen.status.active', variant: 'success' },
  { value: 'cancelled', labelKey: 'leistungen.status.cancelled', variant: 'warning' },
  { value: 'ended', labelKey: 'leistungen.status.ended', variant: 'outline' }
] as const satisfies readonly { value: string; labelKey: string; variant: BadgeVariant }[];

export const PAYMENT_STATUSES = [
  { value: 'open', labelKey: 'leistungen.payment.open' },
  { value: 'paid', labelKey: 'leistungen.payment.paid' },
  { value: 'overdue', labelKey: 'leistungen.payment.overdue' }
] as const;

/** Was noch gilt oder kommt - am Kunden zuerst gezeigt. */
export const CURRENT_STATUSES = ['planned', 'active', 'cancelled'];

export function billingLabelKey(value: string): string {
  return BILLINGS.find((b) => b.value === value)?.labelKey ?? value;
}

export function statusLabelKey(value: string): string {
  return STATUSES.find((s) => s.value === value)?.labelKey ?? value;
}

export function statusVariant(value: string): BadgeVariant {
  return STATUSES.find((s) => s.value === value)?.variant ?? 'outline';
}

/** Ein Betrag aus der API (`"49.90"`) als Zahl - leer oder Unsinn ist `null`. */
export function amount(value: string | number | null | undefined): number | null {
  if (value === null || value === undefined || value === '') return null;
  const number = typeof value === 'number' ? value : Number(String(value).replace(',', '.'));
  return Number.isFinite(number) ? number : null;
}

/** Netto in Euro für die Sprache (`language.locale`) - leer als Strich. */
export function formatMoney(value: string | number | null | undefined, locale: string): string {
  const number = amount(value);
  if (number === null) return '–';
  return new Intl.NumberFormat(locale, { style: 'currency', currency: 'EUR' }).format(number);
}

/** Eine Rate: der Preis geteilt durch die Raten - ohne Preis oder Raten `null`. */
export function installmentAmount(price: string | number | null | undefined, installments: number | null | undefined): number | null {
  const number = amount(price);
  if (number === null || !installments || installments < 1) return null;
  return Math.round((number / installments) * 100) / 100;
}

/** Was ein Produkt vorgibt, wo die Leistung noch leer ist - Bezeichnung, Preis, Zahlungsart. */
export function withProductDefaults<T extends { title: string; price: string; billing: string }>(
  draft: T,
  product: { name: string; default_price: string | null; default_billing: string } | undefined,
  billingTouched = false
): T {
  if (!product) return draft;
  return {
    ...draft,
    title: draft.title.trim() ? draft.title : product.name,
    price: draft.price.trim() ? draft.price : (product.default_price ?? ''),
    billing: billingTouched ? draft.billing : product.default_billing || draft.billing
  };
}

/** Name eines Kontos oder Kontakts fürs Auge - Vor- und Nachname, sonst der Anmeldename. */
export function personName(person: { first_name?: string; last_name?: string; username?: string } | undefined): string {
  if (!person) return '';
  return [person.first_name, person.last_name].filter(Boolean).join(' ') || person.username || '';
}

export function paymentLabelKey(value: string): string {
  return PAYMENT_STATUSES.find((p) => p.value === value)?.labelKey ?? value;
}

/** Die Seite einer Leistung - dieselbe Adresse wie `row_href` in `backend/tables.py`. */
export function servicePath(id: string): string {
  return `/leistungen/leistung/${encodeURIComponent(id)}`;
}

/** Raten fürs Auge: `12 × 100,00 €` - ohne Raten oder Preis nur die Zahl oder nichts. */
export function installmentsLabel(price: string | number | null | undefined, installments: number | null | undefined, locale: string): string {
  if (!installments) return '';
  const rate = installmentAmount(price, installments);
  return rate === null ? String(installments) : `${installments} × ${formatMoney(rate, locale)}`;
}
