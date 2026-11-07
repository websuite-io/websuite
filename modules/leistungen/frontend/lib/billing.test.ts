import { describe, expect, it } from 'vitest';
import {
  amount,
  billingLabelKey,
  formatMoney,
  installmentAmount,
  installmentsLabel,
  paymentLabelKey,
  personName,
  servicePath,
  withProductDefaults
} from './billing';

describe('Leistungen', () => {
  it('benennt die Zahlungsart', () => {
    expect(billingLabelKey('monthly')).toBe('leistungen.billing.monthly');
    expect(billingLabelKey('unbekannt')).toBe('unbekannt');
  });

  it('liest Beträge aus der API', () => {
    expect(amount('49.90')).toBe(49.9);
    expect(amount('12,5')).toBe(12.5);
    expect(amount('')).toBeNull();
    expect(amount(null)).toBeNull();
    expect(amount('abc')).toBeNull();
  });

  it('zeigt Euro in der Sprache', () => {
    expect(formatMoney('1200', 'de')).toMatch(/1\.200,00\s€/);
    expect(formatMoney('1200', 'en')).toBe('€1,200.00');
    expect(formatMoney(null, 'de')).toBe('–');
  });

  it('teilt in Raten', () => {
    expect(installmentAmount('1200', 6)).toBe(200);
    expect(installmentAmount('100', 3)).toBe(33.33);
    expect(installmentAmount('100', 0)).toBeNull();
    expect(installmentAmount(null, 6)).toBeNull();
  });

  it('übernimmt Vorgaben des Produkts nur, wo noch nichts steht', () => {
    const produkt = { name: 'Wartung', default_price: '49.90', default_billing: 'monthly' };
    expect(withProductDefaults({ title: '', price: '', billing: 'one_time' }, produkt)).toEqual({ title: 'Wartung', price: '49.90', billing: 'monthly' });
    expect(withProductDefaults({ title: 'Eigene', price: '10', billing: 'one_time' }, produkt, true)).toEqual({ title: 'Eigene', price: '10', billing: 'one_time' });
    expect(withProductDefaults({ title: '', price: '', billing: 'yearly' }, undefined)).toEqual({ title: '', price: '', billing: 'yearly' });
  });

  it('nennt Personen', () => {
    expect(personName({ first_name: 'Eva', last_name: 'Berg' })).toBe('Eva Berg');
    expect(personName({ username: 'anna', first_name: '', last_name: '' })).toBe('anna');
    expect(personName(undefined)).toBe('');
  });
});

describe('Seite einer Leistung', () => {
  it('hat eine eigene Adresse - wie row_href am Server', () => {
    expect(servicePath('3f2a')).toBe('/leistungen/leistung/3f2a');
    expect(servicePath('a/b?c')).toBe('/leistungen/leistung/a%2Fb%3Fc');
  });

  it('nennt Zahlstatus und Raten', () => {
    expect(paymentLabelKey('paid')).toBe('leistungen.payment.paid');
    expect(paymentLabelKey('')).toBe('');
    expect(installmentsLabel('1200', 12, 'de-DE')).toBe(`12 × ${formatMoney(100, 'de-DE')}`);
    expect(installmentsLabel(null, 6, 'de-DE')).toBe('6');
    expect(installmentsLabel('1200', null, 'de-DE')).toBe('');
  });
});
