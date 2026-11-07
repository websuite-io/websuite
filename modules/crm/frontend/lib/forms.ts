/**
 * Was die Formulare abfragen - einmal beschrieben, von Liste und Detail benutzt.
 *
 * `label` ist ein Schlüssel; `RecordSheet` zeigt ihn mit `t()`.
 */

import { t } from '#core/i18n/i18n.svelte.ts';
import type { Field } from '../components/RecordSheet.svelte';

const PHONE_KEYS = ['phone_country', 'phone_area', 'phone_number', 'phone_extension'];

export const ORGANIZATION_FIELDS: Field[] = [
  { key: 'name', label: 'crm.field.name', type: 'text', required: true },
  { key: 'kind', label: 'crm.field.kindHint', type: 'text' },
  { key: 'industry', label: 'crm.field.industry', type: 'text' },
  { key: 'phone', label: 'crm.field.phone', type: 'phone' },
  { key: 'email', label: 'crm.field.email', type: 'email' },
  { key: 'website', label: 'crm.field.website', type: 'url' },
  { key: 'street', label: 'crm.field.street', type: 'text' },
  { key: 'postal_code', label: 'crm.field.postalCode', type: 'text' },
  { key: 'city', label: 'crm.field.city', type: 'text' },
  { key: 'country', label: 'crm.field.country', type: 'text' },
  { key: 'notes', label: 'crm.field.notes', type: 'textarea' }
];

export const CONTACT_FIELDS: Field[] = [
  { key: 'first_name', label: 'crm.field.firstName', type: 'text' },
  { key: 'last_name', label: 'crm.field.lastName', type: 'text', required: true },
  { key: 'role', label: 'crm.field.role', type: 'text' },
  { key: 'phone', label: 'crm.field.phone', type: 'phone' },
  { key: 'email', label: 'crm.field.email', type: 'email' },
  { key: 'linkedin_url', label: 'crm.field.linkedin', type: 'url' },
  // Ticket 0.7: in welcher Sprache Mails und Textbausteine an den Kontakt gehen - die Namen in der eigenen Sprache.
  {
    key: 'language',
    label: 'crm.field.language',
    type: 'select',
    options: [
      { value: '', label: '–' },
      { value: 'de', label: 'Deutsch' },
      { value: 'en', label: 'English' }
    ]
  },
  { key: 'notes', label: 'crm.field.notes', type: 'textarea' }
];

/**
 * Aus dem Entwurf genau die Spalten, die zu den Feldern gehören - leere Auswahl wird `null`.
 * Dazu die Zusatzfelder (`x_…`, Core 1.3.4), die das Formular mitgeschickt hat: leer wird `null`
 * (der Wert wird geleert), geprüft wird am Server.
 */
export function payload(fields: Field[], values: Record<string, unknown>): Record<string, unknown> {
  const out: Record<string, unknown> = {};
  for (const [key, value] of Object.entries(values)) {
    if (!key.startsWith('x_')) continue;
    out[key] = typeof value === 'string' ? value.trim() || null : value === undefined ? null : value;
  }
  for (const field of fields) {
    if (field.type === 'phone') {
      for (const key of PHONE_KEYS) out[key] = String(values[key] ?? '').trim();
      continue;
    }
    const value = values[field.key];
    if (field.type === 'select' && field.key.endsWith('_id')) {
      out[field.key] = value === '' || value == null ? null : value;
    } else {
      out[field.key] = typeof value === 'string' ? value.trim() : (value ?? '');
    }
  }
  return out;
}

/**
 * Namen der Felder für den Baustein „Änderungen“ (Core 1.3.8, `ChangeHistory`) - aus den Formularen,
 * das Telefon in seinen vier Teilen.
 */
export function historyLabels(fields: Field[]): Record<string, string> {
  const out: Record<string, string> = {
    phone_country: t('crm.field.phoneCountry'),
    phone_area: t('crm.field.phoneArea'),
    phone_number: t('crm.field.phoneNumber'),
    phone_extension: t('crm.field.phoneExtension'),
    organization_id: t('crm.field.organization')
  };
  for (const field of fields) if (field.type !== 'phone') out[field.key] = t(field.label);
  return out;
}
