import { describe, expect, it } from 'vitest';
import { selectInvoices } from './select';

const invoice = (number: string, outstanding = '0.00') => ({ number, outstanding_amount: outstanding });
const all = [invoice('RE-3', '119.00'), invoice('RE-2'), invoice('RE-1', '50.00')];
const numbers = (list: { number: string }[]) => list.map((i) => i.number);

describe('selectInvoices', () => {
  it('zeigt auf der Übersicht nur offene, höchstens doppelt so viele wie limit', () => {
    expect(numbers(selectInvoices(all, { limit: 3 }))).toEqual(['RE-3', 'RE-1']);
    expect(numbers(selectInvoices(all, { limit: 0 }))).toEqual([]);
    expect(numbers(selectInvoices(all, {}))).toEqual(['RE-3', 'RE-1']);
  });

  it('zeigt bei einer Leistung genau ihre Rechnungen, in jedem Stand und in der Reihenfolge des Servers', () => {
    expect(numbers(selectInvoices(all, { numbers: ['RE-1', 'RE-2', 'FREMD'] }))).toEqual(['RE-2', 'RE-1']);
    expect(selectInvoices(all, { numbers: [] })).toEqual([]);
  });

  it('zeigt ohne Leistung alle übrigen', () => {
    expect(numbers(selectInvoices(all, { exclude: ['RE-3'] }))).toEqual(['RE-2', 'RE-1']);
    expect(numbers(selectInvoices(all, { exclude: [] }))).toEqual(['RE-3', 'RE-2', 'RE-1']);
  });

  it('zeigt auf der eigenen Seite alle, in jedem Stand', () => {
    expect(numbers(selectInvoices(all, { all: true }))).toEqual(['RE-3', 'RE-2', 'RE-1']);
    expect(numbers(selectInvoices(all, { all: true, limit: 0 }))).toEqual(['RE-3', 'RE-2', 'RE-1']);
  });
});
