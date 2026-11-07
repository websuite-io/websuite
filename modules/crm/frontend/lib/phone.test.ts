import { describe, expect, it } from 'vitest';
import { checkPhone, dialLink, displayPhone } from './phone';

/** Dieselben Beispiele wie `modules/crm/backend/test_phone.py`. */
const parts = (phone_country: string, phone_area: string, phone_number: string, phone_extension = '') => ({
  phone_country,
  phone_area,
  phone_number,
  phone_extension
});

describe('Telefonnummern', () => {
  it.each([
    [parts('+49', '30', '1234567'), 'tel:+49301234567', '+49 30 1234567'],
    [parts('+49', '30', '1234567', '12'), 'tel:+49301234567;ext=12', '+49 30 1234567-12'],
    [parts('+49', '151', '23456789'), 'tel:+4915123456789', '+49 151 23456789'],
    [parts('+43', '1', '5875432'), 'tel:+4315875432', '+43 1 5875432']
  ])('wählt und zeigt %o', (p, link, text) => {
    expect(checkPhone(p)).toEqual([]);
    expect(dialLink(p)).toBe(link);
    expect(displayPhone(p)).toBe(text);
  });

  it.each([
    parts('+49', '030', '1234567'),
    parts('49', '30', '1234567'),
    parts('+49', '30', '123 4567'),
    parts('+49', '30', ''),
    parts('+0', '30', '1234567')
  ])('meldet falsche Teile und wählt nicht: %o', (p) => {
    expect(checkPhone(p).length).toBeGreaterThan(0);
    expect(dialLink(p)).toBe('');
  });

  it('keine Nummer ist kein Fehler', () => {
    expect(checkPhone(parts('+49', '', ''))).toEqual([]);
    expect(dialLink(parts('+49', '', ''))).toBe('');
  });
});

describe('Nummer einer Organisation', () => {
  it('nimmt den Ansprechpartner, sonst die Organisation', async () => {
    const { contactPhone } = await import('./phone');
    const org = { ...parts('+49', '30', '111'), contact_phone_country: '+49', contact_phone_area: '40', contact_phone_number: '222' };
    expect(contactPhone(org).phone_number).toBe('222');
    expect(contactPhone({ ...org, contact_phone_number: '' }).phone_number).toBe('111');
  });
});
