/**
 * Telefonnummern - dieselbe Regel wie `modules/crm/backend/phone.py`.
 *
 * Gespeichert in Teilen (Land, Vorwahl ohne 0, Rufnummer, Durchwahl), gewählt
 * als `tel:+49301234567;ext=12`, angezeigt als `+49 30 1234567-12`. Die Regel
 * steht in `docs/module/crm/telefonnummern.md`; beide Tests prüfen dieselben
 * Beispiele. Nichts wird still verändert - eine führende 0 ist ein Fehler.
 */

import type { PhoneParts } from '../types';

const NON_DIGITS = /\D/;

/** Was an den Teilen nicht stimmt - als Schlüssel für `t()`, leer heisst gültig. */
export function checkPhone(p: Partial<PhoneParts>): string[] {
  const country = p.phone_country ?? '';
  const area = p.phone_area ?? '';
  const number = p.phone_number ?? '';
  const extension = p.phone_extension ?? '';
  const problems: string[] = [];
  if (!number && !area) return problems;
  if (!/^\+[1-9]\d{0,3}$/.test(country)) {
    problems.push('crm.phone.error.country');
  }
  if (area.startsWith('0')) {
    problems.push('crm.phone.error.areaZero');
  }
  for (const [key, value] of [
    ['crm.phone.error.areaDigits', area],
    ['crm.phone.error.numberDigits', number],
    ['crm.phone.error.extensionDigits', extension]
  ] as const) {
    if (NON_DIGITS.test(value)) problems.push(key);
  }
  if (!number) problems.push('crm.phone.error.numberMissing');
  return problems;
}

/** Der `tel:`-Link - leer, solange die Teile nicht stimmen. */
export function dialLink(p: Partial<PhoneParts>): string {
  if (!p.phone_number || checkPhone(p).length) return '';
  const link = `tel:${p.phone_country}${p.phone_area ?? ''}${p.phone_number}`;
  return p.phone_extension ? `${link};ext=${p.phone_extension}` : link;
}

/** Zum Lesen: `+49 30 1234567-12`. */
export function displayPhone(p: Partial<PhoneParts>): string {
  if (!p.phone_number) return '';
  const text = [p.phone_country, p.phone_area, p.phone_number].filter(Boolean).join(' ');
  return p.phone_extension ? `${text}-${p.phone_extension}` : text;
}

/** Die Telefonteile des Kontakts an einem Lead, wie die Liste sie mitliefert. */
export function leadPhone(lead: {
  contact_phone_country?: string;
  contact_phone_area?: string;
  contact_phone_number?: string;
  contact_phone_extension?: string;
}): PhoneParts {
  return {
    phone_country: lead.contact_phone_country ?? '',
    phone_area: lead.contact_phone_area ?? '',
    phone_number: lead.contact_phone_number ?? '',
    phone_extension: lead.contact_phone_extension ?? ''
  };
}

/**
 * Wen man bei einer Organisation anruft (CRM 0.7): die Nummer des Ansprechpartners, ohne sie die
 * der Organisation selbst.
 */
export function contactPhone(org: Partial<PhoneParts> & Parameters<typeof leadPhone>[0]): PhoneParts {
  const person = leadPhone(org);
  if (person.phone_number) return person;
  return {
    phone_country: org.phone_country ?? '',
    phone_area: org.phone_area ?? '',
    phone_number: org.phone_number ?? '',
    phone_extension: org.phone_extension ?? ''
  };
}
