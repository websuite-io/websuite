import { describe, expect, it } from 'vitest';
import { covers, defaultRights, grantable, summary } from './rights';
import type { PortalRights } from '../types';

const admin: PortalRights = { admin: true, projects: 'all', invoices: 'all', read_only: false, manage_accounts: true };
const vera: PortalRights = { admin: false, projects: ['it'], invoices: 'projects', read_only: false, manage_accounts: true };
const labels = {
  admin: 'Admin',
  allProjects: 'Alle Projekte',
  projects: (count: number, names: string) => (count ? names : 'Keine Projekte'),
  invoices: { none: 'keine Rechnungen', projects: 'Rechnungen ihrer Projekte', all: 'alle Rechnungen' },
  readOnly: 'nur lesen',
  manage: 'verwaltet Zugänge'
};

describe('Rechte im Portal', () => {
  it('ein Admin deckt alles, einen Admin nur ein Admin', () => {
    expect(covers(admin, vera)).toBe(true);
    expect(covers(vera, admin)).toBe(false);
  });

  it('ein Verwalter gibt nicht mehr, als er hat', () => {
    expect(covers(vera, { ...vera, projects: 'all' })).toBe(false);
    expect(covers(vera, { ...vera, projects: ['web'] })).toBe(false);
    expect(covers(vera, { ...vera, invoices: 'all' })).toBe(false);
    expect(covers(vera, { ...vera, invoices: 'none', manage_accounts: false })).toBe(true);
    expect(covers({ ...vera, read_only: true }, { ...vera, read_only: false })).toBe(false);
    expect(grantable(vera).invoices('all')).toBe(false);
    expect(grantable(vera).projects('it')).toBe(true);
  });

  it('fasst die Rechte in einer Zeile zusammen', () => {
    const projects = [{ id: 'it', number: 'PR1', name: 'IT', support: false }];
    expect(summary(admin, projects, labels)).toBe('Admin');
    expect(summary({ ...vera, read_only: true }, projects, labels)).toBe('IT · Rechnungen ihrer Projekte · nur lesen · verwaltet Zugänge');
    expect(summary(defaultRights(), projects, labels)).toBe('Alle Projekte · keine Rechnungen');
  });
});

describe('Vorgabe für Verwalter', () => {
  it('kappt, was ein Verwalter nicht vergeben kann', async () => {
    const { capped } = await import('./rights');
    const lesend: PortalRights = { ...vera, read_only: true, invoices: 'none' };
    expect(capped(defaultRights(), lesend)).toEqual({ admin: false, projects: ['it'], invoices: 'none', read_only: true, manage_accounts: false });
    expect(capped(defaultRights(), admin)).toEqual(defaultRights());
  });
});
